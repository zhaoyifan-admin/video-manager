-- 主系统与子系统注册表解耦：删除 sys_subsystem 中的 console 占位记录。
-- 幂等，可重复执行。执行：mysql -u<user> -p<db> < backend/sql/common/schema_remove_console_subsystem.sql
-- 回滚：backend/sql/common/rollback_remove_console_subsystem.sql

-- 1) 先把 console 记录上的验证码题型迁到 sys_config；
--    已存在 captcha_type 时保留现值与 remark 之外的字段，不覆盖管理员更新过的配置。
INSERT INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
SELECT 'captcha_type', captcha_type, '登录与验证', 'string', 1,
       '主系统（管理控制台）登录验证码题型；子系统题型在 sys_subsystem.captcha_type'
  FROM sys_subsystem
 WHERE sub_code = 'console'
ON DUPLICATE KEY UPDATE remark = VALUES(remark);

-- 历史库没有 console 记录时补一条默认值，保证 captcha_config 始终有配置源。
INSERT IGNORE INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
VALUES ('captcha_type', 'clickWord', '登录与验证', 'string', 1,
        '主系统（管理控制台）登录验证码题型；子系统题型在 sys_subsystem.captcha_type');

-- 2) 主系统是平台底座，不参与子系统订阅与切换注册。
DELETE FROM sys_customer_subsystem WHERE sub_code = 'console';
DELETE FROM sys_subsystem WHERE sub_code = 'console';

-- 3) 让菜单/权限、参数缓存同时失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

SELECT config_key, config_value FROM sys_config
 WHERE config_key IN ('captcha_type', 'permission_version', 'config_version')
 ORDER BY config_key;
SELECT sub_code, sub_name FROM sys_subsystem ORDER BY sort_no, id;
