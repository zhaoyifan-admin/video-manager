-- 回滚 v2：删除新增权限码、内置管理角色、客户启用记录与 users 字段。
-- 有迹可查铁律：模板角色现归属平台运营方(customer_id=1)，历史 0 归属行一并清理。
DELETE FROM sys_role_menu WHERE role_id IN (
  SELECT id FROM sys_role WHERE role_code IN ('property-admin', 'school-admin')
    AND customer_id IN (0, 1));
DELETE FROM sys_customer_role WHERE role_id IN (
  SELECT id FROM sys_role WHERE role_code IN ('property-admin', 'school-admin')
    AND customer_id IN (0, 1));
DELETE FROM sys_role WHERE customer_id IN (0, 1)
  AND role_code IN ('property-admin', 'school-admin');
DELETE FROM sys_role_menu WHERE menu_id IN (SELECT id FROM sys_menu WHERE menu_code IN (
  'property-system-user-create','property-system-user-update','property-system-user-delete','property-system-user-reset-pwd',
  'school-system-user-create','school-system-user-update','school-system-user-delete','school-system-user-reset-pwd'));
DELETE FROM sys_menu WHERE menu_code IN (
  'property-system-user-create','property-system-user-update','property-system-user-delete','property-system-user-reset-pwd',
  'school-system-user-create','school-system-user-update','school-system-user-delete','school-system-user-reset-pwd');
ALTER TABLE users DROP COLUMN is_subsystem_admin;
ALTER TABLE users DROP COLUMN sub_code;
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1 WHERE config_key = 'permission_version';
