-- 组件标识注册表：菜单管理页「组件标识」下拉的数据源，按子系统隔离。
-- 幂等；主系统 sub_code='main'（与 sys_menu 约定一致），子系统用 sys_subsystem.sub_code。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_menu_component.sql

-- 1) 表
CREATE TABLE IF NOT EXISTS sys_menu_component (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  sub_code      VARCHAR(64)  NOT NULL DEFAULT 'main' COMMENT '所属系统：main=主系统，其余为 sys_subsystem.sub_code',
  component_key VARCHAR(64)  NOT NULL COMMENT '组件标识（菜单表单下拉值）',
  component_path VARCHAR(255) NOT NULL DEFAULT '' COMMENT '前端 views 下的组件相对路径，动态路由按此解析',
  label         VARCHAR(100) NOT NULL DEFAULT '' COMMENT '下拉显示名',
  sort_no       INT          NOT NULL DEFAULT 0,
  status        TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '1=启用 0=停用',
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_sub_component (sub_code, component_key),
  KEY idx_sub_status (sub_code, status, sort_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='菜单组件标识注册表';

-- 2) seed 主系统标识（沿用原硬编码白名单；补 CustomerManagePage）
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, label, sort_no) VALUES
  ('main', 'WorkbenchPage',       '工作台',           10),
  ('main', 'SystemPlaceholder',   '系统占位页',       20),
  ('main', 'UserManagePage',      '用户管理',         30),
  ('main', 'RoleManagePage',      '角色管理',         40),
  ('main', 'MenuManagePage',      '菜单管理',         50),
  ('main', 'DeptManagePage',      '部门管理',         60),
  ('main', 'PostManagePage',      '岗位管理',         70),
  ('main', 'SubsystemManagePage', '子系统管理',       80),
  ('main', 'CustomerManagePage',  '客户管理',         85),
  ('main', 'DictManagePage',      '字典管理',         90),
  ('main', 'ConfigManagePage',    '参数配置',        100),
  ('main', 'NoticeManagePage',    '通知公告',        110),
  ('main', 'NoticeCenterPage',    '通知中心',        120),
  ('main', 'I18nManagePage',      '国际化管理',      130),
  ('main', 'OperationLogPage',    '操作日志',        140),
  ('main', 'LoginLogPage',        '登录日志',        150),
  ('main', 'ExceptionLogPage',    '异常日志',        160),
  ('main', 'ComponentManagePage', '组件标识管理',    170);

-- 3) seed 视频子系统标识（componentMap 中视频专属组件）
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, label, sort_no) VALUES
  ('video', 'VideoAuditPage',      '视频审核',     10),
  ('video', 'TaxonomyManagePage',  '分类标签管理', 20),
  ('video', 'VideoSiteManagePage', '站点管理',     30);

-- 4) seed 物业子系统标识（property 前端 router/dynamic.ts 按登记路径解析，无 componentMap）
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, component_path, label, sort_no) VALUES
  ('property', 'DashboardPage',         'DashboardPage.vue',         '经营看板',     10),
  ('property', 'CrudPage',              'CrudPage.vue',              '通用增删改查', 20),
  ('property', 'BillingCrudPage',       'BillingCrudPage.vue',       '收费管理',     30),
  ('property', 'OverduePage',           'OverduePage.vue',           '欠费统计',     40),
  ('property', 'ModulePlaceholderPage', 'ModulePlaceholderPage.vue', '模块占位页',   50);

-- 5) 新增「组件标识管理」菜单（挂系统管理 id=1，sort=190），以及增删改按钮。
--    用 NOT EXISTS 保证幂等；菜单编码固定 system-component。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'system-component', 1, 'MENU', '组件标识管理', '/main/system/component',
       'ComponentManagePage', 'system:component:list', 1, 0, 190, 1, ''
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component');
-- 主系统正式标识为 main（历史空串视为待迁移值）。
UPDATE sys_menu SET sub_code = 'main' WHERE menu_code = 'system-component' AND (sub_code = '' OR sub_code IS NULL);

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-component-btn-create',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-component' LIMIT 1),
       'BUTTON', '新增组件标识', 'system:component:create', 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component-btn-create');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-component-btn-update',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-component' LIMIT 1),
       'BUTTON', '编辑组件标识', 'system:component:update', 2, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component-btn-update');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-component-btn-delete',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-component' LIMIT 1),
       'BUTTON', '删除组件标识', 'system:component:delete', 3, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component-btn-delete');

-- 6) 让已有管理员角色可见新菜单（admin 角色按设计本就下发全量权限，这里仅补授权行保证普通管理员可见）。
--    superadmin 走 '*' 无需处理；manager 若需可见由中控角色授权页勾选。
--    有迹可查铁律：授权行落平台运营方维度(customer_id=1)，customer_id=0 旧机制已废弃。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.menu_code IN (
    'system-component', 'system-component-btn-create',
    'system-component-btn-update', 'system-component-btn-delete'
  )
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 7) 主系统标识统一：存量库空串菜单/组件幂等迁移为 main。
UPDATE sys_menu SET sub_code = 'main' WHERE sub_code = '' OR sub_code IS NULL;
UPDATE sys_menu_component SET sub_code = 'main' WHERE sub_code = '' OR sub_code IS NULL;

-- 8) 组件路径登记：新增页面只需在「组件标识管理」页选择 views 下的 .vue 文件，
--    动态路由按登记路径自动解析，不再手改 dynamic.ts。存量标识一次性补齐路径。
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, label, component_path, sort_no)
VALUES
  ('main', 'customer-list',         '客户管理',       'system/CustomerManagePage.vue', 175),
  ('main', 'customer-subscription', '子系统订阅',     'system/CustomerManagePage.vue', 176),
  ('main', 'customer-auth',         '跨系统权限配置', 'system/CustomerManagePage.vue', 177);

UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'WorkbenchPage'       THEN 'workbench/WorkbenchPage.vue'
  WHEN 'SystemPlaceholder'   THEN 'system/SystemPlaceholder.vue'
  WHEN 'UserManagePage'      THEN 'system/UserManagePage.vue'
  WHEN 'RoleManagePage'      THEN 'system/RoleManagePage.vue'
  WHEN 'MenuManagePage'      THEN 'system/MenuManagePage.vue'
  WHEN 'ComponentManagePage' THEN 'system/ComponentManagePage.vue'
  WHEN 'DeptManagePage'      THEN 'system/DeptManagePage.vue'
  WHEN 'PostManagePage'      THEN 'system/PostManagePage.vue'
  WHEN 'SubsystemManagePage' THEN 'system/SubsystemManagePage.vue'
  WHEN 'CustomerManagePage'  THEN 'system/CustomerManagePage.vue'
  WHEN 'DictManagePage'      THEN 'system/DictManagePage.vue'
  WHEN 'ConfigManagePage'    THEN 'system/ConfigManagePage.vue'
  WHEN 'NoticeManagePage'    THEN 'system/NoticeManagePage.vue'
  WHEN 'NoticeCenterPage'    THEN 'system/NoticeCenterPage.vue'
  WHEN 'I18nManagePage'      THEN 'system/I18nManagePage.vue'
  WHEN 'OperationLogPage'    THEN 'system/OperationLogPage.vue'
  WHEN 'LoginLogPage'        THEN 'system/LoginLogPage.vue'
  WHEN 'ExceptionLogPage'    THEN 'system/ExceptionLogPage.vue'
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'main';

UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'DashboardPage'         THEN 'DashboardPage.vue'
  WHEN 'CrudPage'              THEN 'CrudPage.vue'
  WHEN 'BillingCrudPage'       THEN 'BillingCrudPage.vue'
  WHEN 'OverduePage'           THEN 'OverduePage.vue'
  WHEN 'ModulePlaceholderPage' THEN 'ModulePlaceholderPage.vue'
END
WHERE component_path = '' AND sub_code = 'property';

UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'video';

-- 9) 递增权限缓存版本，触发前端菜单/权限刷新。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
SELECT CONCAT('permission_version=', config_value) AS result FROM sys_config WHERE config_key = 'permission_version';
