-- 【历史脚本，已废弃】主系统标识现统一为 'main'，请执行 schema_main_code.sql。
-- 本脚本保留仅供回溯 console → mainsystem 阶段的历史，不要再在新库上执行。
-- 主系统标识统一为 'mainsystem'（前滚，幂等）
-- 背景：历史上主系统菜单/组件用空串存储，后端与前端用 'console' 逻辑别名，
--       一套实体两种表示。本脚本把空串存储值统一改为 'mainsystem'。
-- 兼容：后端 normalize() 仍把 '' / 'console' 归并为 'mainsystem'，
--       因此即使本脚本未执行或存在未迁移数据，读写也不会出错。
-- 执行：mysql -u<user> -p<db> < backend/schema_main_subsystem_code.sql
-- 回滚：backend/rollback_main_subsystem_code.sql

UPDATE sys_menu
SET sub_code = 'mainsystem'
WHERE sub_code = '' OR sub_code IS NULL;

UPDATE sys_menu_component
SET sub_code = 'mainsystem'
WHERE sub_code = '' OR sub_code IS NULL;

-- 新库默认值对齐：此后未显式指定 sub_code 的菜单/组件即归主系统。
ALTER TABLE sys_menu
  ALTER COLUMN sub_code SET DEFAULT 'mainsystem';

ALTER TABLE sys_menu_component
  ALTER COLUMN sub_code SET DEFAULT 'mainsystem';

-- 版本号递增，令菜单/权限缓存立即失效（不需要重启，但这些表变更仍需重启稳妥）。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
