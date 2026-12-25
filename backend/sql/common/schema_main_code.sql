-- 主系统标识与 URL 前缀统一为 main
-- 背景：主系统标识历经 console → mainsystem → main，历史库同时存在三种值；
--       URL 前缀 /console 与前端路由 /console 绑定，一并改为 /main。
-- 本脚本幂等，可重复执行。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_main_code.sql
-- 回滚：backend/sql/common/rollback_main_code.sql

-- 1) 菜单：系统标识归一（空串 / console / mainsystem → main）
UPDATE sys_menu SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');

-- 2) 菜单：路由前缀 /console → /main（含视频运营管理菜单，它们属主系统控制台）
UPDATE sys_menu SET route_path = CONCAT('/main', SUBSTRING(route_path, 9))
WHERE route_path LIKE '/console%';

-- 3) 组件标识注册表的系统标识同步
UPDATE sys_menu_component SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');

-- 4) 审计日志：一次性归一历史 sub_code，保证迁移后按 main 过滤仍可查到旧日志。
--    日志业务上只增不改；此处仅做标识字段归一，不触碰任何业务内容。
UPDATE sys_operate_log SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');
UPDATE sys_login_log SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');
UPDATE sys_exception_log SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');

-- 5) 客户订阅表不登记主系统（主系统豁免订阅），历史 console 订阅行已在
--    schema_remove_console_subsystem.sql 清理；此处兜底清理，幂等。
DELETE FROM sys_customer_subsystem WHERE sub_code IN ('console', 'mainsystem', 'main');

-- 6) 校验：应无残留
-- SELECT sub_code, COUNT(*) FROM sys_menu GROUP BY sub_code;
-- SELECT sub_code, COUNT(*) FROM sys_menu_component GROUP BY sub_code;
-- SELECT COUNT(*) FROM sys_menu WHERE route_path LIKE '/console%';
