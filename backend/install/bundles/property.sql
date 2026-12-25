-- ========================================================================
-- 装机脚本 · 物业子系统（property）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：物业侧栏、菜单目录层级与路由后端化
-- 执行顺序：先 common.sql，再所选系统的分组文件
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

USE video_manager;

-- ------------------------------------------------------------------------
-- [1/4] SOURCE: sql/property/schema_property_menu.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [2/4] SOURCE: sql/property/schema_property_menu_dir.sql
-- ------------------------------------------------------------------------
-- ============================================================================
-- 物业「空间档案」「收费管理」由菜单(MENU)调整为目录(DIR)，幂等可重复执行。
--
-- 配套处理（否则改类型会破坏现有功能）：
-- 1) 保留 route_path / component_key / permission_code：前端目录节点按组件路径
--    生成页面路由，侧栏外观不变（6 个细粒度资源页仍为 hidden，只生成路由）。
-- 2) 原挂在目录上的操作按钮迁到各自首个 MENU 子节点，满足 BUTTON←MENU 层级：
--    菜单管理页对 DIR 不提交 buttons，若按钮仍挂 DIR 会被 _sync_buttons 清空。
--    按钮 menu_id / 权限码不变，角色授权不受影响。
-- ============================================================================

-- 1. 类型调整为目录
UPDATE sys_menu SET menu_type = 'DIR'
WHERE sub_code = 'property'
  AND menu_code IN ('property-asset', 'property-billing')
  AND menu_type <> 'DIR';

-- 2. 空间档案的按钮回挂到「楼栋管理」（派生表绕开 MySQL 同表更新限制）
UPDATE sys_menu
SET parent_code = 'property-asset-buildings',
    parent_id = (SELECT id FROM (
      SELECT id FROM sys_menu WHERE menu_code = 'property-asset-buildings' LIMIT 1
    ) AS target)
WHERE sub_code = 'property'
  AND menu_code IN ('property-asset-create', 'property-asset-update', 'property-asset-delete');

-- 3. 收费管理的按钮回挂到「账单管理」
UPDATE sys_menu
SET parent_code = 'property-billing-bills',
    parent_id = (SELECT id FROM (
      SELECT id FROM sys_menu WHERE menu_code = 'property-billing-bills' LIMIT 1
    ) AS target)
WHERE sub_code = 'property'
  AND menu_code IN ('property-billing-create', 'property-billing-update',
                    'property-billing-delete', 'property-billing-collect');

-- 4. 菜单/权限缓存失效
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [3/4] SOURCE: sql/property/schema_property_menu_children.sql
-- ------------------------------------------------------------------------
-- ============================================================================
-- 物业「空间档案」「收费管理」的 6 个子资源页改为侧栏可见，幂等可重复执行。
--
-- 背景：子页最初以 route_hidden=1 入库（只生成路由、不进侧栏）。两个父节点
-- 改为目录(DIR)后，侧栏的 stripHidden 会过滤掉全部子节点，导致目录展开为空。
-- 本脚本把 route_hidden 置 0，前端无需改动即可递归渲染二级菜单。
-- ============================================================================

UPDATE sys_menu SET route_hidden = 0
WHERE sub_code = 'property'
  AND menu_code IN (
    'property-asset-buildings', 'property-asset-units', 'property-asset-rooms',
    'property-billing-bills', 'property-billing-payments', 'property-billing-overdue'
  )
  AND route_hidden <> 0;

-- 菜单/权限缓存失效
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [4/4] SOURCE: sql/property/schema_property_route.sql
-- ------------------------------------------------------------------------
-- 物业路由后端化：菜单下发 componentPath / componentProps / hidden。
-- 目标：前端 dynamic.ts 不再维护 componentMap，细粒度资源页也不再写死在 static.ts。
-- 幂等；可重复执行。执行：mysql -u<user> -p<db> < backend/sql/property/schema_property_route.sql

SET @col_props = (SELECT COUNT(*) FROM information_schema.COLUMNS
                  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu' AND COLUMN_NAME = 'component_props');
SET @sql_props = IF(@col_props = 0,
  'ALTER TABLE sys_menu ADD COLUMN component_props VARCHAR(255) NOT NULL DEFAULT '''' COMMENT ''组件附加参数(JSON),如 resource''',
  'SELECT 1');
PREPARE stmt_props FROM @sql_props;
EXECUTE stmt_props;
DEALLOCATE PREPARE stmt_props;

SET @col_hidden = (SELECT COUNT(*) FROM information_schema.COLUMNS
                   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu' AND COLUMN_NAME = 'route_hidden');
SET @sql_hidden = IF(@col_hidden = 0,
  'ALTER TABLE sys_menu ADD COLUMN route_hidden TINYINT(1) NOT NULL DEFAULT 0 COMMENT ''1=仅生成路由,不显示侧栏''',
  'SELECT 1');
PREPARE stmt_hidden FROM @sql_hidden;
EXECUTE stmt_hidden;
DEALLOCATE PREPARE stmt_hidden;

-- 1) 现有菜单登记组件标识与附加参数（component_key 为空时后端按 menu_code 查注册表）。
UPDATE sys_menu SET component_key = 'DashboardPage', component_props = '{}'
 WHERE menu_code = 'property-dashboard';
UPDATE sys_menu SET component_key = 'CrudPage', component_props = '{"resource":"communities"}'
 WHERE menu_code = 'property-asset';
UPDATE sys_menu SET component_key = 'CrudPage', component_props = '{"resource":"owners"}'
 WHERE menu_code = 'property-customer';
UPDATE sys_menu SET component_key = 'BillingCrudPage', component_props = '{"resource":"feeItems"}'
 WHERE menu_code = 'property-billing';
UPDATE sys_menu SET component_key = 'ModulePlaceholderPage', component_props = '{}'
 WHERE menu_code IN ('property-repair', 'property-equipment', 'property-pass', 'property-notice');

-- 2) 细粒度资源页入库：权限码沿用父菜单。
--    父节点已改为目录，末尾统一把 route_hidden 置 0，让二级菜单在侧栏可见。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, component_props,
   permission_code, visible_flag, cache_flag, sort_no, status, sub_code, route_hidden)
SELECT 'property-asset-buildings',
       (SELECT id FROM sys_menu WHERE menu_code = 'property-asset' LIMIT 1),
       'MENU', '楼栋管理', '/property/assets/buildings', 'CrudPage', '{"resource":"buildings"}',
       'property:asset:list', 0, 0, 11, 1, 'property', 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-asset-buildings');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, component_props,
   permission_code, visible_flag, cache_flag, sort_no, status, sub_code, route_hidden)
SELECT 'property-asset-units',
       (SELECT id FROM sys_menu WHERE menu_code = 'property-asset' LIMIT 1),
       'MENU', '单元管理', '/property/assets/units', 'CrudPage', '{"resource":"units"}',
       'property:asset:list', 0, 0, 12, 1, 'property', 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-asset-units');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, component_props,
   permission_code, visible_flag, cache_flag, sort_no, status, sub_code, route_hidden)
SELECT 'property-asset-rooms',
       (SELECT id FROM sys_menu WHERE menu_code = 'property-asset' LIMIT 1),
       'MENU', '房屋管理', '/property/assets/rooms', 'CrudPage', '{"resource":"rooms"}',
       'property:asset:list', 0, 0, 13, 1, 'property', 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-asset-rooms');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, component_props,
   permission_code, visible_flag, cache_flag, sort_no, status, sub_code, route_hidden)
SELECT 'property-billing-bills',
       (SELECT id FROM sys_menu WHERE menu_code = 'property-billing' LIMIT 1),
       'MENU', '账单管理', '/property/billing/bills', 'BillingCrudPage', '{"resource":"bills"}',
       'property:billing:list', 0, 0, 11, 1, 'property', 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-billing-bills');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, component_props,
   permission_code, visible_flag, cache_flag, sort_no, status, sub_code, route_hidden)
SELECT 'property-billing-payments',
       (SELECT id FROM sys_menu WHERE menu_code = 'property-billing' LIMIT 1),
       'MENU', '收费记录', '/property/billing/payments', 'BillingCrudPage', '{"resource":"payments"}',
       'property:billing:list', 0, 0, 12, 1, 'property', 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-billing-payments');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, component_props,
   permission_code, visible_flag, cache_flag, sort_no, status, sub_code, route_hidden)
SELECT 'property-billing-overdue',
       (SELECT id FROM sys_menu WHERE menu_code = 'property-billing' LIMIT 1),
       'MENU', '欠费统计', '/property/billing/overdue', 'OverduePage', '{}',
       'property:billing:list', 0, 0, 13, 1, 'property', 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-billing-overdue');

-- 3) admin 角色补授权，保证非超管管理员也能拿到子页路由。
--    有迹可查铁律：授权行落平台运营方维度(customer_id=1)，customer_id=0 旧机制已废弃。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.menu_code IN (
    'property-asset-buildings', 'property-asset-units', 'property-asset-rooms',
    'property-billing-bills', 'property-billing-payments', 'property-billing-overdue'
  )
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 4) 子资源页改为侧栏可见（父节点是目录，隐藏会让目录展开为空）。
UPDATE sys_menu SET route_hidden = 0
 WHERE sub_code = 'property'
   AND menu_code IN (
     'property-asset-buildings', 'property-asset-units', 'property-asset-rooms',
     'property-billing-bills', 'property-billing-payments', 'property-billing-overdue'
   );

-- 5) 触发前端菜单/权限缓存刷新。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
