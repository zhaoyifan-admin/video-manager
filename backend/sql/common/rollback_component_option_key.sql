-- 组件标识注册表 option_key 回滚（幂等）
-- 回滚：backend/sql/common/rollback_component_option_key.sql
USE video_manager;

SET @has_idx = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND INDEX_NAME = 'uk_component_option_key'
);
SET @idx_ddl = IF(@has_idx > 0,
  'DROP INDEX uk_component_option_key ON sys_menu_component',
  'SELECT 1');
PREPARE stmt FROM @idx_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'option_key'
);
SET @ddl = IF(@has_col > 0,
  'ALTER TABLE sys_menu_component DROP COLUMN option_key',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');
