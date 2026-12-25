-- ============================================================================
-- 物业侧栏接 sys_menu：菜单结构修正（幂等，可重复执行）
--
-- 背景：旧种子把物业业务入口建成 BUTTON 且 visible_flag=0，侧栏只能靠前端
-- 硬编码渲染，中控改菜单不生效。本脚本把业务入口修正为 MENU 并补齐前端路由，
-- 按钮回挂到所属菜单，侧栏改由 /property/api/system/menus 读取 sys_menu。
--
-- 注意：visible_flag 保持 0 不变。平台侧栏的 rbac.load_menus 按 visible_flag
-- 过滤，若置 1 会把物业菜单串进中控；物业侧栏接口按 sub_code + status 读取，
-- 不依赖 visible_flag，两者互不干扰。
-- ============================================================================

-- 1. 业务入口：BUTTON -> 正确类型，补前端路由与图标。
--    空间档案 / 收费管理带隐藏子资源页，按目录(DIR)维护；其余保持菜单(MENU)。
UPDATE sys_menu SET menu_type = 'DIR', route_path = '/property/assets/communities',
  icon_key = 'office-building'
WHERE menu_code = 'property-asset' AND sub_code = 'property' AND menu_type <> 'DIR';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/customers/owners',
  icon_key = 'user'
WHERE menu_code = 'property-customer' AND sub_code = 'property' AND menu_type <> 'MENU';

UPDATE sys_menu SET menu_type = 'DIR', route_path = '/property/billing/items',
  icon_key = 'money'
WHERE menu_code = 'property-billing' AND sub_code = 'property' AND menu_type <> 'DIR';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/repairs',
  icon_key = 'tools'
WHERE menu_code = 'property-repair' AND sub_code = 'property' AND menu_type <> 'MENU';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/equipment',
  icon_key = 'monitor'
WHERE menu_code = 'property-equipment' AND sub_code = 'property' AND menu_type <> 'MENU';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/passes',
  icon_key = 'ticket'
WHERE menu_code = 'property-pass' AND sub_code = 'property' AND menu_type <> 'MENU';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/notices',
  icon_key = 'bell'
WHERE menu_code = 'property-notice' AND sub_code = 'property' AND menu_type <> 'MENU';

-- 2. 操作按钮回挂到所属 MENU（派生表绕开 MySQL 同表更新限制）。
--    目录不维护按钮：空间档案/收费管理的按钮挂到各自首个隐藏子菜单，
--    避免菜单管理页编辑目录时按「DIR 不提交 buttons」清空权限行。
UPDATE sys_menu
SET parent_code = 'property-asset-buildings',
    parent_id = (SELECT id FROM (SELECT id FROM sys_menu WHERE menu_code = 'property-asset-buildings') AS parent)
WHERE sub_code = 'property' AND menu_code IN ('property-asset-create', 'property-asset-update', 'property-asset-delete');

UPDATE sys_menu
SET parent_code = 'property-billing-bills',
    parent_id = (SELECT id FROM (SELECT id FROM sys_menu WHERE menu_code = 'property-billing-bills') AS parent)
WHERE sub_code = 'property' AND menu_code IN ('property-billing-create', 'property-billing-update',
                                              'property-billing-delete', 'property-billing-collect');

UPDATE sys_menu
SET parent_id = (SELECT id FROM (SELECT id FROM sys_menu WHERE menu_code = 'property-customer') AS parent)
WHERE sub_code = 'property' AND menu_code IN ('property-customer-create', 'property-customer-update', 'property-customer-delete');

-- 2.5 组件标识登记：dynamic.ts 已改为按后端 componentPath 解析，
--     component_props/route_hidden 由 schema_property_route.sql 补齐。
UPDATE sys_menu SET component_key = 'DashboardPage'
 WHERE menu_code = 'property-dashboard' AND sub_code = 'property';
UPDATE sys_menu SET component_key = 'CrudPage'
 WHERE menu_code IN ('property-asset', 'property-customer') AND sub_code = 'property';
UPDATE sys_menu SET component_key = 'BillingCrudPage'
 WHERE menu_code = 'property-billing' AND sub_code = 'property';
UPDATE sys_menu SET component_key = 'ModulePlaceholderPage'
 WHERE menu_code IN ('property-repair', 'property-equipment', 'property-pass', 'property-notice')
   AND sub_code = 'property';

-- 3. 业务菜单英文词条：中文源文案仍在 sys_menu.title。
INSERT INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', seed.trans
FROM sys_menu m
JOIN (
  SELECT 'property-asset' AS code, 'Space Archives' AS trans
  UNION ALL SELECT 'property-customer', 'Owners & Residents'
  UNION ALL SELECT 'property-billing', 'Billing'
  UNION ALL SELECT 'property-repair', 'Repairs'
  UNION ALL SELECT 'property-equipment', 'Equipment Inspection'
  UNION ALL SELECT 'property-pass', 'Access Control'
  UNION ALL SELECT 'property-notice', 'Notices & Complaints'
) seed ON seed.code = m.menu_code
WHERE m.sub_code = 'property'
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- 4. 缓存失效：菜单/权限缓存按版本号刷新。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
