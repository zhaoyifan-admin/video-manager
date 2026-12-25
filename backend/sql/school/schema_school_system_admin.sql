-- 校务子系统自有用户与权限管理：菜单、权限码、组件标识、school-admin 模板角色。
-- 幂等，可重复执行。回滚：rollback_school_system_admin.sql
--
-- 背景：校务系统缺少「账号与权限管理」入口。主系统把 school-admin 角色分配给
-- 校务管理员账号后，该账号需在校务系统内完成用户/角色/菜单授权。
-- 复用平台内核 backend/core/subsystem_admin.py（与物业同构，跨系统 id 一律丢弃）。
--
-- 命名说明：校务既有「用户管理」菜单（school-sys-user → sys_user_ext 校园扩展档案，
-- 管的是人-班级-校区映射）不是账号管理。本脚本新增的账号/角色管理采用
-- school-system-account / school-system-role 独立编码，按钮权限码与
-- backend/school/domains/system_admin.py 实际校验的 school:system:account:* /
-- school:system:role:* / school:system:menu:* 系列逐一对齐（早期沿用 v2 的
-- school-system-user-* 编码已随父菜单下线一并废除）。

-- ---------------------------------------------------------------------------
-- 1) 校务「权限管理」相关页面挂在既有「平台治理」目录下
--    （不新建独立 DIR，避免多一层无内容分组）
-- ---------------------------------------------------------------------------
-- 2) 两个管理页面（账号管理 / 角色管理），放在「平台治理」目录下。
--    曾有的第三个页面「菜单授权」（school-system-menu）已下线——功能与
--    角色管理页「分配菜单」弹窗完全重叠，菜单树勾选统一收敛到角色管理页内完成。
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code, component_key, icon_key)
SELECT 'school-system-account', (SELECT id FROM sys_menu WHERE menu_code = 'school-system' AND sub_code = 'school'),
       'MENU', '账号管理', '/school/system/account-manage', 'school:system:account:list', 1, 0, 820, 1, 'school',
       'SchoolAccountManage', 'user'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account' AND sub_code = 'school');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code, component_key, icon_key)
SELECT 'school-system-role', (SELECT id FROM sys_menu WHERE menu_code = 'school-system' AND sub_code = 'school'),
       'MENU', '角色管理', '/school/system/role-manage', 'school:system:role:list', 1, 0, 821, 1, 'school',
       'SchoolRoleManage', 'peoples'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role' AND sub_code = 'school');

-- 2.1) 存量归一：早期 schema_subsystem_admin.sql 曾以共用编码建过 school-system-role，
--      指向校务前端不存在的 SubsystemRoleManagePage（死组件）。幂等归一到专属页面口径
--      （与 school/seed_def.py MENU_TREE 同源），保证存量库与演示库菜单指向一致。
UPDATE sys_menu
   SET component_key = 'SchoolRoleManage', route_path = '/school/system/role-manage',
       title = '角色管理', permission_code = 'school:system:role:list'
 WHERE menu_code = 'school-system-role' AND sub_code = 'school'
   AND (component_key <> 'SchoolRoleManage' OR route_path <> '/school/system/role-manage');

-- ---------------------------------------------------------------------------
-- 3) 按钮级权限码（BUTTON 挂 MENU 之下；DIR 不提交按钮）
--    与校务后端实际校验的权限码逐一对齐（backend/school/domains/system_admin.py）：
--    account:create/update/delete/reset-pwd/assign、role:create/update/delete/assign、
--    menu:list/menu:assign（角色管理页「分配菜单」弹窗调用菜单树与保存接口）。
--    历史 §3 曾沿用 v2 早期 school-system-user-* 编码并整段注释，导致这些
--    权限码长期无 sys_menu 种子、无法通过角色管理分配；此处按现行编码重建。
--    「分配菜单 / 菜单树」挂 school-system-role 下（原 school-system-menu
--    授权单页已下线，分配入口收敛在角色管理页弹窗内）。
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-create', p.id, 'BUTTON', '新增账号', '', 'school:system:account:create', 0, 0, 2, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-create');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-update', p.id, 'BUTTON', '编辑账号', '', 'school:system:account:update', 0, 0, 3, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-update');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-delete', p.id, 'BUTTON', '删除账号', '', 'school:system:account:delete', 0, 0, 4, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-delete');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-reset-pwd', p.id, 'BUTTON', '重置密码', '', 'school:system:account:reset-pwd', 0, 0, 5, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-reset-pwd');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-account-assign', p.id, 'BUTTON', '分配角色', '', 'school:system:account:assign', 0, 0, 6, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-account' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-account-assign');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-create', p.id, 'BUTTON', '新增角色', '', 'school:system:role:create', 0, 0, 2, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-create');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-update', p.id, 'BUTTON', '编辑角色', '', 'school:system:role:update', 0, 0, 3, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-update');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-delete', p.id, 'BUTTON', '删除角色', '', 'school:system:role:delete', 0, 0, 4, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-delete');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-assign', p.id, 'BUTTON', '分配菜单', '', 'school:system:role:assign', 0, 0, 5, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-assign');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-menu-list', p.id, 'BUTTON', '菜单树', '', 'school:system:menu:list', 0, 0, 6, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-menu-list');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system-role-menu-assign', p.id, 'BUTTON', '保存菜单授权', '', 'school:system:menu:assign', 0, 0, 7, 1, 'school'
FROM sys_menu p
WHERE p.menu_code = 'school-system-role' AND p.sub_code = 'school'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system-role-menu-assign');

-- ---------------------------------------------------------------------------
-- 3.2) 写动作按钮派生（与 school/seed_def.py 同源，过程记录见
--      design/school-api-permission-hardening.md §7.5）
--      源：26 个业务资源（WRITE_BUTTON_SOURCES）+ 8 个治理资源
--      （GOVERNANCE_BUTTON_SOURCES）；派生 create/update/delete 三按钮各一段。
--      派生规则：menu_code = <源 MENU 行 code>-<action>；
--                permission_code = 源码去掉 ':list' 尾换 <action>（LEFT(len-4) + action）。
--      约束：登记任意写码即取消 :list 代理回落（governance._deny_reason），
--      故每个资源必须整套登记三动作，不得只派生其中一部分。
--      演示角色（built_in=0）的授权重刷在 run_school_system_admin_migration.py
--      第 3 步（授权串在 seed_def，SQL 无法重刷）。
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT CONCAT(m.menu_code, '-create'), m.id, 'BUTTON', '新增', '',
       CONCAT(LEFT(m.permission_code, CHAR_LENGTH(m.permission_code) - 4), 'create'),
       0, 0, 5001, 1, 'school'
FROM sys_menu m
WHERE m.sub_code = 'school' AND m.menu_type = 'MENU' AND m.status = 1
  AND m.permission_code IN (
    'school:edu:schedule:list','school:edu:score:list','school:edu:course:list',
    'school:edu:homework:list','school:edu:visit:list',
    'school:stu:attendance:list','school:stu:leave:list','school:stu:psych:list',
    'school:stu:aid:list','school:stu:punish:list',
    'school:cms:topic:list','school:cms:comment:list',
    'school:ecard:account:list','school:ecard:limit:list','school:ecard:merchant:list',
    'school:ecard:reconcile:list','school:ecard:subsidy:list','school:ecard:topup:list',
    'school:ecard:txn:list',
    'school:hr:payroll:list','school:hr:contract:list','school:adm:admit:list',
    'school:proc:purchase:list','school:proc:requirement:list',
    'school:proc:supplier:list','school:proc:repair:list',
    'school:sys:campus:list','school:sys:org:list','school:sys:user:list',
    'school:sys:scope:list','school:sys:code:list','school:sys:job:list',
    'school:sys:file:list','school:sys:template:list')
  AND NOT EXISTS (SELECT 1 FROM sys_menu x WHERE x.menu_code = CONCAT(m.menu_code, '-create'));

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT CONCAT(m.menu_code, '-update'), m.id, 'BUTTON', '编辑', '',
       CONCAT(LEFT(m.permission_code, CHAR_LENGTH(m.permission_code) - 4), 'update'),
       0, 0, 5002, 1, 'school'
FROM sys_menu m
WHERE m.sub_code = 'school' AND m.menu_type = 'MENU' AND m.status = 1
  AND m.permission_code IN (
    'school:edu:schedule:list','school:edu:score:list','school:edu:course:list',
    'school:edu:homework:list','school:edu:visit:list',
    'school:stu:attendance:list','school:stu:leave:list','school:stu:psych:list',
    'school:stu:aid:list','school:stu:punish:list',
    'school:cms:topic:list','school:cms:comment:list',
    'school:ecard:account:list','school:ecard:limit:list','school:ecard:merchant:list',
    'school:ecard:reconcile:list','school:ecard:subsidy:list','school:ecard:topup:list',
    'school:ecard:txn:list',
    'school:hr:payroll:list','school:hr:contract:list','school:adm:admit:list',
    'school:proc:purchase:list','school:proc:requirement:list',
    'school:proc:supplier:list','school:proc:repair:list',
    'school:sys:campus:list','school:sys:org:list','school:sys:user:list',
    'school:sys:scope:list','school:sys:code:list','school:sys:job:list',
    'school:sys:file:list','school:sys:template:list')
  AND NOT EXISTS (SELECT 1 FROM sys_menu x WHERE x.menu_code = CONCAT(m.menu_code, '-update'));

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT CONCAT(m.menu_code, '-delete'), m.id, 'BUTTON', '删除', '',
       CONCAT(LEFT(m.permission_code, CHAR_LENGTH(m.permission_code) - 4), 'delete'),
       0, 0, 5003, 1, 'school'
FROM sys_menu m
WHERE m.sub_code = 'school' AND m.menu_type = 'MENU' AND m.status = 1
  AND m.permission_code IN (
    'school:edu:schedule:list','school:edu:score:list','school:edu:course:list',
    'school:edu:homework:list','school:edu:visit:list',
    'school:stu:attendance:list','school:stu:leave:list','school:stu:psych:list',
    'school:stu:aid:list','school:stu:punish:list',
    'school:cms:topic:list','school:cms:comment:list',
    'school:ecard:account:list','school:ecard:limit:list','school:ecard:merchant:list',
    'school:ecard:reconcile:list','school:ecard:subsidy:list','school:ecard:topup:list',
    'school:ecard:txn:list',
    'school:hr:payroll:list','school:hr:contract:list','school:adm:admit:list',
    'school:proc:purchase:list','school:proc:requirement:list',
    'school:proc:supplier:list','school:proc:repair:list',
    'school:sys:campus:list','school:sys:org:list','school:sys:user:list',
    'school:sys:scope:list','school:sys:code:list','school:sys:job:list',
    'school:sys:file:list','school:sys:template:list')
  AND NOT EXISTS (SELECT 1 FROM sys_menu x WHERE x.menu_code = CONCAT(m.menu_code, '-delete'));

-- ---------------------------------------------------------------------------
-- 4) 组件标识注册（动态路由由组件注册表驱动，不手写 import）
-- ---------------------------------------------------------------------------
INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolAccountManage', 'system/AccountManagePage.vue', 'MENU', '账号管理', 90, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolAccountManage');

INSERT INTO sys_menu_component (sub_code, component_key, component_path, path_type, label, sort_no, status, created_at)
SELECT 'school', 'SchoolRoleManage', 'system/RoleManagePage.vue', 'MENU', '角色管理', 91, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM sys_menu_component WHERE sub_code = 'school' AND component_key = 'SchoolRoleManage');

-- ---------------------------------------------------------------------------
-- 5) 校务管理账号与模板角色
--    规范（schema_subsystem_admin_v2.sql §2）：平台模板 customer_id=1 + sub_code='school'，
--    主系统按 sys_customer_role 分配给已订阅校务的客户后，子系统 admin.list_roles 才能看到它。
--    客户自建角色（如「天津大学管理员」）由客户在主系统「角色管理」里新建，
--    归属 sub_code='school'，不在本脚本范围内；主系统不负责改写客户自有角色。
-- ---------------------------------------------------------------------------
-- 5.1 平台模板角色：不存在才建（唯一键 customer_id+role_code 保证幂等），不覆盖客户自有角色
INSERT IGNORE INTO sys_role
  (customer_id, sub_code, role_code, role_name, data_scope, sort_no, status, built_in, remark)
VALUES (1, 'school', 'school-admin', '校务管理员', 'ALL', 5, 1, 1, '主系统创建分配，子系统内只读');

-- 5.2 模板角色的授权按客户维度落库（内核 _load_permissions 按 rm.customer_id 过滤）：
--     平台运营方(customer_id=1)维度 + 已订阅校务的客户维度；未订阅校务的客户（如平台运营方）不灌。
--     有迹可查铁律：模板角色归属 customer_id=1（schema_customer.sql 已取消 0 归属），匹配口径须一致。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id FROM sys_role r JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT cs.customer_id, r.id, m.id
  FROM sys_role r
  JOIN sys_customer_subsystem cs ON cs.sub_code = 'school' AND cs.enabled_flag = 1
   AND (cs.expires_at IS NULL OR cs.expires_at > NOW())
  JOIN sys_menu m ON m.sub_code = 'school' AND m.status = 1
 WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

-- 5.3 客户启用该模板角色（仅已订阅校务的客户），保证主系统分配时可通过 sys_customer_role 校验
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT cs.customer_id, r.id, 'template', 'ALL', 5, 1
  FROM sys_role r
  JOIN sys_customer_subsystem cs ON cs.sub_code = 'school' AND cs.enabled_flag = 1
   AND (cs.expires_at IS NULL OR cs.expires_at > NOW())
 WHERE r.role_code = 'school-admin' AND r.customer_id = 1 AND r.sub_code = 'school';

-- 5.3.1 登记类型校正：平台运营方(customer_id=1)的模板角色登记一律为 template，
--       客户自建角色为 own。历史数据可能把模板登记成 own，这里幂等修正。
UPDATE sys_customer_role cr JOIN sys_role r ON r.id = cr.role_id
SET cr.role_kind = 'template'
WHERE r.customer_id = 1 AND r.built_in = 1 AND cr.role_kind <> 'template';

-- 5.4 账号归属修正：持有校务角色的账号归属校务并标记为子系统管理账号（子系统侧只读）
UPDATE users u JOIN sys_user_role ur ON ur.user_id = u.id
JOIN sys_role r ON r.id = ur.role_id
SET u.is_subsystem_admin = 1, u.sub_code = 'school'
WHERE r.role_code = 'school-admin' AND r.sub_code = 'school' AND u.is_subsystem_admin = 0;

-- 6) 平台超管（role_code='admin'）补齐校务系统管理权限码。
--    有迹可查铁律：admin 模板归属平台运营方(customer_id=1)，不再匹配 0。
-- 注意：PyMySQL 把 % 当占位符，LIKE 通配符须写成 %%。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m
  ON m.sub_code = 'school' AND m.permission_code LIKE 'school:system:%%'
WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- ---------------------------------------------------------------------------
-- 7) 缓存失效
-- ---------------------------------------------------------------------------
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
