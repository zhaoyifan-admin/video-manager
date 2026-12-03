-- 回滚 schema_property_menu_children.sql：6 个子资源页恢复为 hidden。幂等。

UPDATE sys_menu SET route_hidden = 1
WHERE sub_code = 'property'
  AND menu_code IN (
    'property-asset-buildings', 'property-asset-units', 'property-asset-rooms',
    'property-billing-bills', 'property-billing-payments', 'property-billing-overdue'
  )
  AND route_hidden <> 1;

UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
