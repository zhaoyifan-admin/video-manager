-- 回滚 schema_remove_console_subsystem.sql：恢复 console 子系统登记行与平台方订阅。
-- 幂等，可重复执行。

INSERT INTO sys_subsystem
  (sub_code, sub_name, short_name, description, sub_path, icon_key,
   accent, accent2, group_name, badge, sort_no, enabled_flag, captcha_type)
SELECT 'console', '管理控制台', '控', '统一权限、组织、字典与运营管理中台', '/console/workbench',
       'house', '#e50914', '#ff6a3d', '接入系统', '主系统', 10, 1,
       COALESCE((SELECT config_value FROM sys_config WHERE config_key = 'captcha_type'), 'clickWord')
 WHERE NOT EXISTS (SELECT 1 FROM sys_subsystem WHERE sub_code = 'console');

INSERT IGNORE INTO sys_customer_subsystem (customer_id, sub_code, enabled_flag)
SELECT 1, 'console', 1 WHERE EXISTS (SELECT 1 FROM sys_customer WHERE id = 1);

DELETE FROM sys_config WHERE config_key = 'captcha_type';

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

SELECT sub_code, sub_name, captcha_type FROM sys_subsystem ORDER BY sort_no, id;
