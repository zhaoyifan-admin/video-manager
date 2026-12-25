-- =============================================================================
-- rollback_role_created_scope.sql
-- 作用：回滚 schema_role_created_scope.sql——删除 sys_role.created_scope 列。
-- 幂等性：information_schema 判列 + PREPARE/EXECUTE，可重复执行。
-- 注意：回滚将丢失创建来源标记，主系统可见口径退化为无法区分子系统自建角色。
-- 依赖：schema_role_created_scope.sql 已执行。
-- =============================================================================
USE {{DB_NAME}};

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'created_scope'
);
SET @ddl = IF(@has_col > 0,
  "ALTER TABLE sys_role DROP COLUMN created_scope",
  "SELECT 1");
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
