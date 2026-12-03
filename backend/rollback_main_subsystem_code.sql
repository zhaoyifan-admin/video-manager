-- 主系统标识统一为 'mainsystem'（回滚，幂等）
-- 把主系统 sub_code 还原为历史空串表示；子系统行不受影响。
-- 执行：mysql -u<user> -p<db> < backend/rollback_main_subsystem_code.sql

UPDATE sys_menu
SET sub_code = ''
WHERE sub_code = 'mainsystem';

UPDATE sys_menu_component
SET sub_code = ''
WHERE sub_code = 'mainsystem';

ALTER TABLE sys_menu
  ALTER COLUMN sub_code SET DEFAULT '';

ALTER TABLE sys_menu_component
  ALTER COLUMN sub_code SET DEFAULT '';

UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
