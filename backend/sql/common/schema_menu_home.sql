-- 菜单主页配置：sys_menu 增加 is_home，按系统唯一；菜单管理页「设为主页」写入。
-- 幂等；可重复执行。执行：mysql -u<user> -p<db> < backend/sql/common/schema_menu_home.sql
--
-- 约定：每个 sub_code 只允许一条 is_home=1。前端侧栏优先使用菜单接口下发的
-- homeCode 置顶主页；未配置时回退到各系统内置编码（workbench / property-dashboard /
-- school-dashboard），保证历史库与全新安装行为一致。

-- 1) 幂等加列
SET @col_home = (SELECT COUNT(*) FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu' AND COLUMN_NAME = 'is_home');
SET @sql_home = IF(@col_home = 0,
  'ALTER TABLE sys_menu ADD COLUMN is_home TINYINT(1) NOT NULL DEFAULT 0 COMMENT ''1=该系统主页,侧栏置顶''',
  'SELECT 1');
PREPARE stmt_home FROM @sql_home;
EXECUTE stmt_home;
DEALLOCATE PREPARE stmt_home;

-- 2) 初始化各系统主页：仅当该系统尚无主页时设置，避免覆盖用户已配置的主页。
UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'workbench' AND sub_code = 'main'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'main' AND is_home = 1) x);

UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'property-dashboard' AND sub_code = 'property'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'property' AND is_home = 1) x);

UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'school-dashboard' AND sub_code = 'school'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'school' AND is_home = 1) x);

-- 3) 缓存失效：菜单树按 permission_version 缓存，切换主页后需立即生效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
