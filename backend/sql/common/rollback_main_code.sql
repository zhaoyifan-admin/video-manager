-- 回滚 schema_main_code.sql：把主系统标识 main 回退为 mainsystem，路由前缀 /main 回退为 /console。
-- 注意：审计日志的历史 sub_code 原值有 '' / console / mainsystem 三种，无法精确还原；
--       回滚统一置为 ''（迁移前最常见的空串形态），日志业务内容不受影响。
-- 幂等，可重复执行。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/rollback_main_code.sql

UPDATE sys_menu SET sub_code = 'mainsystem' WHERE sub_code = 'main';
UPDATE sys_menu SET route_path = CONCAT('/console', SUBSTRING(route_path, 6))
WHERE route_path LIKE '/main%';
UPDATE sys_menu_component SET sub_code = 'mainsystem' WHERE sub_code = 'main';

UPDATE sys_operate_log SET sub_code = '' WHERE sub_code = 'main';
UPDATE sys_login_log SET sub_code = '' WHERE sub_code = 'main';
UPDATE sys_exception_log SET sub_code = '' WHERE sub_code = 'main';
