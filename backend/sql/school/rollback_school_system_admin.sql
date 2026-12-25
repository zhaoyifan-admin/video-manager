-- 回滚：schema_school_system_admin.sql
-- 仅删除本次新增的菜单/组件标识/授权关系；
-- school-admin 角色归位（customer_id/sub_code/built_in）与账号标记不自动还原，
-- 因其对应历史偏差，人工按需调整。
-- 模式说明：实际菜单编码为 school-system-account/-role 前缀（含各自按钮行），
-- 旧版回滚误写成 school-sys-*，匹配不到任何行，已修正。
-- 顺带清理早期遗留的 school-system-menu（已下线的菜单授权单页）与
-- school-system-user-*（v2 早期死编码按钮），保持存量库整洁。

DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE sub_code = 'school' AND (
    menu_code LIKE 'school-system-account%'
    OR menu_code LIKE 'school-system-role%'
    OR menu_code LIKE 'school-system-menu%'
    OR menu_code LIKE 'school-system-user-%'
  )
);

-- §3.2 写动作按钮派生行（期 2 写收敛 + 治理按钮种子）：按派生 menu_code 后缀反推，
-- 排除 school-system-% 前缀（那是 §3 的系统管理按钮，随上面段落清理）。
-- 治理按钮（school-sys-<res>-create 等）命中 school-%-<action> 模式，随本段一并清理。
DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE sub_code = 'school' AND menu_type = 'BUTTON' AND (
    menu_code LIKE 'school-%-create'
    OR menu_code LIKE 'school-%-update'
    OR menu_code LIKE 'school-%-delete'
  ) AND menu_code NOT LIKE 'school-system-%'
);

DELETE FROM sys_menu WHERE sub_code = 'school' AND (
  menu_code LIKE 'school-system-account%'
  OR menu_code LIKE 'school-system-role%'
  OR menu_code LIKE 'school-system-menu%'
  OR menu_code LIKE 'school-system-user-%'
);

DELETE FROM sys_menu WHERE sub_code = 'school' AND menu_type = 'BUTTON' AND (
  menu_code LIKE 'school-%-create'
  OR menu_code LIKE 'school-%-update'
  OR menu_code LIKE 'school-%-delete'
) AND menu_code NOT LIKE 'school-system-%';

DELETE FROM sys_menu_component WHERE sub_code = 'school' AND component_key IN (
  'SchoolAccountManage', 'SchoolRoleManage', 'SchoolMenuGrant'
);

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
