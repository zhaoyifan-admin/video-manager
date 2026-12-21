-- ============================================================================
-- schema_orphan_menu_cleanup.sql：清理「孤儿菜单行」及其授权引用。
--
-- 作用：
--   1) 把 sys_menu 中父菜单已不存在的行（parent_id 指向不存在的菜单）归档到
--      sys_menu_orphan_archive，并删除该行；
--   2) 归档并删除 sys_role_menu 中指向这些孤儿行的授权引用；
--   3) 清理各语言 i18n 词条表中 ref_id 指向孤儿行的词条；
--   4) 递增 sys_config.permission_version 使权限缓存失效。
--
-- 背景：校务「菜单授权」单页（school-system-menu）下线时删掉了父菜单行，
--      其按钮行 school-system-menu-assign（id=5522，权限码 school:system:menu:assign）
--      残留成为孤儿。授权视图按菜单平铺下发，前端建树时找不到父节点，
--      会把它当成根节点渲染成「按钮 · 分配菜单 · school:system:menu:assign」。
--
-- 幂等性：可重复执行（首次归档+删除，后续无匹配行，语句均为 no-op）；
--         information_schema 判表存在 + PREPARE/EXECUTE 保证 i18n 清理在
--         缺语言表的库上也安全。
--
-- 依赖：sys_menu / sys_role_menu / sys_config；i18n 表按实际存在的语言表处理。
--
-- 回滚：rollback_orphan_menu_cleanup.sql —— 从两张归档表原样恢复菜单行与授权引用。
--
-- 校验：SELECT COUNT(*) FROM sys_menu m WHERE m.parent_id <> 0
--         AND NOT EXISTS (SELECT 1 FROM sys_menu p WHERE p.id = m.parent_id);
--       结果应为 0。
-- ============================================================================

-- 1) 归档表：记录被清理的孤儿菜单行与其授权引用，供回滚原样恢复。
CREATE TABLE IF NOT EXISTS sys_menu_orphan_archive LIKE sys_menu;

CREATE TABLE IF NOT EXISTS sys_role_menu_orphan_archive LIKE sys_role_menu;

-- 2) 归档孤儿菜单行。
INSERT IGNORE INTO sys_menu_orphan_archive
  (id, menu_code, parent_id, parent_code, menu_type, title, route_path,
   component_key, redirect_path, icon_key, permission_code, link_url,
   visible_flag, cache_flag, sort_no, status, sub_code, created_at,
   component_props, route_hidden, is_home)
SELECT m.id, m.menu_code, m.parent_id, m.parent_code, m.menu_type, m.title,
       m.route_path, m.component_key, m.redirect_path, m.icon_key,
       m.permission_code, m.link_url, m.visible_flag, m.cache_flag, m.sort_no,
       m.status, m.sub_code, m.created_at, m.component_props, m.route_hidden,
       m.is_home
FROM sys_menu m
WHERE m.parent_id <> 0
  AND NOT EXISTS (SELECT 1 FROM sys_menu p WHERE p.id = m.parent_id);

-- 3) 归档孤儿行的授权引用。
INSERT IGNORE INTO sys_role_menu_orphan_archive (customer_id, role_id, menu_id)
SELECT rm.customer_id, rm.role_id, rm.menu_id
FROM sys_role_menu rm
JOIN sys_menu_orphan_archive a ON a.id = rm.menu_id;

-- 4) 删除授权引用与孤儿菜单行。
DELETE rm FROM sys_role_menu rm
JOIN sys_menu_orphan_archive a ON a.id = rm.menu_id;

DELETE m FROM sys_menu m
JOIN sys_menu_orphan_archive a ON a.id = m.id;

-- 5) 清理 i18n 词条：按实际存在的语言表逐个处理（缺表则跳过）。
SET @i18n_tables = 'sys_i18n_zh_cn_menu,sys_i18n_zh_cn_menu_button,'
                    'sys_i18n_en_us_menu,sys_i18n_en_us_menu_button,'
                    'sys_i18n_ja_menu,sys_i18n_ja_menu_button';

-- 5.1) 菜单词条表（ref_id 指向菜单行）。
SET @i18n_table = 'sys_i18n_zh_cn_menu';
SET @exists = (SELECT COUNT(*) FROM information_schema.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = @i18n_table);
SET @sql = IF(@exists > 0,
  'DELETE i FROM sys_i18n_zh_cn_menu i JOIN sys_menu_orphan_archive a ON a.id = i.ref_id',
  'DO 0');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @i18n_table = 'sys_i18n_en_us_menu';
SET @exists = (SELECT COUNT(*) FROM information_schema.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = @i18n_table);
SET @sql = IF(@exists > 0,
  'DELETE i FROM sys_i18n_en_us_menu i JOIN sys_menu_orphan_archive a ON a.id = i.ref_id',
  'DO 0');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @i18n_table = 'sys_i18n_ja_menu';
SET @exists = (SELECT COUNT(*) FROM information_schema.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = @i18n_table);
SET @sql = IF(@exists > 0,
  'DELETE i FROM sys_i18n_ja_menu i JOIN sys_menu_orphan_archive a ON a.id = i.ref_id',
  'DO 0');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 5.2) 按钮词条表。
SET @i18n_table = 'sys_i18n_zh_cn_menu_button';
SET @exists = (SELECT COUNT(*) FROM information_schema.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = @i18n_table);
SET @sql = IF(@exists > 0,
  'DELETE i FROM sys_i18n_zh_cn_menu_button i JOIN sys_menu_orphan_archive a ON a.id = i.ref_id',
  'DO 0');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @i18n_table = 'sys_i18n_en_us_menu_button';
SET @exists = (SELECT COUNT(*) FROM information_schema.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = @i18n_table);
SET @sql = IF(@exists > 0,
  'DELETE i FROM sys_i18n_en_us_menu_button i JOIN sys_menu_orphan_archive a ON a.id = i.ref_id',
  'DO 0');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @i18n_table = 'sys_i18n_ja_menu_button';
SET @exists = (SELECT COUNT(*) FROM information_schema.TABLES
               WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = @i18n_table);
SET @sql = IF(@exists > 0,
  'DELETE i FROM sys_i18n_ja_menu_button i JOIN sys_menu_orphan_archive a ON a.id = i.ref_id',
  'DO 0');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 6) 权限缓存失效：菜单/授权变更后递增版本号。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
