-- =====================================================================
-- schema_option_file_menu.sql (A 类·装机基线)
-- 「配置文件管理」页面：tvue crud optionFileBtn 配置文件的查看/删除管理页
-- 用途：主系统 > 系统管理 > 配置文件管理；数据源 sys_option_file
-- 幂等：NOT EXISTS 判行，重复执行安全
-- 回滚：rollback_option_file_menu.sql
-- =====================================================================
USE video_manager;

-- 1) 菜单行：挂系统管理(id=1)，sort=195，component_key 须已登记组件注册表
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'system-option-file', 1, 'MENU', '配置文件管理', '/main/system/option-file',
       'OptionFilePage', 'system:option:list', 1, 0, 195, 1, 'main'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-option-file');

-- 2) 按钮行：删除配置
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-option-file-btn-delete',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-option-file' LIMIT 1),
       'BUTTON', '删除配置文件', 'system:option:delete', 2, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-option-file-btn-delete');

-- 3) 组件注册表：动态路由按登记路径解析
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, label, component_path, sort_no)
VALUES
  ('main', 'OptionFilePage', '配置文件管理', 'system/OptionFilePage.vue', 195);

-- 4) 管理员角色授权（平台运营方维度 customer_id=1；superadmin 走 '*' 无需处理）
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.menu_code IN ('system-option-file', 'system-option-file-btn-delete')
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 5) 验证
SELECT m.menu_code, m.title, m.permission_code, c.component_path
FROM sys_menu m
LEFT JOIN sys_menu_component c
  ON c.component_key = m.component_key AND c.sub_code = 'main'
WHERE m.menu_code IN ('system-option-file', 'system-option-file-btn-delete');
