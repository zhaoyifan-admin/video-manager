-- 物业路由后端化回滚：清除本次新增的隐藏菜单与授权，恢复原组件标识。
-- 新增列 component_props / route_hidden 保留为空，不影响原逻辑。

DELETE FROM sys_role_menu
 WHERE menu_id IN (
   SELECT id FROM sys_menu WHERE menu_code IN (
     'property-asset-buildings', 'property-asset-units', 'property-asset-rooms',
     'property-billing-bills', 'property-billing-payments', 'property-billing-overdue'
   )
 );

DELETE FROM sys_menu
 WHERE menu_code IN (
   'property-asset-buildings', 'property-asset-units', 'property-asset-rooms',
   'property-billing-bills', 'property-billing-payments', 'property-billing-overdue'
 );

UPDATE sys_menu SET component_key = '', component_props = ''
 WHERE sub_code = 'property';

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
