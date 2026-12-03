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
