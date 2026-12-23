-- =====================================================================
-- schema_option_file_edit.sql (A 类·装机基线)
-- 「配置文件管理」编辑按钮：system:option:edit 权限码 + admin 授权
-- 用途：配置文件管理页菜单行「编辑」动作的后端权限收口
-- 幂等：NOT EXISTS 判行，重复执行安全
-- 回滚：rollback_option_file_edit.sql
-- =====================================================================
USE video_manager;

-- 1) 按钮行：编辑配置（挂配置文件管理菜单，sort=1 位于删除(2)之前）
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-option-file-btn-edit',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-option-file' LIMIT 1),
       'BUTTON', '编辑配置文件', 'system:option:edit', 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-option-file-btn-edit');

-- 2) 管理员角色授权（平台运营方维度 customer_id=1；superadmin 走 '*' 无需处理）
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.menu_code = 'system-option-file-btn-edit'
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 3) 权限版本递增，刷新前端菜单/权限缓存
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- 4) 验证
SELECT m.menu_code, m.title, m.permission_code
FROM sys_menu m WHERE m.menu_code = 'system-option-file-btn-edit';
