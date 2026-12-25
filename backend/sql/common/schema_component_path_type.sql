-- 组件路径按目录 / 页面分类：sys_menu_component 增加 path_type。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/schema_component_path_type.sql
--
-- 约定：
-- 1. path_type = DIR 表示「目录」，component_path 是 views 下的目录相对路径（如 system/）。
-- 2. path_type = MENU 表示「页面」，component_path 是 views 下的 .vue 相对路径（如 system/UserManagePage.vue）。
-- 3. 菜单管理页按菜单类型过滤组件标识：DIR 只能选目录标识，MENU 只能选页面标识。
-- 4. 动态路由保持平铺，DIR 仍由首个可见 MENU 承载，不受本字段影响。

-- 1) 幂等加列
SET @col_cpt = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu_component' AND COLUMN_NAME = 'path_type');
SET @sql_cpt = IF(@col_cpt = 0,
  'ALTER TABLE sys_menu_component ADD COLUMN path_type VARCHAR(10) NOT NULL DEFAULT ''MENU'' COMMENT ''路径类型：DIR=目录，MENU=页面'' AFTER component_path',
  'SELECT 1');
PREPARE stmt_cpt FROM @sql_cpt;
EXECUTE stmt_cpt;
DEALLOCATE PREPARE stmt_cpt;

-- 2) 存量回填：登记路径均为 .vue 文件，归类为 MENU
UPDATE sys_menu_component SET path_type = 'MENU'
 WHERE path_type IS NULL OR path_type = ''
    OR (component_path LIKE '%.vue' AND path_type <> 'MENU');
UPDATE sys_menu_component SET path_type = 'DIR'
 WHERE component_path <> '' AND component_path NOT LIKE '%.vue' AND path_type <> 'DIR';

-- 3) 按系统 + 类型过滤的索引
SET @idx_cpt = (SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu_component' AND INDEX_NAME = 'idx_component_scope_type');
SET @sql_cpt_idx = IF(@idx_cpt = 0,
  'ALTER TABLE sys_menu_component ADD KEY idx_component_scope_type (sub_code, path_type, status)',
  'SELECT 1');
PREPARE stmt_cpt_idx FROM @sql_cpt_idx;
EXECUTE stmt_cpt_idx;
DEALLOCATE PREPARE stmt_cpt_idx;

-- 4) 字段影响接口返回，递增版本号让前端缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
