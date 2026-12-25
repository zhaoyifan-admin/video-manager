-- 回滚组件标识注册表：删除新增菜单/按钮授权、菜单、表，并递增权限版本。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/rollback_menu_component.sql

DELETE FROM sys_role_menu
 WHERE menu_id IN (
   SELECT id FROM sys_menu WHERE menu_code IN (
     'system-component', 'system-component-btn-create',
     'system-component-btn-update', 'system-component-btn-delete'
   )
 );

DELETE FROM sys_menu WHERE menu_code IN (
  'system-component', 'system-component-btn-create',
  'system-component-btn-update', 'system-component-btn-delete'
);

DROP TABLE IF EXISTS sys_menu_component;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
SELECT CONCAT('permission_version=', config_value) AS result FROM sys_config WHERE config_key = 'permission_version';
