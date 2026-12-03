-- 审计总开关（回滚）
-- 注意：回滚后 core/audit.py 的默认语义仍是「关闭」，因此不记录日志的状态不变。
DELETE FROM sys_menu WHERE menu_code = 'system-audit-toggle';
DELETE FROM sys_config WHERE config_key = 'audit_enabled';
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'config_version';
