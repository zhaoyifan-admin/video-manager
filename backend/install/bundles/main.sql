-- ========================================================================
-- 装机脚本 · 平台（主系统）（main）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：统一登录、动态菜单、RBAC、多客户与审计；公共基线已建立全部基础表
-- 执行顺序：先 common.sql，再所选系统的分组文件
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

USE video_manager;

-- ------------------------------------------------------------------------
-- [1/1] SOURCE: sql/main/schema_log_clear.sql
-- ------------------------------------------------------------------------
-- 日志清空权限按钮：新增三个 BUTTON 行，挂到对应日志菜单下。
-- 幂等，可重复执行。执行：mysql -u<user> -p<db> < backend/sql/main/schema_log_clear.sql
-- 回滚：backend/sql/main/rollback_log_clear.sql
--
-- 权限说明：超管按设计由后端下发全量 '*'，自动拥有清空权限；
-- 普通角色需在「角色管理 → 分配权限」中显式勾选对应按钮才可执行清空。

INSERT INTO sys_menu
  (menu_code, parent_id, parent_code, menu_type, title, route_path, component_key,
   icon_key, permission_code, visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'log-operation-clear', id, 'log-operation', 'BUTTON', '清空操作日志', '', '',
       'delete', 'log:operation:clear', 0, 0, 211, 1, 'main'
FROM sys_menu WHERE menu_code = 'log-operation'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'log-operation-clear');

INSERT INTO sys_menu
  (menu_code, parent_id, parent_code, menu_type, title, route_path, component_key,
   icon_key, permission_code, visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'log-login-clear', id, 'log-login', 'BUTTON', '清空登录日志', '', '',
       'delete', 'log:login:clear', 0, 0, 221, 1, 'main'
FROM sys_menu WHERE menu_code = 'log-login'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'log-login-clear');

INSERT INTO sys_menu
  (menu_code, parent_id, parent_code, menu_type, title, route_path, component_key,
   icon_key, permission_code, visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'log-exception-clear', id, 'log-exception', 'BUTTON', '清空异常日志', '', '',
       'delete', 'log:exception:clear', 0, 0, 231, 1, 'main'
FROM sys_menu WHERE menu_code = 'log-exception'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'log-exception-clear');

-- 组件/权限变更递增版本号，让前端菜单与权限缓存立即失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
