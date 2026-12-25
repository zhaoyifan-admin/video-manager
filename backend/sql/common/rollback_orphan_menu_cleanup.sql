-- ============================================================================
-- rollback_orphan_menu_cleanup.sql：回滚 schema_orphan_menu_cleanup.sql。
--
-- 作用：从 sys_menu_orphan_archive / sys_role_menu_orphan_archive 两张归档表
--      原样恢复被清理的孤儿菜单行与授权引用，随后清空归档表。
--
-- 幂等性：可重复执行（归档表已空时为 no-op）。
--
-- 依赖：schema_orphan_menu_cleanup.sql 已执行（归档表已建且有数据）。
--
-- 前滚：backend/sql/common/schema_orphan_menu_cleanup.sql
--
-- 校验：SELECT COUNT(*) FROM sys_menu_orphan_archive; 结果应为 0；
--       恢复后原孤儿菜单行重新出现（sys_menu 中 parent_id 指向缺失菜单的行数恢复原值）。
-- ============================================================================

-- 1) 恢复菜单行（已存在则跳过，不覆盖现值）。
INSERT IGNORE INTO sys_menu
  (id, menu_code, parent_id, parent_code, menu_type, title, route_path,
   component_key, redirect_path, icon_key, permission_code, link_url,
   visible_flag, cache_flag, sort_no, status, sub_code, created_at,
   component_props, route_hidden, is_home)
SELECT id, menu_code, parent_id, parent_code, menu_type, title, route_path,
       component_key, redirect_path, icon_key, permission_code, link_url,
       visible_flag, cache_flag, sort_no, status, sub_code, created_at,
       component_props, route_hidden, is_home
FROM sys_menu_orphan_archive;

-- 2) 恢复授权引用。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT customer_id, role_id, menu_id
FROM sys_role_menu_orphan_archive;

-- 3) 清空归档表（恢复完成后归档不再需要；保留表结构以便再次前滚）。
DELETE FROM sys_role_menu_orphan_archive;
DELETE FROM sys_menu_orphan_archive;

-- 4) 权限缓存失效。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
