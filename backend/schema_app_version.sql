-- 应用版本管理与自助更新：新建表 + 菜单/按钮权限（前滚，幂等）
-- 作用：每次业务变更打包 zip 上传（版本号 + 更新描述），发布后经通知体系下发，
--       管理员在「版本管理」页应用更新（原子替换 apps/<code>/dist），支持回滚。
--       apply/rollback 仅管理员（admin 角色自动获得全部菜单）；普通用户仅收通知。
-- 执行：mysql -u<user> -p<db> < backend/schema_app_version.sql
-- 回滚：backend/rollback_app_version.sql

-- ---------- 1. 版本表 ----------
CREATE TABLE IF NOT EXISTS sys_app_version (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '版本 ID',
  sub_code     VARCHAR(64) NOT NULL DEFAULT 'main' COMMENT '所属系统编码：main/video/property/school',
  version      VARCHAR(32) NOT NULL COMMENT '版本号（semver，如 1.4.0）',
  description  TEXT COMMENT '更新描述：发布后随通知下发并在更新确认弹窗展示',
  file_name    VARCHAR(255) NOT NULL DEFAULT '' COMMENT '包文件名（zip）',
  file_size    BIGINT NOT NULL DEFAULT 0 COMMENT '包大小（字节）',
  file_hash    VARCHAR(64) NOT NULL DEFAULT '' COMMENT '包 sha256 校验值',
  status       ENUM('DRAFT','PUBLISHED','ROLLED_BACK') NOT NULL DEFAULT 'DRAFT' COMMENT '状态：草稿/已发布/已回滚',
  created_by   INT UNSIGNED NULL COMMENT '上传人 users.id',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',
  published_at DATETIME NULL DEFAULT NULL COMMENT '发布时间（发布时下发更新通知）',
  applied_at   DATETIME NULL DEFAULT NULL COMMENT '最近一次应用到 dist 的时间',
  applied_by   INT UNSIGNED NULL COMMENT '最近一次应用人 users.id',
  UNIQUE KEY uk_sub_version (sub_code, version),
  KEY idx_version_status (status, sub_code)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='应用版本：前端包上传/发布/应用/回滚';

-- 用户知晓/采纳回执：普通用户「知道了」落 IGNORED，管理员应用落 UPDATED。
CREATE TABLE IF NOT EXISTS sys_version_ack (
  version_id INT UNSIGNED NOT NULL COMMENT '版本 ID，指向 sys_app_version.id',
  user_id    INT UNSIGNED NOT NULL COMMENT '用户 users.id',
  action     ENUM('UPDATED','IGNORED') NOT NULL COMMENT 'UPDATED=已应用/已刷新，IGNORED=知晓',
  ack_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '回执时间，重复确认不覆盖',
  PRIMARY KEY (version_id, user_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='版本更新回执：触达与采纳统计';

-- ---------- 2. 菜单与按钮权限（父级：system-root 系统管理） ----------
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('system-version', 'system-root', 'MENU', '版本管理', '/main/system/version', 'VersionManagePage', 'upload', 'system:version:list', 190, 1, 0),
  ('system-version-create',  'system-version', 'BUTTON', '上传版本', '', '', '', 'system:version:create',  191, 0, 0),
  ('system-version-publish', 'system-version', 'BUTTON', '发布版本', '', '', '', 'system:version:publish', 192, 0, 0),
  ('system-version-apply',   'system-version', 'BUTTON', '应用更新', '', '', '', 'system:version:apply',   193, 0, 0),
  ('system-version-rollback','system-version', 'BUTTON', '回滚版本', '', '', '', 'system:version:rollback',194, 0, 0),
  ('system-version-delete',  'system-version', 'BUTTON', '删除草稿', '', '', '', 'system:version:delete',  195, 0, 0);

-- 补齐新菜单的 parent_id（与基线 seed 的统一回填等价，仅针对本批新增）。
UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code = 'system-root' AND m.menu_code = 'system-version';

-- ---------- 3. 动态路由组件登记（component_path 驱动，无需改前端路由表） ----------
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, label, component_path, sort_no)
VALUES
  ('main', 'VersionManagePage', '版本管理', 'system/VersionManagePage.vue', 145);

-- ---------- 4. 英文菜单译文 ----------
INSERT INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', 'Version Management'
FROM sys_menu m
WHERE m.menu_code = 'system-version'
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- ---------- 5. 权限缓存失效 ----------
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
