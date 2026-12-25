-- 组件标识注册表 component_path 回滚（幂等）
-- 回滚：backend/sql/common/rollback_component_path.sql

DELETE FROM sys_menu_component
WHERE sub_code = 'main'
  AND component_key IN ('customer-list', 'customer-subscription', 'customer-auth');

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'component_path'
);
SET @ddl = IF(@has_col > 0,
  'ALTER TABLE sys_menu_component DROP COLUMN component_path',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
