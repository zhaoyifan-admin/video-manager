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
