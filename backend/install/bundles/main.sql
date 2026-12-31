-- ========================================================================
-- 装机脚本 · 平台（主系统）（main）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：统一登录、动态菜单、RBAC、多客户与审计；公共基线已建立全部基础表
-- 执行顺序：先 common.sql，再所选系统的分组文件
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

USE video_manager;

-- ------------------------------------------------------------------------
-- [1/2] SOURCE: sql/main/schema_log_clear.sql
-- ------------------------------------------------------------------------
-- 日志清空权限按钮：新增三个 BUTTON 行，挂到对应日志菜单下。
-- 幂等，可重复执行。执行：mysql -u<user> -p<db> < backend/sql/main/schema_log_clear.sql
-- 回滚：backend/sql/main/rollback_log_clear.sql
--
-- 权限说明：超管按设计由后端下发全量 '*'，自动拥有清空权限；
-- 普通角色需在「角色管理 → 分配权限」中显式勾选对应按钮才可执行清空。

INSERT INTO sys_menu
  (menu_code, parent_id, parent_code, menu_type, title, route_path, component_key,
   icon_key, permission_code, visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'log-operation-clear', id, 'log-operation', 'BUTTON', '清空操作日志', '', '',
       'delete', 'log:operation:clear', 0, 0, 211, 1, 'main'
FROM sys_menu WHERE menu_code = 'log-operation'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'log-operation-clear');

INSERT INTO sys_menu
  (menu_code, parent_id, parent_code, menu_type, title, route_path, component_key,
   icon_key, permission_code, visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'log-login-clear', id, 'log-login', 'BUTTON', '清空登录日志', '', '',
       'delete', 'log:login:clear', 0, 0, 221, 1, 'main'
FROM sys_menu WHERE menu_code = 'log-login'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'log-login-clear');

INSERT INTO sys_menu
  (menu_code, parent_id, parent_code, menu_type, title, route_path, component_key,
   icon_key, permission_code, visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'log-exception-clear', id, 'log-exception', 'BUTTON', '清空异常日志', '', '',
       'delete', 'log:exception:clear', 0, 0, 231, 1, 'main'
FROM sys_menu WHERE menu_code = 'log-exception'
  AND NOT EXISTS (SELECT 1 FROM sys_menu m WHERE m.menu_code = 'log-exception-clear');

-- 组件/权限变更递增版本号，让前端菜单与权限缓存立即失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [2/2] SOURCE: sql/main/schema_blind_box_catalog.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- schema_blind_box_catalog.sql (A 类·装机基线)
-- 主系统「盲盒图鉴」：泡泡玛特 / TNTSPACE 全系列款式图鉴页面接入
-- 页面由中台 Vue 组件渲染，数据源入 catalog_series / catalog_style，
-- 由 backend/scripts/import_blind_box_catalog.py 幂等导入（源数据 backend/data/blind_box_catalog.json）
-- 幂等：NOT EXISTS 判行 + INSERT IGNORE；重复执行安全
-- 回滚：backend/sql/main/rollback_blind_box_catalog.sql
-- =====================================================================
USE video_manager;

-- 0) 图鉴数据源：系列表与款式表
CREATE TABLE IF NOT EXISTS catalog_series (
  id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  brand            VARCHAR(20)   NOT NULL COMMENT '品牌：popmart | tntspace',
  series_no        INT UNSIGNED  NOT NULL COMMENT '来源系列序号',
  series_key       VARCHAR(191)  NOT NULL DEFAULT '' COMMENT '来源系列唯一键',
  title            VARCHAR(255)  NOT NULL COMMENT '系列名称',
  ip_category      VARCHAR(100)  NOT NULL DEFAULT '' COMMENT 'IP / 产品线分类',
  generation       VARCHAR(100)  NOT NULL DEFAULT '' COMMENT '代次（隐社制作组图鉴口径）',
  is_on_sale       TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '是否官网抽盒在售（popmart）',
  has_official_art TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '是否有官方封面图',
  is_ip_placeholder TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否 IP 形象占位图（tntspace）',
  cover_art        VARCHAR(4096) NOT NULL DEFAULT '' COMMENT '系列封面图 URL（含内联 SVG 占位图）',
  cover_origin     VARCHAR(120)  NOT NULL DEFAULT '' COMMENT '封面图来源标注',
  sources_json     VARCHAR(500)  NOT NULL DEFAULT '[]' COMMENT '资料来源列表 JSON（tntspace）',
  release_date     VARCHAR(40)   NOT NULL DEFAULT '' COMMENT '发售日期（tntspace）',
  style_count      INT UNSIGNED  NOT NULL DEFAULT 0 COMMENT '款式总数',
  secret_count     INT UNSIGNED  NOT NULL DEFAULT 0 COMMENT '隐藏 / 惊喜款数量',
  reference_price  DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '单盒参考价（元）',
  box_price        DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '整端 / 端盒参考价（元）',
  created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_brand_series (brand, series_no),
  KEY idx_brand_ip (brand, ip_category),
  KEY idx_brand_sale (brand, is_on_sale),
  KEY idx_brand_art (brand, has_official_art)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='盲盒图鉴系列主表（泡泡玛特 / TNTSPACE）';

CREATE TABLE IF NOT EXISTS catalog_style (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  brand       VARCHAR(20)   NOT NULL COMMENT '品牌：popmart | tntspace',
  series_id   INT UNSIGNED  NOT NULL COMMENT 'catalog_series.id',
  style_no    INT UNSIGNED  NOT NULL COMMENT '系列内款式序号（从 1 起）',
  style_name  VARCHAR(255)  NOT NULL COMMENT '款式中文名 / 原始名',
  style_en    VARCHAR(255)  NOT NULL DEFAULT '' COMMENT '款式英文名（popmart）',
  weight      VARCHAR(40)   NOT NULL DEFAULT '' COMMENT '含盒参考重量（popmart）',
  is_secret   TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '是否隐藏 / 惊喜款',
  art_url     VARCHAR(2048) NOT NULL DEFAULT '' COMMENT '款式图 URL',
  reference_price DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT '款式参考价（元，隐藏款可为市场参考价）',
  UNIQUE KEY uk_series_style (series_id, style_no),
  KEY idx_brand_secret (brand, is_secret),
  KEY idx_style_name (style_name)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='盲盒图鉴款式明细表';

CREATE TABLE IF NOT EXISTS catalog_ownership (
  id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  user_id    INT UNSIGNED NOT NULL COMMENT '所属用户 users.id（个人收藏进度）',
  brand      VARCHAR(20)  NOT NULL COMMENT '品牌：popmart | tntspace',
  series_id  INT UNSIGNED NOT NULL COMMENT 'catalog_series.id',
  style_id   INT UNSIGNED NOT NULL COMMENT 'catalog_style.id',
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '标记时间',
  UNIQUE KEY uk_user_style (user_id, style_id),
  KEY idx_user_brand (user_id, brand),
  KEY idx_series (series_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='盲盒图鉴个人已拥有款式记录表';

CREATE TABLE IF NOT EXISTS catalog_wishlist (
  id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  user_id    INT UNSIGNED NOT NULL COMMENT '所属用户 users.id（个人心愿单）',
  brand      VARCHAR(20)  NOT NULL COMMENT '品牌：popmart | tntspace',
  series_id  INT UNSIGNED NOT NULL COMMENT 'catalog_series.id',
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '加入时间',
  UNIQUE KEY uk_user_series (user_id, series_id),
  KEY idx_user_brand (user_id, brand),
  KEY idx_series (series_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='盲盒图鉴个人心愿单系列表';

-- 存量库扩容（MODIFY COLUMN 幂等，可重复执行）
ALTER TABLE catalog_series MODIFY COLUMN cover_art VARCHAR(4096) NOT NULL DEFAULT '' COMMENT '系列封面图 URL（含内联 SVG 占位图）';
ALTER TABLE catalog_style  MODIFY COLUMN art_url  VARCHAR(2048) NOT NULL DEFAULT '' COMMENT '款式图 URL';

-- 存量库补齐参考价字段（information_schema 判列 + PREPARE，幂等）
SET @catalog_add = IF(
  (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'catalog_series' AND COLUMN_NAME = 'reference_price') = 0,
  'ALTER TABLE catalog_series ADD COLUMN reference_price DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT ''单盒参考价（元）''',
  'SELECT 1'
);
PREPARE catalog_alter FROM @catalog_add; EXECUTE catalog_alter; DEALLOCATE PREPARE catalog_alter;

SET @catalog_add = IF(
  (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'catalog_series' AND COLUMN_NAME = 'box_price') = 0,
  'ALTER TABLE catalog_series ADD COLUMN box_price DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT ''整端 / 端盒参考价（元）''',
  'SELECT 1'
);
PREPARE catalog_alter FROM @catalog_add; EXECUTE catalog_alter; DEALLOCATE PREPARE catalog_alter;

SET @catalog_add = IF(
  (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'catalog_style' AND COLUMN_NAME = 'reference_price') = 0,
  'ALTER TABLE catalog_style ADD COLUMN reference_price DECIMAL(10,2) NOT NULL DEFAULT 0.00 COMMENT ''款式参考价（元，隐藏款可为市场参考价）''',
  'SELECT 1'
);
PREPARE catalog_alter FROM @catalog_add; EXECUTE catalog_alter; DEALLOCATE PREPARE catalog_alter;

-- 1) 一级目录：盲盒图鉴（不设 component_key，动态路由自动 redirect 至首个可见子菜单）
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, icon_key,
   visible_flag, sort_no, status, sub_code)
SELECT 'blind-box-catalog', 0, 'DIR', '盲盒图鉴', '/main/catalog', 'el-icon-present',
       1, 60, 1, 'main'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'blind-box-catalog');

-- 2) 页面菜单：泡泡玛特 / TNTSPACE
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'catalog-popmart',
       (SELECT id FROM sys_menu WHERE menu_code = 'blind-box-catalog' LIMIT 1),
       'MENU', '泡泡玛特图鉴', '/main/catalog/popmart',
       'PopmartCatalogPage', 'catalog:popmart:list', 1, 0, 10, 1, 'main'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'catalog-popmart');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'catalog-tntspace',
       (SELECT id FROM sys_menu WHERE menu_code = 'blind-box-catalog' LIMIT 1),
       'MENU', 'TNTSPACE图鉴', '/main/catalog/tntspace',
       'TntspaceCatalogPage', 'catalog:tntspace:list', 1, 0, 20, 1, 'main'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'catalog-tntspace');

-- 3) 组件注册表：动态路由按 component_path 解析（纯静态图鉴，无需 option_key）
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, component_path, path_type, label, sort_no)
VALUES
  ('main', 'PopmartCatalogPage',  'catalog/PopmartCatalogPage.vue',  'MENU', '泡泡玛特盲盒图鉴', 210),
  ('main', 'TntspaceCatalogPage', 'catalog/TntspaceCatalogPage.vue', 'MENU', 'TNTSPACE盲盒图鉴', 220);

-- 4) 管理员角色授权（平台运营方维度 customer_id=1；superadmin 走 '*' 无需处理）
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m
    ON m.menu_code IN ('blind-box-catalog', 'catalog-popmart', 'catalog-tntspace')
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 5) 图鉴维护 BUTTON 权限码（系列与款式增删改）
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, permission_code, visible_flag, sort_no, status, sub_code)
SELECT 'catalog-popmart-manage', m.id, 'BUTTON', '泡泡玛特图鉴维护', 'catalog:popmart:manage',
       0, 30, 1, 'main'
  FROM sys_menu m
 WHERE m.menu_code = 'catalog-popmart'
   AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'catalog-popmart-manage');

INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, permission_code, visible_flag, sort_no, status, sub_code)
SELECT 'catalog-tntspace-manage', m.id, 'BUTTON', 'TNTSPACE图鉴维护', 'catalog:tntspace:manage',
       0, 30, 1, 'main'
  FROM sys_menu m
 WHERE m.menu_code = 'catalog-tntspace'
   AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'catalog-tntspace-manage');

INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m
    ON m.menu_code IN ('catalog-popmart-manage', 'catalog-tntspace-manage')
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 6) 递增权限版本，触发前端菜单与路由缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
