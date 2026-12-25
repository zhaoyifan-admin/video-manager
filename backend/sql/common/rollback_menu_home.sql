-- 回滚菜单主页配置：删除 sys_menu.is_home 并递增权限缓存版本。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/rollback_menu_home.sql

SET @col_home = (SELECT COUNT(*) FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu' AND COLUMN_NAME = 'is_home');
SET @sql_home = IF(@col_home > 0,
  'ALTER TABLE sys_menu DROP COLUMN is_home',
  'SELECT 1');
PREPARE stmt_home FROM @sql_home;
EXECUTE stmt_home;
DEALLOCATE PREPARE stmt_home;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
