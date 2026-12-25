-- 回滚 schema_subsystem_admin.sql：删除新增菜单/按钮与组件标识，移除 sys_role.sub_code。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/rollback_subsystem_admin.sql

DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE menu_code LIKE 'property-system%' OR menu_code LIKE 'school-system%'
);
DELETE FROM sys_menu_component
 WHERE sub_code IN ('property', 'school')
   AND component_key IN ('SubsystemMenuManagePage', 'SubsystemRoleManagePage', 'SubsystemUserManagePage');
DELETE FROM sys_menu
 WHERE menu_code LIKE 'property-system%' OR menu_code LIKE 'school-system%';
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'sub_code');
SET @sql = IF(@col > 0, 'ALTER TABLE sys_role DROP COLUMN sub_code', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
