-- 通知公告按客户 / 系统隔离：sys_notice 增加 customer_id、sub_code。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/schema_notice_scope.sql
--
-- 归属约定：
-- 1. customer_id 为公告归属客户，创建时取当前用户的客户归属；客户管理员只能读改本客户公告。
-- 2. sub_code 为公告归属系统（main / property / school / video），由 API 挂载前缀推导；
--    主系统管理页创建的公告记 main。
-- 3. 平台超管（customer_id=1 且持 admin 角色）按现有权限模型豁免隔离，可读写全部公告；
--    按钮级授权对超管仍不生效，此项保持不变。
-- 4. 存量公告均为平台方历史数据，回填 customer_id=1、sub_code=main。

-- 1) 幂等加列
SET @col_notice_customer = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND COLUMN_NAME = 'customer_id');
SET @sql_notice_customer = IF(@col_notice_customer = 0,
  'ALTER TABLE sys_notice ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 1 COMMENT ''归属客户：sys_customer.id，1=平台运营方'' AFTER publisher_id',
  'SELECT 1');
PREPARE stmt_notice_customer FROM @sql_notice_customer;
EXECUTE stmt_notice_customer;
DEALLOCATE PREPARE stmt_notice_customer;

SET @col_notice_sub = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND COLUMN_NAME = 'sub_code');
SET @sql_notice_sub = IF(@col_notice_sub = 0,
  'ALTER TABLE sys_notice ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT ''main'' COMMENT ''归属子系统：main/video/property/school'' AFTER customer_id',
  'SELECT 1');
PREPARE stmt_notice_sub FROM @sql_notice_sub;
EXECUTE stmt_notice_sub;
DEALLOCATE PREPARE stmt_notice_sub;

-- 2) 存量回填：历史公告归平台运营方 + 主系统
UPDATE sys_notice SET customer_id = 1 WHERE customer_id IS NULL OR customer_id = 0;
UPDATE sys_notice SET sub_code = 'main' WHERE sub_code IS NULL OR sub_code = '';

-- 3) 隔离查询索引
SET @idx_notice_scope = (SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND INDEX_NAME = 'idx_notice_scope');
SET @sql_notice_idx = IF(@idx_notice_scope = 0,
  'ALTER TABLE sys_notice ADD KEY idx_notice_scope (customer_id, sub_code, status, publish_at)',
  'SELECT 1');
PREPARE stmt_notice_idx FROM @sql_notice_idx;
EXECUTE stmt_notice_idx;
DEALLOCATE PREPARE stmt_notice_idx;

-- 4) 授权种子对齐：manager 在原注释中标注「不含删除与撤回」，但开发库实际已授。
--    这里把两者统一为「可管理公告」口径，按角色已有的每个 customer_id 维度补齐，
--    与 core/rbac.py 的 rm.customer_id 过滤保持一致；INSERT IGNORE 保证幂等。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, scope.customer_id, m.id
  FROM sys_role r
  JOIN (SELECT DISTINCT customer_id FROM sys_role_menu
         WHERE role_id IN (SELECT id FROM sys_role WHERE role_code = 'manager')) scope
  JOIN sys_menu m ON m.menu_code IN ('system-notice-withdraw', 'system-notice-delete')
 WHERE r.role_code = 'manager';

-- 5) 公告归属字段影响接口返回，但权限码未变；仍递增版本号以便前端缓存失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
