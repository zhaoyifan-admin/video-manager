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
