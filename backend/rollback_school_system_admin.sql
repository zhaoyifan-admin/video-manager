-- 回滚：schema_school_system_admin.sql
-- 仅删除本次新增的菜单/组件标识/授权关系；
-- school-admin 角色归位（customer_id/sub_code/built_in）与账号标记不自动还原，
-- 因其对应历史偏差，人工按需调整。

DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE sub_code = 'school' AND (
    menu_code LIKE 'school-sys-account%'
    OR menu_code LIKE 'school-sys-role%'
    OR menu_code LIKE 'school-sys-menu-manage'
    OR menu_code LIKE 'school-sys-menu-assign'
  )
);

DELETE FROM sys_menu WHERE sub_code = 'school' AND (
  menu_code LIKE 'school-sys-account%'
  OR menu_code LIKE 'school-sys-role%'
  OR menu_code LIKE 'school-sys-menu-manage'
  OR menu_code LIKE 'school-sys-menu-assign'
);

DELETE FROM sys_menu_component WHERE sub_code = 'school' AND component_key IN (
  'SchoolAccountManage', 'SchoolRoleManage', 'SchoolMenuGrant'
);

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
