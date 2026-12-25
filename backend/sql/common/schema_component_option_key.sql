-- =====================================================================
-- schema_component_option_key.sql (A 类·装机基线)
-- 组件标识注册表新增 option_key：统一管理 tvue crud optionFileUrl 的配置标识
-- 作用：页面只声明 component + subCode，后端在同一次请求内解析出 option_key，
--       避免把配置 key 硬编码在页面源码中，也不产生额外网络请求。
-- 幂等：判列 + 判索引 + 回填仅写 NULL 值；重复执行安全。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_component_option_key.sql
-- 回滚：backend/sql/common/rollback_component_option_key.sql
-- =====================================================================
USE video_manager;

-- 1) 加列（仅 MENU 类型可填；NULL 表示按 <subCode>-<componentKey> 约定推导）
SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'option_key'
);
SET @ddl = IF(@has_col = 0,
  'ALTER TABLE sys_menu_component ADD COLUMN option_key VARCHAR(64) NULL DEFAULT NULL COMMENT ''页面 option 配置标识（仅 MENU 类型）'' AFTER component_path',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2) 唯一索引：防止两个组件声明同一配置标识造成串配置（MySQL 允许多个 NULL）
SET @has_idx = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND INDEX_NAME = 'uk_component_option_key'
);
SET @idx_ddl = IF(@has_idx = 0,
  'CREATE UNIQUE INDEX uk_component_option_key ON sys_menu_component (option_key)',
  'SELECT 1');
PREPARE stmt FROM @idx_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3) 存量硬编码 key 回填（只回填 NULL，不覆盖已声明值）
UPDATE sys_menu_component SET option_key = 'system-main-notices'
 WHERE sub_code = 'main' AND component_key = 'NoticeCenterPage'
   AND path_type = 'MENU' AND option_key IS NULL;

UPDATE sys_menu_component SET option_key = 'school-student-list'
 WHERE sub_code = 'main' AND component_key = 'OptionFilePage'
   AND path_type = 'MENU' AND option_key IS NULL;

-- 4) 权限版本递增，令菜单/组件缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

-- 5) 验证
SELECT id, sub_code, component_key, option_key
  FROM sys_menu_component WHERE option_key IS NOT NULL;
