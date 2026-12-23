-- =====================================================================
-- rollback_option_file_menu.sql
-- 回滚 schema_option_file_menu.sql：移除「配置文件管理」菜单/按钮/组件注册/授权
-- 注意：仅回滚菜单登记，sys_option_file 表与接口保留（rollback_option_file.sql 另行处理）
-- =====================================================================
USE video_manager;

-- 1) 授权行（先删子，防孤儿；编辑按钮由 rollback_option_file_edit.sql 单独处理，此处兜底）
DELETE rm FROM sys_role_menu rm
  JOIN sys_menu m ON m.id = rm.menu_id
 WHERE m.menu_code IN ('system-option-file', 'system-option-file-btn-delete', 'system-option-file-btn-edit');

-- 2) 按钮 + 菜单
DELETE FROM sys_menu WHERE menu_code IN ('system-option-file', 'system-option-file-btn-delete', 'system-option-file-btn-edit');

-- 3) 组件注册
DELETE FROM sys_menu_component WHERE component_key = 'OptionFilePage';

-- 4) 权限版本递增，刷新前端菜单缓存
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
