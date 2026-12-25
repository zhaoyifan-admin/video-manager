-- 审计总开关（前滚，幂等）
-- 1) sys_config 新增 audit_enabled，默认 0（关闭）：新装 / 未配置都不记录日志；
--    纳入 INTERNAL_KEYS（见 core/modules/system/configs.py），通用配置页只读不可改，
--    只能通过日志页专用开关 + system:audit:toggle 权限切换。
INSERT INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
SELECT 'audit_enabled', '0', 'security', 'bool', 1, '审计总开关：1 记录操作/登录/异常日志，0 关闭（默认）'
WHERE NOT EXISTS (SELECT 1 FROM sys_config WHERE config_key = 'audit_enabled');

-- 2) 专用权限按钮，挂在「参数配置」菜单下（BUTTON←MENU 层级规则），超管 '*' 通配自动拥有。
INSERT INTO sys_menu (menu_code, parent_id, parent_code, menu_type, title, route_path,
                      component_key, icon_key, permission_code, visible_flag, cache_flag,
                      sort_no, status, sub_code)
SELECT 'system-audit-toggle', id, 'system-config', 'BUTTON', '切换审计开关', '', '', 'switch',
       'system:audit:toggle', 0, 0, 175, 1, 'main'
FROM sys_menu WHERE menu_code = 'system-config'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'system-audit-toggle');

-- 3) 递增权限版本号，让前端授权树 / 权限缓存刷新出新按钮。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
