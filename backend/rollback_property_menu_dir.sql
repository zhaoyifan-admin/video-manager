-- ============================================================================
-- 回滚 schema_property_menu_dir.sql：恢复两个菜单为 MENU，按钮回挂原菜单。
-- 幂等，可重复执行。两个空列（component_props / route_hidden）不删除。
-- ============================================================================

-- 1. 目录恢复为菜单
UPDATE sys_menu SET menu_type = 'MENU'
WHERE sub_code = 'property'
  AND menu_code IN ('property-asset', 'property-billing')
  AND menu_type = 'DIR';

-- 2. 空间档案按钮回挂原菜单
UPDATE sys_menu
SET parent_code = 'property-asset',
    parent_id = (SELECT id FROM (
      SELECT id FROM sys_menu WHERE menu_code = 'property-asset' LIMIT 1
    ) AS target)
WHERE sub_code = 'property'
  AND menu_code IN ('property-asset-create', 'property-asset-update', 'property-asset-delete');

-- 3. 收费管理按钮回挂原菜单
UPDATE sys_menu
SET parent_code = 'property-billing',
    parent_id = (SELECT id FROM (
      SELECT id FROM sys_menu WHERE menu_code = 'property-billing' LIMIT 1
    ) AS target)
WHERE sub_code = 'property'
  AND menu_code IN ('property-billing-create', 'property-billing-update',
                    'property-billing-delete', 'property-billing-collect');

-- 4. 缓存失效
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
