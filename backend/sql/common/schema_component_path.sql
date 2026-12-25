-- 组件标识注册表：新增 component_path（前滚，幂等）
-- 作用：把「组件标识」升级为「标识 -> 前端 views 下 .vue 路径」的登记表，
--       平台动态路由按登记路径自动解析，不再需要手改 dynamic.ts。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_component_path.sql
-- 回滚：backend/sql/common/rollback_component_path.sql
--
-- 顺序说明：本脚本不依赖 schema_main_code.sql。主系统标识统一为 'main'
--       （唯一真源 backend/core/subsystem_code.py），此处一律用 'main'；
--       存量库若仍是历史值，由 schema_main_code.sql 归一后再跑本脚本。

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'component_path'
);
SET @ddl = IF(@has_col = 0,
  'ALTER TABLE sys_menu_component ADD COLUMN component_path VARCHAR(255) NOT NULL DEFAULT '''' COMMENT ''views 下的组件相对路径'' AFTER component_key',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 主系统既有标识：登记对应前端文件（已有自定义路径的不覆盖）。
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

-- 三个客户菜单原先 component_key 留空、靠 dynamic.ts 硬编码别名兜底；
-- 现在登记为正式的组件标识，彻底移除前端别名表。
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, label, component_path, sort_no)
VALUES
  ('main', 'customer-list',         '客户管理',     'system/CustomerManagePage.vue', 175),
  ('main', 'customer-subscription', '子系统订阅',   'system/CustomerManagePage.vue', 176),
  ('main', 'customer-auth',         '跨系统权限配置', 'system/CustomerManagePage.vue', 177);

-- 物业前端组件（尚未切到登记驱动，先把路径登记完整，后续切换零改库）。
UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'DashboardPage'         THEN 'DashboardPage.vue'
  WHEN 'CrudPage'              THEN 'CrudPage.vue'
  WHEN 'BillingCrudPage'       THEN 'BillingCrudPage.vue'
  WHEN 'OverduePage'           THEN 'OverduePage.vue'
  WHEN 'ModulePlaceholderPage' THEN 'ModulePlaceholderPage.vue'
END
WHERE component_path = '' AND sub_code = 'property';

-- 视频运营管理虽 sub_code=video，但页面就是中控 system 目录下的三个组件。
UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'video';

-- 版本号递增，令菜单/权限缓存立即失效，前端下次同步动态路由时带上新路径。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
