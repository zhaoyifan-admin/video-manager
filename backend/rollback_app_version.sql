-- 回滚：应用版本管理与自助更新（与 schema_app_version.sql 成对）
-- 危险操作：将删除版本表与回执表的全部数据，以及版本管理菜单/按钮/组件登记。
-- 执行：mysql -u<user> -p<db> < backend/rollback_app_version.sql

-- 1. 清理菜单关联与菜单/按钮行
DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.id = rm.menu_id
WHERE m.menu_code LIKE 'system-version%';

-- 词条表 ref_id 无外键级联，须在删菜单前按 ref_id 清理译文
DELETE i FROM sys_i18n_en_us_menu i
JOIN sys_menu m ON m.id = i.ref_id
WHERE m.menu_code LIKE 'system-version%';

DELETE i FROM sys_i18n_en_us_menu_button i
JOIN sys_menu m ON m.id = i.ref_id
WHERE m.menu_code LIKE 'system-version%';

DELETE FROM sys_menu WHERE menu_code LIKE 'system-version%';

DELETE FROM sys_menu_component WHERE component_key = 'VersionManagePage';

-- 3. 删除数据表
DROP TABLE IF EXISTS sys_version_ack;
DROP TABLE IF EXISTS sys_app_version;

-- 4. 权限缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
