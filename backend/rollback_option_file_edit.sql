-- =====================================================================
-- rollback_option_file_edit.sql
-- 回滚 schema_option_file_edit.sql：移除「编辑配置文件」按钮及其授权
-- =====================================================================
USE video_manager;

-- 1) 授权行（先删子，防孤儿）
DELETE rm FROM sys_role_menu rm
  JOIN sys_menu m ON m.id = rm.menu_id
 WHERE m.menu_code = 'system-option-file-btn-edit';

-- 2) 按钮行
DELETE FROM sys_menu WHERE menu_code = 'system-option-file-btn-edit';

-- 3) 权限版本递增，刷新前端菜单/权限缓存
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
