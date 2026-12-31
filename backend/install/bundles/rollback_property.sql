-- ========================================================================
-- 回滚脚本 · 物业子系统（property）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：物业侧栏、菜单目录层级与路由后端化
-- 执行顺序：按本文件自上而下（已按前滚逆序排列）
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

-- ------------------------------------------------------------------------
-- [1/4] SOURCE: sql/property/rollback_property_route.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [2/4] SOURCE: sql/property/rollback_property_menu_children.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [3/4] SOURCE: sql/property/rollback_property_menu_dir.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [4/4] SOURCE: sql/property/rollback_property_menu.sql
-- ------------------------------------------------------------------------
-- ============================================================================
-- 回滚 schema_property_menu.sql：物业侧栏接 sys_menu 的菜单结构修正。
-- 幂等，可重复执行。对应前滚：backend/sql/property/schema_property_menu.sql
--
-- 还原 4 类改动：
--   1) 业务入口菜单类型/路由/图标 → 基线 seed 形态；
--   2) 操作按钮父级 → 基线 seed 挂载点；
--   3) 组件标识登记 → 置空（基线不预置，由 property_route.sql 统一补齐）；
--   4) 英文词条 → 删除本脚本新增的 7 条（基线 seed 已含同名词条，不重复删）。
--
-- 注意：两个空列（component_props / route_hidden）不删除，由 schema_property_route.sql 管理。
-- 注意：回滚后物业侧栏将由前端硬编码渲染（回退到本脚本改造前的形态）。
-- ============================================================================

-- 1) 业务入口：还原为基线 seed 的类型 / 路由 / 图标。
--    注意：不加 menu_type 条件——历史库的 route_path / icon_key 可能已是更早的
--    旧形态（如 property-asset 的 /property/assets），必须无条件还原为基线值。
UPDATE sys_menu SET menu_type = 'DIR', route_path = '/property/assets/communities',
  icon_key = 'office-building'
WHERE menu_code = 'property-asset' AND sub_code = 'property';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/customers/owners',
  icon_key = 'user'
WHERE menu_code = 'property-customer' AND sub_code = 'property';

UPDATE sys_menu SET menu_type = 'DIR', route_path = '/property/billing/items',
  icon_key = 'money'
WHERE menu_code = 'property-billing' AND sub_code = 'property';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/repairs',
  icon_key = 'tools'
WHERE menu_code = 'property-repair' AND sub_code = 'property';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/equipment',
  icon_key = 'monitor'
WHERE menu_code = 'property-equipment' AND sub_code = 'property';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/passes',
  icon_key = 'ticket'
WHERE menu_code = 'property-pass' AND sub_code = 'property';

UPDATE sys_menu SET menu_type = 'MENU', route_path = '/property/notices',
  icon_key = 'bell'
WHERE menu_code = 'property-notice' AND sub_code = 'property';

-- 1.1) property-dashboard：前滚脚本未改写它，但基线 icon_key 为 'data-analysis'，
--      历史库可能已被更早脚本清空，此处显式还原基线值。
UPDATE sys_menu SET icon_key = 'data-analysis'
WHERE menu_code = 'property-dashboard' AND sub_code = 'property';

-- 2) 操作按钮：还原为基线 seed 的父级挂载点。
--    派生表绕开 MySQL 同表更新限制。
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

-- 3) 组件标识：置空（基线 seed 不预置这批业务入口的 component_key）。
--    注意：property-dashboard 的 component_key 不在此列——前滚脚本未改写它，
--    基线即为 DashboardPage，回滚不应清空（否则会误删基线值）。
UPDATE sys_menu SET component_key = ''
 WHERE sub_code = 'property' AND menu_code IN ('property-asset', 'property-customer');
UPDATE sys_menu SET component_key = ''
 WHERE sub_code = 'property' AND menu_code = 'property-billing';
UPDATE sys_menu SET component_key = ''
 WHERE sub_code = 'property' AND menu_code IN ('property-repair', 'property-equipment', 'property-pass', 'property-notice');

-- 4) 英文词条：删除本脚本新增的 7 条。
--    基线 seed 已含同名词条（Space Archives / Owners & Residents / ...），
--    故只删 value 与本脚本完全一致的重复行，避免误删基线词条。
DELETE FROM sys_i18n_en_us_menu
 WHERE field = 'title'
   AND value IN ('Space Archives', 'Owners & Residents', 'Billing', 'Repairs',
                 'Equipment Inspection', 'Access Control', 'Notices & Complaints')
   AND ref_id IN (
     SELECT id FROM sys_menu WHERE sub_code = 'property'
       AND menu_code IN ('property-asset', 'property-customer', 'property-billing',
                         'property-repair', 'property-equipment', 'property-pass', 'property-notice')
   );

-- 5) 缓存失效：菜单/权限缓存按版本号刷新。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
