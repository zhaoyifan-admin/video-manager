-- ========================================================================
-- 装机脚本 · 公共预设（common）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：涉及每个系统的预设脚本，任何系统装机/回滚均须执行。
-- 执行顺序：先 common.sql，再所选系统的分组文件
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

USE video_manager;

-- ------------------------------------------------------------------------
-- [1/22] SOURCE: sql/common/base_schema.sql
-- ------------------------------------------------------------------------
-- 视频管理系统数据库初始化脚本
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < schema.sql

CREATE DATABASE IF NOT EXISTS video_manager
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE video_manager;

-- 标签表：一个标签可挂到多个视频（多对多）
-- 普通用户可提交新标签，经管理员审核通过（audit_status=1）后才发布（is_published=1）对其他用户可见
CREATE TABLE IF NOT EXISTS tags (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  name         VARCHAR(50) NOT NULL UNIQUE COMMENT '标签名称',
  is_published TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否发布：1 已发布（普通用户可见） 0 未发布',
  audit_status TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0 待审核 1 已通过 2 已驳回（普通用户创建的标签需审核通过才发布）',
  audit_reason VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由：管理员驳回时必填，展示给标签创建者',
  created_by   INT UNSIGNED NULL COMMENT '创建者用户 ID（管理员创建为 NULL），用于审核追踪',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='标签表：一个标签可挂到多个视频（多对多）；普通用户可提交新标签，经管理员审核通过后发布';

-- 存量库升级：补齐 is_published 列（幂等）
-- 通过 ALTER 补列时用 DEFAULT 1，让补列瞬间存在的旧标签一次性全部置为已发布（不影响正常运行后的发布/下架操作）
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'tags' AND column_name = 'is_published'
);
SET @ddl = IF(
  @col_exists = 0,
  'ALTER TABLE tags ADD COLUMN is_published TINYINT(1) NOT NULL DEFAULT 1 COMMENT ''是否发布：0 未发布（普通用户不可见） 1 已发布'' AFTER name',
  'SELECT ''tags.is_published 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量库升级：补齐标签审核相关列（幂等）
SET @tag_audit = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'tags' AND column_name = 'audit_status'
);
SET @tag_audit_ddl = IF(
  @tag_audit = 0,
  "ALTER TABLE tags ADD COLUMN audit_status TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0 待审核 1 已通过 2 已驳回' AFTER is_published",
  'SELECT ''tags.audit_status 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @tag_audit_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @tag_reason = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'tags' AND column_name = 'audit_reason'
);
SET @tag_reason_ddl = IF(
  @tag_reason = 0,
  "ALTER TABLE tags ADD COLUMN audit_reason VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由：管理员驳回时必填' AFTER audit_status",
  'SELECT ''tags.audit_reason 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @tag_reason_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @tag_by = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'tags' AND column_name = 'created_by'
);
SET @tag_by_ddl = IF(
  @tag_by = 0,
  'ALTER TABLE tags ADD COLUMN created_by INT UNSIGNED NULL COMMENT ''创建者用户 ID（管理员创建为 NULL）'' AFTER audit_reason',
  'SELECT ''tags.created_by 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @tag_by_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @tag_upd = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'tags' AND column_name = 'updated_at'
);
SET @tag_upd_ddl = IF(
  @tag_upd = 0,
  'ALTER TABLE tags ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT ''更新时间'' AFTER created_at',
  'SELECT ''tags.updated_at 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @tag_upd_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量库回填：旧标签（管理员创建、created_by 为空）补列后 audit_status 默认为 0（待审核），
-- 但旧标签本就是已发布状态，这里统一置为已通过（1），避免“已发布却待审核”的矛盾
UPDATE tags SET audit_status = 1 WHERE created_by IS NULL AND audit_status = 0;

-- 标签审核留痕表：只追加、不修改，记录一条标签从提交到每次审核的完整轨迹
-- action：submit 提交审核 / resubmit 重新提交 / approve 审核通过 / reject 审核驳回 / auto_approve 管理员免审通过
CREATE TABLE IF NOT EXISTS tag_audit_logs (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  tag_id        INT UNSIGNED NOT NULL COMMENT '标签 ID',
  action        VARCHAR(24) NOT NULL COMMENT '动作：submit/resubmit/approve/reject/auto_approve',
  from_status   TINYINT NULL COMMENT '变更前审核状态（首次提交为 NULL）',
  to_status     TINYINT NOT NULL COMMENT '变更后审核状态：0 待审核 1 已通过 2 已驳回',
  operator_id   INT UNSIGNED NULL COMMENT '操作人 ID（系统补录为 NULL）',
  operator_name VARCHAR(50) NOT NULL DEFAULT '' COMMENT '操作人名称快照',
  reason        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由 / 动作说明',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '留痕时间',
  KEY idx_tag_time (tag_id, created_at),
  KEY idx_created (created_at),
  CONSTRAINT fk_tag_log_tag FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='标签审核留痕表：只追加、不修改，记录一条标签从提交到每次审核的完整轨迹';

-- 影视类型表：单选分类（如 电影 / 电视剧 / 动漫）
-- 普通用户可提交新类型，经管理员审核通过（audit_status=1）后才发布（is_published=1）对其他用户可见
CREATE TABLE IF NOT EXISTS types (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  name         VARCHAR(50) NOT NULL UNIQUE COMMENT '类型名称（如 电影 / 电视剧 / 动漫）',
  is_published TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否发布：1 已发布（普通用户可见） 0 未发布',
  audit_status TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0 待审核 1 已通过 2 已驳回（普通用户创建的类型需审核通过才发布）',
  audit_reason VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由：管理员驳回时必填，展示给类型创建者',
  created_by   INT UNSIGNED NULL COMMENT '创建者用户 ID（管理员创建为 NULL），用于审核追踪',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='影视类型表：单选分类（电影 / 电视剧 / 动漫 / 纪录片 / 综艺）；普通用户可提交新类型，经管理员审核通过后发布';

-- 预置常用类型（已存在则跳过）
INSERT IGNORE INTO types (name) VALUES
  ('电影'), ('电视剧'), ('动漫'), ('纪录片'), ('综艺');

-- 存量库升级：补齐影视类型审核相关列（幂等）
SET @type_pub = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'types' AND column_name = 'is_published'
);
SET @type_pub_ddl = IF(
  @type_pub = 0,
  'ALTER TABLE types ADD COLUMN is_published TINYINT(1) NOT NULL DEFAULT 1 COMMENT ''是否发布：0 未发布 1 已发布'' AFTER name',
  'SELECT ''types.is_published 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @type_pub_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @type_audit = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'types' AND column_name = 'audit_status'
);
SET @type_audit_ddl = IF(
  @type_audit = 0,
  "ALTER TABLE types ADD COLUMN audit_status TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0 待审核 1 已通过 2 已驳回' AFTER is_published",
  'SELECT ''types.audit_status 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @type_audit_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @type_reason = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'types' AND column_name = 'audit_reason'
);
SET @type_reason_ddl = IF(
  @type_reason = 0,
  "ALTER TABLE types ADD COLUMN audit_reason VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由：管理员驳回时必填' AFTER audit_status",
  'SELECT ''types.audit_reason 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @type_reason_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @type_by = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'types' AND column_name = 'created_by'
);
SET @type_by_ddl = IF(
  @type_by = 0,
  'ALTER TABLE types ADD COLUMN created_by INT UNSIGNED NULL COMMENT ''创建者用户 ID（管理员创建为 NULL）'' AFTER audit_reason',
  'SELECT ''types.created_by 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @type_by_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @type_upd = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'types' AND column_name = 'updated_at'
);
SET @type_upd_ddl = IF(
  @type_upd = 0,
  'ALTER TABLE types ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT ''更新时间'' AFTER created_at',
  'SELECT ''types.updated_at 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @type_upd_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量库回填：旧类型（管理员创建、created_by 为空）补列后 audit_status 默认为 0（待审核），
-- 但旧类型本就是已发布状态，这里统一置为已通过（1），避免“已发布却待审核”的矛盾
UPDATE types SET audit_status = 1, is_published = 1 WHERE created_by IS NULL AND audit_status = 0;

-- 影视类型审核留痕表：只追加、不修改，记录一条类型从提交到每次审核的完整轨迹
-- action：submit 提交审核 / resubmit 重新提交 / approve 审核通过 / reject 审核驳回 / auto_approve 管理员免审通过
CREATE TABLE IF NOT EXISTS type_audit_logs (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  type_id       INT UNSIGNED NOT NULL COMMENT '类型 ID',
  action        VARCHAR(24) NOT NULL COMMENT '动作：submit/resubmit/approve/reject/auto_approve',
  from_status   TINYINT NULL COMMENT '变更前审核状态（首次提交为 NULL）',
  to_status     TINYINT NOT NULL COMMENT '变更后审核状态：0 待审核 1 已通过 2 已驳回',
  operator_id   INT UNSIGNED NULL COMMENT '操作人 ID（系统补录为 NULL）',
  operator_name VARCHAR(50) NOT NULL DEFAULT '' COMMENT '操作人名称快照',
  reason        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由 / 动作说明',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '留痕时间',
  KEY idx_type_time (type_id, created_at),
  KEY idx_created (created_at),
  CONSTRAINT fk_type_log_type FOREIGN KEY (type_id) REFERENCES types (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='影视类型审核留痕表：只追加、不修改，记录一条类型从提交到每次审核的完整轨迹';

-- 用户表：登录账号，密码存哈希（pbkdf2）
-- role 层级：user 普通用户(1) / manager 管理员(2) / admin 超级管理员(3)
CREATE TABLE IF NOT EXISTS users (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  username      VARCHAR(50) NOT NULL UNIQUE COMMENT '登录用户名',
  password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希（pbkdf2）',
  role          VARCHAR(20) NOT NULL DEFAULT 'user' COMMENT '角色：user 普通用户 / manager 管理员 / admin 超级管理员',
  avatar        VARCHAR(255) NOT NULL DEFAULT '' COMMENT '头像相对路径（uploads/avatars/...），空串表示未设置，前端回退为首字母',
  session_token VARCHAR(64) NOT NULL DEFAULT '' COMMENT '当前有效会话令牌：登录时刷新，同账号新登录使旧会话失效（互踢下线）；空串表示尚无有效会话',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='用户表：登录账号，密码存哈希（pbkdf2）';

-- 存量库升级：补齐 avatar 列（幂等）
SET @avatar_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'avatar'
);
SET @avatar_ddl = IF(
  @avatar_exists = 0,
  "ALTER TABLE users ADD COLUMN avatar VARCHAR(255) NOT NULL DEFAULT '' COMMENT '头像相对路径（uploads/avatars/...），空串表示未设置' AFTER role",
  'SELECT ''users.avatar 已存在，跳过补列'' AS msg'
);
PREPARE avatar_stmt FROM @avatar_ddl;
EXECUTE avatar_stmt;
DEALLOCATE PREPARE avatar_stmt;

-- 存量库升级：补齐 session_token 列（幂等）——同账号互踢下线的会话令牌
SET @session_token_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'session_token'
);
SET @session_token_ddl = IF(
  @session_token_exists = 0,
  "ALTER TABLE users ADD COLUMN session_token VARCHAR(64) NOT NULL DEFAULT '' COMMENT '当前有效会话令牌：登录时刷新，同账号新登录使旧会话失效（互踢下线）' AFTER avatar",
  'SELECT ''users.session_token 已存在，跳过补列'' AS msg'
);
PREPARE session_token_stmt FROM @session_token_ddl;
EXECUTE session_token_stmt;
DEALLOCATE PREPARE session_token_stmt;

-- 合集：把多部影片归到一组（剧集 / 系列），可按合集筛选
CREATE TABLE IF NOT EXISTS collections (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  name        VARCHAR(100) NOT NULL UNIQUE COMMENT '合集名称',
  description VARCHAR(500) NOT NULL DEFAULT '' COMMENT '合集简介',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='合集表：把多部影片归到一组（剧集 / 系列），可按合集筛选';

-- 视频主表（数据按用户隔离：每个用户只能看到自己的视频）
CREATE TABLE IF NOT EXISTS videos (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  user_id     INT UNSIGNED NOT NULL COMMENT '归属用户',
  title       VARCHAR(200) NOT NULL COMMENT '视频标题',
  file_path   VARCHAR(500) NOT NULL DEFAULT '' COMMENT '本地路径或播放链接（须在媒体目录白名单内）',
  subtitle_path VARCHAR(500) NOT NULL DEFAULT '' COMMENT 'WebVTT 字幕文件路径',
  collection_id INT UNSIGNED NULL COMMENT '所属合集',
  type_id     INT UNSIGNED NULL COMMENT '影视类型',
  -- 【已废弃】收藏已改为按用户记录（见 video_favorites），此列仅为兼容旧库保留，不再读写
  is_favorite TINYINT(1) NOT NULL DEFAULT 0 COMMENT '【已废弃】收藏已改为按用户记录（见 video_favorites），此列仅为兼容旧库保留，不再读写',
  view_count  INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '点击/播放次数：打开播放页时 +1',
  is_public   TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否公开：0 私有 1 所有用户可观看',
  audit_status TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0 待审核 1 已通过 2 已驳回（未通过的视频不可公开给他人）',
  audit_reason VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由：管理员驳回时必填，展示给上传用户',
  description VARCHAR(1000) NOT NULL DEFAULT '' COMMENT '备注',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  KEY idx_title (title),
  KEY idx_user (user_id),
  KEY idx_status_public (audit_status, is_public),
  KEY idx_updated (updated_at),
  KEY idx_collection (collection_id),
  CONSTRAINT fk_video_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
  CONSTRAINT fk_video_type FOREIGN KEY (type_id) REFERENCES types (id) ON DELETE SET NULL,
  CONSTRAINT fk_video_collection FOREIGN KEY (collection_id) REFERENCES collections (id) ON DELETE SET NULL
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='视频主表（数据按用户隔离：每个用户只能看到自己的视频）';

-- 视频-标签 关联表（多对多，级联删除）
CREATE TABLE IF NOT EXISTS video_tags (
  video_id INT UNSIGNED NOT NULL COMMENT '视频 ID',
  tag_id   INT UNSIGNED NOT NULL COMMENT '标签 ID',
  PRIMARY KEY (video_id, tag_id),
  CONSTRAINT fk_vt_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE,
  CONSTRAINT fk_vt_tag   FOREIGN KEY (tag_id)   REFERENCES tags (id)   ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='视频-标签关联表（多对多，级联删除）';

-- 审核留痕表：只追加、不修改，记录一条视频从上传到每次审核的完整轨迹
-- action：submit 提交审核 / resubmit 修改后重新提交 / approve 审核通过 / reject 审核驳回 / auto_approve 管理员上传免审通过
-- operator_name 存名称快照，即使账号被删除，历史记录仍可追溯
CREATE TABLE IF NOT EXISTS video_audit_logs (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  video_id      INT UNSIGNED NOT NULL COMMENT '视频 ID',
  action        VARCHAR(24) NOT NULL COMMENT '动作：submit/resubmit/approve/reject/auto_approve',
  from_status   TINYINT NULL COMMENT '变更前审核状态（首次上传为 NULL）',
  to_status     TINYINT NOT NULL COMMENT '变更后审核状态：0 待审核 1 已通过 2 已驳回',
  operator_id   INT UNSIGNED NULL COMMENT '操作人 ID（系统补录为 NULL）',
  operator_name VARCHAR(50) NOT NULL DEFAULT '' COMMENT '操作人名称快照',
  reason        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由 / 动作说明',
  read_at       DATETIME NULL COMMENT '归属者查看该通知的时间（仅驳回记录有意义）',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '留痕时间',
  KEY idx_video_time (video_id, created_at),
  KEY idx_created (created_at),
  CONSTRAINT fk_audit_log_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='审核留痕表：只追加、不修改，记录一条视频从上传到每次审核的完整轨迹';

-- 按用户收藏表：同一视频可被多个用户各自收藏，收藏量 = COUNT(*)
-- 复合主键保证一个用户对一个视频只有一条记录；视频/用户删除时级联清理
CREATE TABLE IF NOT EXISTS video_favorites (
  user_id    INT UNSIGNED NOT NULL COMMENT '用户 ID',
  video_id   INT UNSIGNED NOT NULL COMMENT '视频 ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '收藏时间',
  PRIMARY KEY (user_id, video_id),
  KEY idx_fav_video (video_id),
  CONSTRAINT fk_fav_user  FOREIGN KEY (user_id)  REFERENCES users (id)  ON DELETE CASCADE,
  CONSTRAINT fk_fav_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='按用户收藏表：同一视频可被多个用户各自收藏，收藏量 = COUNT(*)';

-- 观看进度：按用户记录每个视频看到哪里，用于续播与「最近观看」
CREATE TABLE IF NOT EXISTS watch_history (
  user_id          INT UNSIGNED NOT NULL COMMENT '用户 ID',
  video_id         INT UNSIGNED NOT NULL COMMENT '视频 ID',
  position_seconds FLOAT NOT NULL DEFAULT 0 COMMENT '已播放进度（秒）',
  duration_seconds FLOAT NOT NULL DEFAULT 0 COMMENT '视频总时长（秒）',
  updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
  PRIMARY KEY (user_id, video_id),
  KEY idx_watch_updated (user_id, updated_at),
  CONSTRAINT fk_watch_user  FOREIGN KEY (user_id)  REFERENCES users (id)  ON DELETE CASCADE,
  CONSTRAINT fk_watch_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='观看进度表：按用户记录每个视频看到哪里，用于续播与「最近观看」';

-- 播放计数去重：同一用户对同一视频每天只累计一次，避免刷新页面刷高热度
CREATE TABLE IF NOT EXISTS video_view_daily (
  user_id   INT UNSIGNED NOT NULL COMMENT '用户 ID',
  video_id  INT UNSIGNED NOT NULL COMMENT '视频 ID',
  view_date DATE NOT NULL COMMENT '播放日期（按天去重）',
  PRIMARY KEY (user_id, video_id, view_date),
  CONSTRAINT fk_view_user  FOREIGN KEY (user_id)  REFERENCES users (id)  ON DELETE CASCADE,
  CONSTRAINT fk_view_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='播放计数去重表：同一用户对同一视频每天只累计一次，避免刷新刷高热度';

-- 用户自建片单：与系统合集(collections)完全隔离的多对多维度。
-- collections 是管理员单归属维度（videos.collection_id），不适合做用户片单；
-- 本表仅记录片单元信息，视频成员关系在 playlist_videos 中。同名约束仅限同一账号。
CREATE TABLE IF NOT EXISTS playlists (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '片单 ID',
  user_id     INT UNSIGNED NOT NULL COMMENT '归属用户 ID',
  name        VARCHAR(50)  NOT NULL COMMENT '片单名称',
  description VARCHAR(500) NOT NULL DEFAULT '' COMMENT '片单简介',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
  UNIQUE KEY uk_user_name (user_id, name),
  KEY idx_user_updated (user_id, updated_at),
  CONSTRAINT fk_playlist_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='用户自建片单：与系统合集隔离，管理员仅能管理自己的片单';

-- 片单-视频关联：多对多，带排序号（用户自定义片单内顺序）。
-- 级联删除：片单或视频被删时关联自动清理。
CREATE TABLE IF NOT EXISTS playlist_videos (
  playlist_id INT UNSIGNED NOT NULL COMMENT '片单 ID',
  video_id    INT UNSIGNED NOT NULL COMMENT '视频 ID',
  sort_order  INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '片单内排序号（越大越靠后）',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '加入时间',
  PRIMARY KEY (playlist_id, video_id),
  KEY idx_playlist_order (playlist_id, sort_order),
  KEY idx_video (video_id),
  CONSTRAINT fk_pv_playlist FOREIGN KEY (playlist_id) REFERENCES playlists (id) ON DELETE CASCADE,
  CONSTRAINT fk_pv_video    FOREIGN KEY (video_id)    REFERENCES videos (id)    ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='片单-视频关联表（多对多，带排序号，级联删除）';

-- ==================== 运营管理：合集审核 / 管理员操作审计 ====================

-- 存量库升级：合集补齐审核相关列（幂等，与 tags / types 同范式）
-- 普通用户可提交合集，审核通过后发布（is_published=1）才对全站可见；
-- 超级管理员可直接发布（免审通过）或暂不发布。
SET @col_pub_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'collections' AND column_name = 'is_published'
);
SET @col_pub_ddl = IF(@col_pub_exists = 0,
  "ALTER TABLE collections ADD COLUMN is_published TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否发布：1 全站可见' AFTER description",
  'SELECT ''collections.is_published 已存在，跳过补列'' AS msg');
PREPARE stmt FROM @col_pub_ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_status_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'collections' AND column_name = 'audit_status'
);
SET @col_status_ddl = IF(@col_status_exists = 0,
  "ALTER TABLE collections ADD COLUMN audit_status TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0 待审核 1 已通过 2 已驳回' AFTER is_published",
  'SELECT ''collections.audit_status 已存在，跳过补列'' AS msg');
PREPARE stmt FROM @col_status_ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_reason_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'collections' AND column_name = 'audit_reason'
);
SET @col_reason_ddl = IF(@col_reason_exists = 0,
  "ALTER TABLE collections ADD COLUMN audit_reason VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由，展示给创建者' AFTER audit_status",
  'SELECT ''collections.audit_reason 已存在，跳过补列'' AS msg');
PREPARE stmt FROM @col_reason_ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_creator_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'collections' AND column_name = 'created_by'
);
SET @col_creator_ddl = IF(@col_creator_exists = 0,
  "ALTER TABLE collections ADD COLUMN created_by INT UNSIGNED NULL COMMENT '提交者用户 ID，NULL 表示系统存量数据' AFTER audit_reason",
  'SELECT ''collections.created_by 已存在，跳过补列'' AS msg');
PREPARE stmt FROM @col_creator_ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 存量回填：升级前已存在的合集本就是全站可见，统一置为「已通过 + 已发布」，
-- 避免「已发布却待审核」的矛盾；新建的待审条目 created_by 非空，不会被误改。
UPDATE collections SET audit_status = 1, is_published = 1
WHERE created_by IS NULL AND audit_status = 0;

-- 合集审核留痕表：只追加、不修改，与 tag_audit_logs / type_audit_logs 同构
CREATE TABLE IF NOT EXISTS collection_audit_logs (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  collection_id   INT UNSIGNED NOT NULL COMMENT '合集 ID',
  action          VARCHAR(24) NOT NULL COMMENT '动作：submit/resubmit/approve/reject/auto_approve',
  from_status     TINYINT NULL COMMENT '变更前审核状态（首次提交为 NULL）',
  to_status       TINYINT NOT NULL COMMENT '变更后审核状态：0 待审核 1 已通过 2 已驳回',
  operator_id     INT UNSIGNED NULL COMMENT '操作人 ID',
  operator_name   VARCHAR(50) NOT NULL DEFAULT '' COMMENT '操作人名称快照',
  reason          VARCHAR(500) NOT NULL DEFAULT '' COMMENT '驳回理由 / 动作说明',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '留痕时间',
  KEY idx_collection_time (collection_id, created_at),
  KEY idx_created (created_at),
  CONSTRAINT fk_collection_log_collection FOREIGN KEY (collection_id)
    REFERENCES collections (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='合集审核留痕表：只追加、不修改';

-- 管理员操作审计：记录敏感管理动作（改角色 / 建账号 / 删视频 / 删合集 / 路径重定位 / 发布下架等）。
-- 操作人与对象均存名称快照，账号或对象删除后历史仍可追溯，因此不设外键。
CREATE TABLE IF NOT EXISTS admin_audit_logs (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  action          VARCHAR(32) NOT NULL COMMENT '动作：change_role/create_user/delete_video/delete_collection/relocate_videos/toggle_publish 等',
  target_type     VARCHAR(24) NOT NULL DEFAULT '' COMMENT '对象类型：user/video/collection/tag/type/path',
  target_id       INT UNSIGNED NULL COMMENT '对象 ID 快照',
  target_name     VARCHAR(200) NOT NULL DEFAULT '' COMMENT '对象名称快照',
  detail          VARCHAR(500) NOT NULL DEFAULT '' COMMENT '变更详情，如「普通用户 → 管理员」',
  operator_id     INT UNSIGNED NULL COMMENT '操作人 ID 快照',
  operator_name   VARCHAR(50) NOT NULL DEFAULT '' COMMENT '操作人名称快照',
  operator_role   VARCHAR(20) NOT NULL DEFAULT '' COMMENT '操作人角色快照',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
  KEY idx_created (created_at),
  KEY idx_action (action),
  KEY idx_operator (operator_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='管理员操作审计表：敏感管理动作只追加、不修改';

-- ============ 第四档：影片互动（评分 / 想看清单） ============
-- 评分与收藏相互独立：收藏表达「喜欢且已收」，评分表达量化评价，想看表达未来意向。
-- 三者各自按用户记录，同一部影片对不同用户互不影响；影片/账号删除时级联清理。
CREATE TABLE IF NOT EXISTS video_ratings (
  user_id    INT UNSIGNED NOT NULL COMMENT '评价人 ID',
  video_id   INT UNSIGNED NOT NULL COMMENT '影片 ID',
  score      TINYINT UNSIGNED NOT NULL COMMENT '星级 1~5，由接口校验范围',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '首次评分时间',
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近改分时间',
  PRIMARY KEY (user_id, video_id),
  KEY idx_rating_video (video_id),
  CONSTRAINT fk_rating_user  FOREIGN KEY (user_id)  REFERENCES users (id)  ON DELETE CASCADE,
  CONSTRAINT fk_rating_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='影片评分表：按用户 1~5 星，均分与评分人数由聚合查询得出';

CREATE TABLE IF NOT EXISTS video_watchlist (
  user_id    INT UNSIGNED NOT NULL COMMENT '用户 ID',
  video_id   INT UNSIGNED NOT NULL COMMENT '影片 ID',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '加入想看清单的时间',
  PRIMARY KEY (user_id, video_id),
  KEY idx_watchlist_video (video_id),
  CONSTRAINT fk_watchlist_user  FOREIGN KEY (user_id)  REFERENCES users (id)  ON DELETE CASCADE,
  CONSTRAINT fk_watchlist_video FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='想看清单：与收藏分离的「稍后观看」意向';

-- ==================== 平台化基座：RBAC / 菜单 / 权限缓存 ====================
-- 说明：沿用本文件既有范式（CREATE TABLE IF NOT EXISTS + 幂等 seed），
-- 不改动 users / videos 等存量表的语义；users.role 仅保留为「主角色快照」，
-- 与 sys_user_role 在同事务内同步（P1 起在多角色写入处保证）。

CREATE TABLE IF NOT EXISTS sys_role (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '角色 ID',
  role_code   VARCHAR(64) NOT NULL UNIQUE COMMENT '角色编码：admin / manager / user',
  role_name   VARCHAR(64) NOT NULL COMMENT '角色名称',
  data_scope  VARCHAR(20) NOT NULL DEFAULT 'SELF' COMMENT '数据范围：ALL/DEPT/DEPT_TREE/SELF/CUSTOM（P3 生效）',
  sort_no     INT NOT NULL DEFAULT 0 COMMENT '排序号',
  status      TINYINT(1) NOT NULL DEFAULT 1 COMMENT '状态：1 启用 / 0 停用',
  built_in    TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否内置角色：1 内置不可删除',
  remark      VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='平台角色表：RBAC 角色与数据范围定义';

CREATE TABLE IF NOT EXISTS sys_user_role (
  user_id   INT UNSIGNED NOT NULL COMMENT '用户 ID，指向 users.id',
  role_id   INT UNSIGNED NOT NULL COMMENT '角色 ID，指向 sys_role.id',
  PRIMARY KEY (user_id, role_id),
  KEY idx_role (role_id),
  CONSTRAINT fk_ur_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
  CONSTRAINT fk_ur_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='用户-角色关联：支持多角色分配';

CREATE TABLE IF NOT EXISTS sys_menu (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '菜单 ID',
  menu_code       VARCHAR(64) NOT NULL UNIQUE COMMENT '菜单编码：seed 与同步使用的稳定键',
  parent_id       INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '父菜单 ID，0 表示根节点',
  parent_code     VARCHAR(64) NOT NULL DEFAULT '' COMMENT '父菜单编码，用于幂等 seed 后回填 parent_id',
  menu_type       ENUM('DIR','MENU','BUTTON') NOT NULL DEFAULT 'MENU' COMMENT '类型：目录 / 菜单 / 按钮',
  title           VARCHAR(64) NOT NULL COMMENT '显示名称',
  route_path      VARCHAR(200) NOT NULL DEFAULT '' COMMENT '前端路由路径',
  component_key   VARCHAR(64) NOT NULL DEFAULT '' COMMENT '前端组件白名单 key，不存可执行路径',
  redirect_path   VARCHAR(200) NOT NULL DEFAULT '' COMMENT '目录默认跳转路径',
  icon_key        VARCHAR(64) NOT NULL DEFAULT '' COMMENT '图标标识',
  permission_code VARCHAR(100) NOT NULL DEFAULT '' COMMENT '权限标识，如 system:user:list',
  link_url        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '外链地址，非空时前端新窗口打开',
  visible_flag    TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否显示：1 显示 / 0 隐藏',
  cache_flag      TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否缓存组件：1 keep-alive',
  sort_no         INT NOT NULL DEFAULT 0 COMMENT '排序号',
  status          TINYINT(1) NOT NULL DEFAULT 1 COMMENT '状态：1 启用 / 0 停用',
  sub_code        VARCHAR(64) NOT NULL DEFAULT 'main' COMMENT '所属系统编码：main=主系统，其余为 sys_subsystem.sub_code',
  component_props VARCHAR(255) NOT NULL DEFAULT '' COMMENT '组件附加参数(JSON)，如通用 CRUD 页的 resource',
  route_hidden    TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1=仅生成路由，不显示侧栏',
  is_home         TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1=该系统主页，侧栏置顶',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_parent (parent_id),
  KEY idx_status (status),
  KEY idx_sub_code (sub_code)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='平台菜单表：动态路由 / 外链 / 缓存 / 权限标识 / 所属子系统';

-- 存量库升级：菜单关联所属系统（幂等）；main 表示主系统，不受子系统启停影响。
SET @menu_sub = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_menu' AND column_name = 'sub_code'
);
SET @menu_sub_ddl = IF(
  @menu_sub = 0,
  "ALTER TABLE sys_menu ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT 'main' COMMENT '所属系统编码：main=主系统，其余为 sys_subsystem.sub_code' AFTER status",
  'SELECT ''sys_menu.sub_code 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @menu_sub_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量库升级：组件附加参数与隐藏路由标记（幂等）。
SET @menu_props = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_menu' AND column_name = 'component_props'
);
SET @menu_props_ddl = IF(
  @menu_props = 0,
  'ALTER TABLE sys_menu ADD COLUMN component_props VARCHAR(255) NOT NULL DEFAULT '''' COMMENT ''组件附加参数(JSON),如 resource''',
  'SELECT ''sys_menu.component_props 已存在，跳过补列'' AS msg'
);
PREPARE stmt_props FROM @menu_props_ddl;
EXECUTE stmt_props;
DEALLOCATE PREPARE stmt_props;

SET @menu_hidden = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_menu' AND column_name = 'route_hidden'
);
SET @menu_hidden_ddl = IF(
  @menu_hidden = 0,
  'ALTER TABLE sys_menu ADD COLUMN route_hidden TINYINT(1) NOT NULL DEFAULT 0 COMMENT ''1=仅生成路由,不显示侧栏''',
  'SELECT ''sys_menu.route_hidden 已存在，跳过补列'' AS msg'
);
PREPARE stmt_hidden FROM @menu_hidden_ddl;
EXECUTE stmt_hidden;
DEALLOCATE PREPARE stmt_hidden;

-- 存量库升级：主页标记（幂等）。
SET @menu_home = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_menu' AND column_name = 'is_home'
);
SET @menu_home_ddl = IF(
  @menu_home = 0,
  'ALTER TABLE sys_menu ADD COLUMN is_home TINYINT(1) NOT NULL DEFAULT 0 COMMENT ''1=该系统主页,侧栏置顶''',
  'SELECT ''sys_menu.is_home 已存在，跳过补列'' AS msg'
);
PREPARE stmt_home FROM @menu_home_ddl;
EXECUTE stmt_home;
DEALLOCATE PREPARE stmt_home;

-- 多语言词条：中文源文案仍存业务表（sys_menu.title / 按钮 title），这里只存译文。
-- 按「语言 + 对象」分表，表名一眼可辨：
--   sys_i18n_<lang>_menu         菜单名称
--   sys_i18n_<lang>_menu_button  菜单按钮描述
--   sys_i18n_<lang>_other        其他动态内容（module 区分业务模块）
-- <lang> 由语言编码规范化而来：en-US → en_us、ja-JP → ja_jp。
-- 新增语言时后端自动建三张表，删除语言时整组删除；启动时自动迁移旧混合表。
CREATE TABLE IF NOT EXISTS sys_i18n_zh_cn_menu (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  ref_id  INT UNSIGNED NOT NULL COMMENT '菜单 ID（sys_menu.id）',
  field   VARCHAR(32) NOT NULL COMMENT '字段：title',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='简体中文菜单名称译文表（按语言独立）';

CREATE TABLE IF NOT EXISTS sys_i18n_zh_cn_menu_button (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  ref_id  INT UNSIGNED NOT NULL COMMENT '按钮 ID（sys_menu 中 BUTTON 行）',
  field   VARCHAR(32) NOT NULL COMMENT '字段：desc',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='简体中文按钮描述译文表（按语言独立）';

CREATE TABLE IF NOT EXISTS sys_i18n_zh_cn_other (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  module  VARCHAR(32) NOT NULL COMMENT '业务模块：dict / notice 等',
  ref_id  INT UNSIGNED NOT NULL COMMENT '业务记录 ID',
  field   VARCHAR(32) NOT NULL COMMENT '字段标识',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_module_ref_field (module, ref_id, field),
  KEY idx_i18n_module_ref (module, ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='简体中文其他动态内容译文表（按语言独立）';

CREATE TABLE IF NOT EXISTS sys_i18n_en_us_menu (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  ref_id  INT UNSIGNED NOT NULL COMMENT '菜单 ID（sys_menu.id）',
  field   VARCHAR(32) NOT NULL COMMENT '字段：title',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='英文菜单名称译文表（按语言独立）';

CREATE TABLE IF NOT EXISTS sys_i18n_en_us_menu_button (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  ref_id  INT UNSIGNED NOT NULL COMMENT '按钮 ID（sys_menu 中 BUTTON 行）',
  field   VARCHAR(32) NOT NULL COMMENT '字段：desc',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_ref_field (ref_id, field),
  KEY idx_i18n_ref (ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='英文按钮描述译文表（按语言独立）';

CREATE TABLE IF NOT EXISTS sys_i18n_en_us_other (
  id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '词条 ID',
  module  VARCHAR(32) NOT NULL COMMENT '业务模块：dict / notice 等',
  ref_id  INT UNSIGNED NOT NULL COMMENT '业务记录 ID',
  field   VARCHAR(32) NOT NULL COMMENT '字段标识',
  value   VARCHAR(255) NOT NULL DEFAULT '' COMMENT '译文',
  UNIQUE KEY uk_i18n_module_ref_field (module, ref_id, field),
  KEY idx_i18n_module_ref (module, ref_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='英文其他动态内容译文表（按语言独立）';

CREATE TABLE IF NOT EXISTS sys_role_menu (
  role_id  INT UNSIGNED NOT NULL COMMENT '角色 ID',
  customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '授权所属客户：0 平台方，>0 客户',
  menu_id  INT UNSIGNED NOT NULL COMMENT '菜单 ID（含按钮级权限）',
  PRIMARY KEY (customer_id, role_id, menu_id),
  KEY idx_menu (menu_id),
  CONSTRAINT fk_rm_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE,
  CONSTRAINT fk_rm_menu FOREIGN KEY (menu_id) REFERENCES sys_menu (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='角色-菜单授权：菜单与按钮共用';

CREATE TABLE IF NOT EXISTS sys_config (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '参数 ID',
  config_key   VARCHAR(100) NOT NULL UNIQUE COMMENT '参数键',
  config_value VARCHAR(1000) NOT NULL DEFAULT '' COMMENT '参数值',
  config_group VARCHAR(64) NOT NULL DEFAULT 'system' COMMENT '分组',
  value_type   VARCHAR(20) NOT NULL DEFAULT 'string' COMMENT '值类型：string/number/bool/json',
  cache_flag   TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否参与缓存',
  remark       VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='系统参数表：P0 仅用于权限缓存版本号，P2 开放完整配置管理';

-- 内置角色 seed：保留原有三个角色的编码（reviewer 审核员已并入 manager），视频子系统继续按 users.role 判断无需改动。
INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, built_in)
SELECT 'admin', '超级管理员', 'ALL', 10, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE role_code = 'admin');
INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, built_in)
SELECT 'manager', '管理员', 'DEPT_TREE', 20, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE role_code = 'manager');
INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, built_in)
SELECT 'user', '普通用户', 'SELF', 40, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE role_code = 'user');

-- 存量账号按 users.role 建立一条主角色关联，多角色写入由 P1 的用户管理接管。
INSERT IGNORE INTO sys_user_role (user_id, role_id)
SELECT u.id, r.id FROM users u JOIN sys_role r ON r.role_code = u.role;

-- 平台菜单 seed：P0 只交付骨架页面，业务页面在 P1-P4 替换为真实组件。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, cache_flag)
VALUES
  ('workbench', '', 'MENU', '工作台', '/main/workbench', 'WorkbenchPage', 'chart', '', 10, 0),
  ('system-root', '', 'DIR', '系统管理', '/main/system', '', 'gear', '', 100, 0),
  ('system-user', 'system-root', 'MENU', '用户管理', '/main/system/user', 'SystemPlaceholder', 'user', 'system:user:list', 110, 0),
  ('system-role', 'system-root', 'MENU', '角色管理', '/main/system/role', 'SystemPlaceholder', 'shield', 'system:role:list', 120, 0),
  ('system-menu', 'system-root', 'MENU', '菜单管理', '/main/system/menu', 'SystemPlaceholder', 'bars', 'system:menu:list', 130, 0),
  ('system-dept', 'system-root', 'MENU', '部门管理', '/main/system/dept', 'SystemPlaceholder', 'sitemap', 'system:dept:list', 140, 0),
  ('system-post', 'system-root', 'MENU', '岗位管理', '/main/system/post', 'SystemPlaceholder', 'id-card', 'system:post:list', 150, 0),
  ('system-dict', 'system-root', 'MENU', '字典管理', '/main/system/dict', 'SystemPlaceholder', 'book', 'system:dict:list', 160, 0),
  ('system-config', 'system-root', 'MENU', '参数配置', '/main/system/config', 'SystemPlaceholder', 'sliders', 'system:config:list', 170, 0),
  ('system-notice', 'system-root', 'MENU', '通知公告', '/main/system/notice', 'SystemPlaceholder', 'bell', 'system:notice:list', 180, 0),
  ('log-root', '', 'DIR', '日志审计', '/main/logs', '', 'file-lines', '', 200, 0),
  ('log-operation', 'log-root', 'MENU', '操作日志', '/main/logs/operation', 'SystemPlaceholder', 'list', 'log:operation:list', 210, 0),
  ('log-login', 'log-root', 'MENU', '登录日志', '/main/logs/login', 'SystemPlaceholder', 'right-to-bracket', 'log:login:list', 220, 0),
  ('log-exception', 'log-root', 'MENU', '异常日志', '/main/logs/exception', 'SystemPlaceholder', 'triangle-exclamation', 'log:exception:list', 230, 0),
  ('file-root', '', 'DIR', '文件管理', '/main/files', '', 'folder-open', '', 300, 0),
  ('file-manager', 'file-root', 'MENU', '文件库', '/main/files/manager', 'SystemPlaceholder', 'file', 'file:manager:list', 310, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '';

-- P0 阶段管理控制台仅对超管开放；P1 起按模块细化授权。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_type IN ('DIR','MENU')
WHERE r.role_code = 'admin';

-- 工作台对所有角色开放：不依赖角色授权，登录后即可落到首页
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.menu_code = 'workbench' AND m.status = 1;

INSERT IGNORE INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
VALUES ('permission_version', '1', 'system', 'string', 0, '权限缓存版本号：菜单/角色变更后递增');

-- ==================== P1：组织与权限（用户扩展 / 部门 / 岗位 / 密码策略） ====================
-- 说明：全部为新语义字段，不复用 users/videos 的旧业务字段；users 仅作为账号主表被引用。

CREATE TABLE IF NOT EXISTS sys_user_profile (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '扩展记录 ID',
  user_id         INT UNSIGNED NOT NULL UNIQUE COMMENT '账号 ID，指向 users.id（1:1）',
  display_name    VARCHAR(64) NOT NULL DEFAULT '' COMMENT '显示姓名',
  phone           VARCHAR(20) NOT NULL DEFAULT '' COMMENT '手机号',
  email           VARCHAR(100) NOT NULL DEFAULT '' COMMENT '邮箱',
  dept_id         INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '主部门 ID，0 表示未分配',
  enabled_flag    TINYINT(1) NOT NULL DEFAULT 1 COMMENT '启用标记：1 启用 / 0 停用',
  pwd_updated_at  DATETIME NULL DEFAULT NULL COMMENT '最近改密时间，NULL 表示从未改密',
  failed_attempts INT NOT NULL DEFAULT 0 COMMENT '连续登录失败次数',
  locked_until    DATETIME NULL DEFAULT NULL COMMENT '账号锁定截止时间',
  force_pwd_flag  TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否强制下次登录改密',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  CONSTRAINT fk_profile_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='用户扩展信息：与 users 1:1，承载组织与密码策略状态';

CREATE TABLE IF NOT EXISTS sys_dept (
  id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '部门 ID',
  dept_code      VARCHAR(64) NOT NULL UNIQUE COMMENT '部门编码：稳定键，导入/接口以此匹配',
  parent_id      INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '父部门 ID，0 表示根',
  ancestor_path  VARCHAR(500) NOT NULL DEFAULT '/' COMMENT '祖先路径 /1/3/，用于后代部门批量查询',
  dept_name      VARCHAR(64) NOT NULL COMMENT '部门名称',
  short_name     VARCHAR(64) NOT NULL DEFAULT '' COMMENT '部门简称',
  category       VARCHAR(32) NOT NULL DEFAULT '' COMMENT '部门分类',
  nature         VARCHAR(32) NOT NULL DEFAULT '' COMMENT '部门性质',
  dept_level     VARCHAR(32) NOT NULL DEFAULT '' COMMENT '部门层级（业务标签，非树层级）',
  region         VARCHAR(100) NOT NULL DEFAULT '' COMMENT '所属地区',
  contact        VARCHAR(50) NOT NULL DEFAULT '' COMMENT '联系人',
  phone          VARCHAR(30) NOT NULL DEFAULT '' COMMENT '联系电话',
  email          VARCHAR(100) NOT NULL DEFAULT '' COMMENT '部门邮箱',
  fax            VARCHAR(30) NOT NULL DEFAULT '' COMMENT '传真号码',
  zip_code       VARCHAR(20) NOT NULL DEFAULT '' COMMENT '邮政编码',
  icon           VARCHAR(255) NOT NULL DEFAULT '' COMMENT '部门图标标识',
  address        VARCHAR(255) NOT NULL DEFAULT '' COMMENT '详细地址',
  remark         VARCHAR(500) NOT NULL DEFAULT '' COMMENT '备注',
  leader_user_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '部门负责人账号 ID，0 表示未设置',
  sort_no        INT NOT NULL DEFAULT 0 COMMENT '排序号',
  enabled_flag   TINYINT(1) NOT NULL DEFAULT 1 COMMENT '启用标记：1 启用 / 0 停用',
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_dept_parent (parent_id),
  KEY idx_dept_path (ancestor_path)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='部门表：树形组织，ancestor_path 支持后代 IN 查询';

-- 存量库升级：补齐部门详情字段（幂等，可重复执行 schema.sql）
SET SESSION group_concat_max_len = 4096;
SET @dept_detail_ddl = (
  SELECT IFNULL(
    CONCAT('ALTER TABLE sys_dept ADD COLUMN ', GROUP_CONCAT(definition SEPARATOR ', ADD COLUMN ')),
    'SELECT ''sys_dept 详情字段已存在，跳过补列'' AS msg'
  )
  FROM (
    SELECT "short_name VARCHAR(64) NOT NULL DEFAULT '' COMMENT '部门简称'" AS definition
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'short_name')
    UNION ALL SELECT "category VARCHAR(32) NOT NULL DEFAULT '' COMMENT '部门分类'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'category')
    UNION ALL SELECT "nature VARCHAR(32) NOT NULL DEFAULT '' COMMENT '部门性质'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'nature')
    UNION ALL SELECT "dept_level VARCHAR(32) NOT NULL DEFAULT '' COMMENT '部门层级（业务标签，非树层级）'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'dept_level')
    UNION ALL SELECT "region VARCHAR(100) NOT NULL DEFAULT '' COMMENT '所属地区'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'region')
    UNION ALL SELECT "contact VARCHAR(50) NOT NULL DEFAULT '' COMMENT '联系人'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'contact')
    UNION ALL SELECT "phone VARCHAR(30) NOT NULL DEFAULT '' COMMENT '联系电话'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'phone')
    UNION ALL SELECT "email VARCHAR(100) NOT NULL DEFAULT '' COMMENT '部门邮箱'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'email')
    UNION ALL SELECT "fax VARCHAR(30) NOT NULL DEFAULT '' COMMENT '传真号码'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'fax')
    UNION ALL SELECT "zip_code VARCHAR(20) NOT NULL DEFAULT '' COMMENT '邮政编码'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'zip_code')
    UNION ALL SELECT "icon VARCHAR(255) NOT NULL DEFAULT '' COMMENT '部门图标标识'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'icon')
    UNION ALL SELECT "address VARCHAR(255) NOT NULL DEFAULT '' COMMENT '详细地址'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'address')
    UNION ALL SELECT "remark VARCHAR(500) NOT NULL DEFAULT '' COMMENT '备注'"
    WHERE NOT EXISTS (SELECT 1 FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'remark')
  ) AS missing
);
PREPARE stmt FROM @dept_detail_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS sys_post (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '岗位 ID',
  post_code   VARCHAR(64) NOT NULL UNIQUE COMMENT '岗位编码：稳定键',
  post_name   VARCHAR(64) NOT NULL COMMENT '岗位名称',
  sort_no     INT NOT NULL DEFAULT 0 COMMENT '排序号',
  enabled_flag TINYINT(1) NOT NULL DEFAULT 1 COMMENT '启用标记：1 启用 / 0 停用',
  remark      VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='岗位表：与用户多对多关联';

-- 子系统登记表：系统切换器（Launchpad）的唯一数据源，前端不再硬编码系统清单。
CREATE TABLE IF NOT EXISTS sys_subsystem (
  id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '子系统 ID',
  sub_code    VARCHAR(64) NOT NULL UNIQUE COMMENT '子系统编码：稳定键',
  sub_name    VARCHAR(64) NOT NULL COMMENT '系统名称',
  short_name  VARCHAR(16) NOT NULL DEFAULT '' COMMENT '简称',
  description VARCHAR(255) NOT NULL DEFAULT '' COMMENT '一句话描述',
  sub_path    VARCHAR(500) NOT NULL DEFAULT '' COMMENT '跳转地址（启用时必填）',
  icon_key    VARCHAR(64) NOT NULL DEFAULT 'settings' COMMENT 'VbenIcon 图标名',
  accent      VARCHAR(16) NOT NULL DEFAULT '#7c5cff' COMMENT '主题渐变主色',
  accent2     VARCHAR(16) NOT NULL DEFAULT '#38bdf8' COMMENT '主题渐变副色',
  group_name  VARCHAR(32) NOT NULL DEFAULT '接入系统' COMMENT '切换器分组',
  badge       VARCHAR(32) NOT NULL DEFAULT '' COMMENT '角标文案',
  sort_no     INT NOT NULL DEFAULT 0 COMMENT '排序号',
  enabled_flag TINYINT(1) NOT NULL DEFAULT 1 COMMENT '启用标记：仅启用的记录在切换器显示',
  captcha_type VARCHAR(20) NOT NULL DEFAULT 'clickWord' COMMENT '登录验证码题型：clickWord 文字点选 / blockPuzzle 滑块拼图（每个子系统独立配置）',
  created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='子系统登记：系统切换器卡片数据源';

-- 存量库升级：补齐子系统验证码题型列（幂等）
SET @sub_captcha = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_subsystem' AND column_name = 'captcha_type'
);
SET @ddl = IF(
  @sub_captcha = 0,
  'ALTER TABLE sys_subsystem ADD COLUMN captcha_type VARCHAR(20) NOT NULL DEFAULT ''clickWord'' COMMENT ''登录验证码题型：clickWord 文字点选 / blockPuzzle 滑块拼图（每个子系统独立配置）'' AFTER enabled_flag',
  'SELECT ''sys_subsystem.captcha_type 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS sys_user_post (
  user_id INT UNSIGNED NOT NULL COMMENT '账号 ID，指向 users.id',
  post_id INT UNSIGNED NOT NULL COMMENT '岗位 ID，指向 sys_post.id',
  PRIMARY KEY (user_id, post_id),
  KEY idx_up_post (post_id),
  CONSTRAINT fk_up_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
  CONSTRAINT fk_up_post FOREIGN KEY (post_id) REFERENCES sys_post (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='用户-岗位关联：多对多';

CREATE TABLE IF NOT EXISTS sys_role_dept (
  role_id INT UNSIGNED NOT NULL COMMENT '角色 ID，指向 sys_role.id',
  customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '授权所属客户：0 平台方，>0 客户',
  dept_id INT UNSIGNED NOT NULL COMMENT '部门 ID，指向 sys_dept.id',
  PRIMARY KEY (customer_id, role_id, dept_id),
  CONSTRAINT fk_rd_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE,
  CONSTRAINT fk_rd_dept FOREIGN KEY (dept_id) REFERENCES sys_dept (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='角色-部门授权：data_scope=CUSTOM 时限定部门集合（P3 消费，P1 先建表）';

CREATE TABLE IF NOT EXISTS sys_password_history (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '历史记录 ID',
  user_id       INT UNSIGNED NOT NULL COMMENT '账号 ID，指向 users.id',
  password_hash VARCHAR(255) NOT NULL COMMENT '历史密码哈希，仅用于不可复用比对',
  changed_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '改密时间',
  KEY idx_ph_user (user_id, changed_at),
  CONSTRAINT fk_ph_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='密码历史：P1 密码策略的历史不可复用校验';

-- 存量账号补齐扩展记录：显示名取用户名，部门暂不分配（后续由用户管理页面维护）。
INSERT IGNORE INTO sys_user_profile (user_id, display_name)
SELECT id, username FROM users;

-- 默认根部门：dept_code='default' 作为稳定键，幂等 seed。
INSERT INTO sys_dept (dept_code, parent_id, ancestor_path, dept_name, sort_no, enabled_flag)
SELECT 'default', 0, '/', '默认部门', 10, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_dept WHERE dept_code = 'default');

-- 存量账号挂到默认部门，使 DEPT/DEPT_TREE 数据范围在 P3 开启前有稳定初值。
UPDATE sys_user_profile SET dept_id = (SELECT id FROM sys_dept WHERE dept_code = 'default')
WHERE dept_id = 0;

-- 按钮级权限 seed：visible_flag=0 不下发到侧栏，但进入 permissions 权限码集合。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('system-user-create', 'system-user', 'BUTTON', '新增用户', '', '', '', 'system:user:create', 111, 0, 0),
  ('system-user-update', 'system-user', 'BUTTON', '编辑用户', '', '', '', 'system:user:update', 112, 0, 0),
  ('system-user-delete', 'system-user', 'BUTTON', '删除用户', '', '', '', 'system:user:delete', 113, 0, 0),
  ('system-user-import', 'system-user', 'BUTTON', '导入用户', '', '', '', 'system:user:import', 114, 0, 0),
  ('system-user-export', 'system-user', 'BUTTON', '导出用户', '', '', '', 'system:user:export', 115, 0, 0),
  ('system-user-reset-pwd', 'system-user', 'BUTTON', '重置密码', '', '', '', 'system:user:reset-pwd', 116, 0, 0),
  ('system-role-create', 'system-role', 'BUTTON', '新增角色', '', '', '', 'system:role:create', 121, 0, 0),
  ('system-role-update', 'system-role', 'BUTTON', '编辑角色', '', '', '', 'system:role:update', 122, 0, 0),
  ('system-role-delete', 'system-role', 'BUTTON', '删除角色', '', '', '', 'system:role:delete', 123, 0, 0),
  ('system-role-assign', 'system-role', 'BUTTON', '分配权限', '', '', '', 'system:role:assign', 124, 0, 0),
  ('system-menu-create', 'system-menu', 'BUTTON', '新增菜单', '', '', '', 'system:menu:create', 131, 0, 0),
  ('system-menu-update', 'system-menu', 'BUTTON', '编辑菜单', '', '', '', 'system:menu:update', 132, 0, 0),
  ('system-menu-delete', 'system-menu', 'BUTTON', '删除菜单', '', '', '', 'system:menu:delete', 133, 0, 0),
  ('system-dept-create', 'system-dept', 'BUTTON', '新增部门', '', '', '', 'system:dept:create', 141, 0, 0),
  ('system-dept-update', 'system-dept', 'BUTTON', '编辑部门', '', '', '', 'system:dept:update', 142, 0, 0),
  ('system-dept-delete', 'system-dept', 'BUTTON', '删除部门', '', '', '', 'system:dept:delete', 143, 0, 0),
  ('system-post-create', 'system-post', 'BUTTON', '新增岗位', '', '', '', 'system:post:create', 151, 0, 0),
  ('system-post-update', 'system-post', 'BUTTON', '编辑岗位', '', '', '', 'system:post:update', 152, 0, 0),
  ('system-post-delete', 'system-post', 'BUTTON', '删除岗位', '', '', '', 'system:post:delete', 153, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '';

-- P1 页面组件绑定：component_key 必须是 apps/platform/src/router/dynamic.ts 白名单内的 key。
UPDATE sys_menu SET component_key = 'UserManagePage' WHERE menu_code = 'system-user';
UPDATE sys_menu SET component_key = 'RoleManagePage' WHERE menu_code = 'system-role';
UPDATE sys_menu SET component_key = 'MenuManagePage' WHERE menu_code = 'system-menu';
UPDATE sys_menu SET component_key = 'DeptManagePage' WHERE menu_code = 'system-dept';
UPDATE sys_menu SET component_key = 'PostManagePage' WHERE menu_code = 'system-post';

-- 按钮权限授予超管；manager 仅授予五个模块的查看与编辑类按钮，不含删除/导入/角色分配。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_type = 'BUTTON'
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_type = 'BUTTON'
  AND m.permission_code IN (
    'system:user:create','system:user:update','system:user:export',
    'system:role:create','system:role:update',
    'system:menu:create','system:menu:update',
    'system:dept:create','system:dept:update',
    'system:post:create','system:post:update'
  )
WHERE r.role_code = 'manager';

-- 密码策略参数：改 sys_config 即生效，不需要改代码。
INSERT IGNORE INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
VALUES
  ('pwd_min_length', '8', 'security', 'number', 1, '密码最小长度'),
  ('pwd_require_complex', '1', 'security', 'bool', 1, '是否要求字母+数字混合'),
  ('pwd_history_limit', '3', 'security', 'number', 1, '不可复用的历史密码条数'),
  ('pwd_lock_threshold', '5', 'security', 'number', 1, '连续登录失败锁定阈值'),
  ('pwd_lock_minutes', '15', 'security', 'number', 1, '锁定时长（分钟）'),
  ('pwd_expire_days', '90', 'security', 'number', 1, '密码过期提醒天数');

-- ==================== P2：基础设施（字典 / 参数 / 通知公告） ====================
-- 说明：新增独立语义表，不改动 users / videos / P1 表结构；全部语句可重复执行。

CREATE TABLE IF NOT EXISTS sys_dict_type (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '字典类型 ID',
  dict_code    VARCHAR(64) NOT NULL UNIQUE COMMENT '字典编码：翻译缓存的稳定 key',
  dict_name    VARCHAR(64) NOT NULL COMMENT '字典名称',
  enabled_flag TINYINT(1) NOT NULL DEFAULT 1 COMMENT '启用标记：1 启用 / 0 停用',
  remark       VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='字典类型：业务下拉与翻译的唯一入口';

CREATE TABLE IF NOT EXISTS sys_dict_item (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '字典项 ID',
  dict_type_id INT UNSIGNED NOT NULL COMMENT '字典类型 ID，指向 sys_dict_type.id',
  item_value   VARCHAR(100) NOT NULL COMMENT '字典值：与 dict_code 组合为翻译 key',
  item_label   VARCHAR(100) NOT NULL COMMENT '显示文案',
  sort_no      INT NOT NULL DEFAULT 0 COMMENT '排序号',
  enabled_flag TINYINT(1) NOT NULL DEFAULT 1 COMMENT '启用标记：1 启用 / 0 停用',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  UNIQUE KEY uk_dict_item (dict_type_id, item_value),
  KEY idx_dict_item_type (dict_type_id),
  CONSTRAINT fk_dict_item_type FOREIGN KEY (dict_type_id) REFERENCES sys_dict_type (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='字典项：同一类型内 item_value 唯一';

CREATE TABLE IF NOT EXISTS sys_notice (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '公告 ID',
  title        VARCHAR(150) NOT NULL COMMENT '标题',
  content_md   TEXT NOT NULL COMMENT '正文（Markdown 纯文本存储，前端按纯文本/Markdown 渲染）',
  notice_type  VARCHAR(20) NOT NULL DEFAULT 'NOTICE' COMMENT '类型：NOTICE 通知 / ANNOUNCEMENT 公告',
  publish_at   DATETIME NULL DEFAULT NULL COMMENT '发布时间；NULL 表示立即发布',
  withdraw_at  DATETIME NULL DEFAULT NULL COMMENT '撤回时间',
  publisher_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '发布人 users.id，0 表示系统',
  customer_id  INT UNSIGNED NOT NULL DEFAULT 1 COMMENT '归属客户：sys_customer.id，1=平台运营方',
  sub_code     VARCHAR(64) NOT NULL DEFAULT 'main' COMMENT '归属子系统：main/video/property/school',
  status       VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT '状态：DRAFT/SCHEDULED/PUBLISHED/WITHDRAWN',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  KEY idx_notice_status (status, publish_at),
  KEY idx_notice_scope (customer_id, sub_code, status, publish_at)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='通知公告：按客户/子系统隔离，撤回不物理删除';

CREATE TABLE IF NOT EXISTS sys_notice_receipt (
  notice_id INT UNSIGNED NOT NULL COMMENT '公告 ID，指向 sys_notice.id',
  user_id   INT UNSIGNED NOT NULL COMMENT '接收人 users.id',
  read_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '首次已读时间，重复已读不覆盖',
  PRIMARY KEY (notice_id, user_id),
  KEY idx_receipt_user (user_id, read_at),
  CONSTRAINT fk_receipt_notice FOREIGN KEY (notice_id) REFERENCES sys_notice (id) ON DELETE CASCADE,
  CONSTRAINT fk_receipt_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='公告已回执：以是否存在回执判定已读，撤回不清空';

INSERT IGNORE INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
VALUES
  ('dict_version', '1', 'system', 'number', 0, '字典缓存版本号：字典变更后递增'),
  ('config_version', '1', 'system', 'number', 0, '参数缓存版本号：参数变更后递增');

-- 示例字典：仅作为可编辑的初始数据，业务侧按 dict_code 读取。
INSERT IGNORE INTO sys_dict_type (dict_code, dict_name, enabled_flag, remark)
VALUES ('notice_type', '通知类型', 1, '通知公告的展示类型');
INSERT IGNORE INTO sys_dict_item (dict_type_id, item_value, item_label, sort_no, enabled_flag)
SELECT t.id, 'NOTICE', '通知', 10, 1 FROM sys_dict_type t WHERE t.dict_code = 'notice_type';
INSERT IGNORE INTO sys_dict_item (dict_type_id, item_value, item_label, sort_no, enabled_flag)
SELECT t.id, 'ANNOUNCEMENT', '公告', 20, 1 FROM sys_dict_type t WHERE t.dict_code = 'notice_type';

-- 部门详情字典：分类 / 性质 / 层级，前端 DeptManagePage 按 dict_code 读取下拉选项
INSERT IGNORE INTO sys_dict_type (dict_code, dict_name, enabled_flag, remark)
VALUES
  ('dept_category', '部门分类', 1, '部门管理-部门分类下拉'),
  ('dept_nature', '部门性质', 1, '部门管理-部门性质下拉'),
  ('dept_level', '部门层级', 1, '部门管理-部门层级下拉');
INSERT IGNORE INTO sys_dict_item (dict_type_id, item_value, item_label, sort_no, enabled_flag)
SELECT t.id, v.item_value, v.item_label, v.sort_no, 1
FROM sys_dict_type t
JOIN (
  SELECT 'dept_category' AS dict_code, '职能部门' AS item_value, '职能部门' AS item_label, 10 AS sort_no
  UNION ALL SELECT 'dept_category', '业务部门', '业务部门', 20
  UNION ALL SELECT 'dept_category', '技术部门', '技术部门', 30
  UNION ALL SELECT 'dept_category', '行政部门', '行政部门', 40
  UNION ALL SELECT 'dept_category', '其他', '其他', 50
  UNION ALL SELECT 'dept_nature', '总部', '总部', 10
  UNION ALL SELECT 'dept_nature', '分公司', '分公司', 20
  UNION ALL SELECT 'dept_nature', '分支机构', '分支机构', 30
  UNION ALL SELECT 'dept_nature', '项目组', '项目组', 40
  UNION ALL SELECT 'dept_nature', '其他', '其他', 50
  UNION ALL SELECT 'dept_level', '一级', '一级', 10
  UNION ALL SELECT 'dept_level', '二级', '二级', 20
  UNION ALL SELECT 'dept_level', '三级', '三级', 30
  UNION ALL SELECT 'dept_level', '四级', '四级', 40
) v ON v.dict_code = t.dict_code
WHERE t.dict_code IN ('dept_category', 'dept_nature', 'dept_level');

-- P2 页面组件绑定：component_key 必须在 apps/platform/src/router/dynamic.ts 白名单内。
UPDATE sys_menu SET component_key = 'DictManagePage' WHERE menu_code = 'system-dict';
UPDATE sys_menu SET component_key = 'ConfigManagePage' WHERE menu_code = 'system-config';
UPDATE sys_menu SET component_key = 'NoticeManagePage' WHERE menu_code = 'system-notice';

-- 通知中心：面向所有登录角色，与「系统管理 / 通知公告」管理页分离。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('notice-center', '', 'MENU', '通知中心', '/main/notices', 'NoticeCenterPage', 'bell', 'system:notice:read', 400, 1, 0);

-- P2 按钮权限码：字典、参数、公告管理；notice:read 是通知中心的读取权限。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('system-dict-create', 'system-dict', 'BUTTON', '新增字典类型', '', '', '', 'system:dict:create', 161, 0, 0),
  ('system-dict-update', 'system-dict', 'BUTTON', '编辑字典类型', '', '', '', 'system:dict:update', 162, 0, 0),
  ('system-dict-delete', 'system-dict', 'BUTTON', '删除字典类型', '', '', '', 'system:dict:delete', 163, 0, 0),
  ('system-dict-item', 'system-dict', 'BUTTON', '维护字典项', '', '', '', 'system:dict:item', 164, 0, 0),
  ('system-config-create', 'system-config', 'BUTTON', '新增参数', '', '', '', 'system:config:create', 171, 0, 0),
  ('system-config-update', 'system-config', 'BUTTON', '编辑参数', '', '', '', 'system:config:update', 172, 0, 0),
  ('system-config-delete', 'system-config', 'BUTTON', '删除参数', '', '', '', 'system:config:delete', 173, 0, 0),
  ('system-config-refresh', 'system-config', 'BUTTON', '刷新参数缓存', '', '', '', 'system:config:refresh', 174, 0, 0),
  ('system-notice-create', 'system-notice', 'BUTTON', '新增公告', '', '', '', 'system:notice:create', 181, 0, 0),
  ('system-notice-update', 'system-notice', 'BUTTON', '编辑公告', '', '', '', 'system:notice:update', 182, 0, 0),
  ('system-notice-delete', 'system-notice', 'BUTTON', '删除公告', '', '', '', 'system:notice:delete', 183, 0, 0),
  ('system-notice-publish', 'system-notice', 'BUTTON', '发布公告', '', '', '', 'system:notice:publish', 184, 0, 0),
  ('system-notice-withdraw', 'system-notice', 'BUTTON', '撤回公告', '', '', '', 'system:notice:withdraw', 185, 0, 0),
  ('system-notice-read', 'notice-center', 'BUTTON', '查看通知', '', '', '', 'system:notice:read', 401, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '';

-- 超管获得全部菜单/按钮；其他角色默认可读通知中心，manager 额外获得 P2 的新增/编辑类权限。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_type IN ('DIR','MENU','BUTTON')
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_code IN ('notice-center', 'system-notice-read')
WHERE r.role_code IN ('manager', 'user');

-- manager 是系统管理员角色：可查看 P2 三类管理页并管理公告（含删除与撤回，与存量库一致）。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_code IN ('system-dict', 'system-config', 'system-notice')
WHERE r.role_code = 'manager';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.permission_code IN (
  'system:dict:create','system:dict:update','system:dict:item',
  'system:config:update','system:config:refresh',
  'system:notice:create','system:notice:update','system:notice:publish',
  'system:notice:delete','system:notice:withdraw'
)
WHERE r.role_code = 'manager';

-- 菜单/按钮授权发生变化，递增权限版本让已有登录会话立即拿到新菜单。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== P3：审计与数据范围 ====================
-- 三张日志表均为新语义表，不改动存量表；写入侧统一脱敏（见 core/audit.py），
-- 异常日志只存摘要，不在响应里回传完整堆栈。

CREATE TABLE IF NOT EXISTS sys_operate_log (
  id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '日志 ID',
  operator_id       INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '操作人账号 ID，未登录为 0',
  operator_snapshot VARCHAR(255) NOT NULL DEFAULT '' COMMENT '操作人快照 JSON（已脱敏）',
  module_code       VARCHAR(64) NOT NULL DEFAULT '' COMMENT '模块编码，如 system:user',
  action_code       VARCHAR(64) NOT NULL DEFAULT '' COMMENT '动作编码，如 create/update',
  target_snapshot   TEXT COMMENT '请求参数快照 JSON（敏感字段已脱敏）',
  request_path      VARCHAR(300) NOT NULL DEFAULT '' COMMENT '请求方法与路径',
  success_flag      TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否成功：1 成功 / 0 失败',
  cost_ms           INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '耗时毫秒',
  created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
  KEY idx_operator (operator_id, created_at),
  KEY idx_module (module_code),
  KEY idx_created (created_at)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='操作审计日志：敏感字段脱敏后落库';

CREATE TABLE IF NOT EXISTS sys_login_log (
  id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '日志 ID',
  user_id           INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '登录账号 ID，失败且账号不存在时为 0',
  account_snapshot  VARCHAR(128) NOT NULL DEFAULT '' COMMENT '登录账号快照',
  login_ip          VARCHAR(64) NOT NULL DEFAULT '' COMMENT '来源 IP',
  result_flag       TINYINT(1) NOT NULL DEFAULT 1 COMMENT '结果：1 成功 / 0 失败',
  fail_reason       VARCHAR(128) NOT NULL DEFAULT '' COMMENT '失败原因（成功为空）',
  created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '登录时间',
  KEY idx_user (user_id, created_at),
  KEY idx_created (created_at)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='登录审计日志：成功与失败均记录';

CREATE TABLE IF NOT EXISTS sys_exception_log (
  id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '日志 ID',
  user_id           INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '触发异常的账号 ID，未登录为 0',
  request_path      VARCHAR(300) NOT NULL DEFAULT '' COMMENT '请求方法与路径',
  exception_type    VARCHAR(128) NOT NULL DEFAULT '' COMMENT '异常类名',
  message_digest    VARCHAR(500) NOT NULL DEFAULT '' COMMENT '异常摘要（截断，不含完整堆栈）',
  created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '异常时间',
  KEY idx_user (user_id, created_at),
  KEY idx_created (created_at)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='异常审计日志：只存类型与摘要';

-- 日志页面组件绑定：component_key 必须在 backend/core/modules/system/menus.py 白名单内。
UPDATE sys_menu SET component_key = 'OperationLogPage' WHERE menu_code = 'log-operation';
UPDATE sys_menu SET component_key = 'LoginLogPage' WHERE menu_code = 'log-login';
UPDATE sys_menu SET component_key = 'ExceptionLogPage' WHERE menu_code = 'log-exception';

-- 日志审计授权：超管/管理员/审核员可查看；普通用户不进入日志审计（仍保留通知中心）。
-- 菜单带出的 log:*:list 权限码即查询接口鉴权依据，无需额外按钮权限码。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND m.menu_code IN ('log-root', 'log-operation', 'log-login', 'log-exception')
WHERE r.role_code IN ('admin', 'manager');

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== 视频运营管理（管理功能从子系统搬移到主系统） ====================
-- 三个管理页面挂到统一目录；component_key 须在前端动态路由白名单内。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('video-mgmt-root', '', 'DIR', '视频管理', '/main/video-mgmt', '', 'video', '', 500, 1, 0),
  ('video-audit', 'video-mgmt-root', 'MENU', '视频审核', '/main/video-mgmt/audit', 'VideoAuditPage', 'clipboard-check', 'video:audit:list', 510, 1, 0),
  ('video-taxonomy', 'video-mgmt-root', 'MENU', '分类管理', '/main/video-mgmt/taxonomy', 'TaxonomyManagePage', 'tags', 'video:taxonomy:list', 520, 1, 0),
  ('video-site', 'video-mgmt-root', 'MENU', '站点管理', '/main/video-mgmt/site', 'VideoSiteManagePage', 'gauge', 'video:admin:view', 530, 1, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- 按钮级权限码：审核 / 分类管理 / 站点管理。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('video-audit-review', 'video-audit', 'BUTTON', '审核视频', '', '', '', 'video:audit:review', 511, 0, 0),
  ('video-taxonomy-manage', 'video-taxonomy', 'BUTTON', '维护分类', '', '', '', 'video:taxonomy:manage', 521, 0, 0),
  ('video-taxonomy-review', 'video-taxonomy', 'BUTTON', '审核分类', '', '', '', 'video:taxonomy:review', 522, 0, 0),
  ('video-admin-manage', 'video-site', 'BUTTON', '维护存储路径', '', '', '', 'video:admin:manage', 531, 0, 0),
  ('video-admin-log', 'video-site', 'BUTTON', '查看操作审计', '', '', '', 'video:admin:log', 532, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- 视频管理目录、菜单与按钮归属 video 子系统：该子系统停用时由 rbac.load_menus 隐藏，
-- 但权限码与角色授权本身不变，避免误伤仍在进行中的业务（新增菜单需在管理页指定所属子系统）。
UPDATE sys_menu SET sub_code = 'video'
WHERE menu_code IN (
  'video-mgmt-root', 'video-audit', 'video-taxonomy', 'video-site',
  'video-audit-review', 'video-taxonomy-manage', 'video-taxonomy-review',
  'video-admin-manage', 'video-admin-log'
);

-- 存量库：账号管理已统一到平台用户管理，按钮只保留存储路径职责（幂等）
UPDATE sys_menu SET title = '维护存储路径' WHERE menu_code = 'video-admin-manage' AND title <> '维护存储路径';

-- 授权：超管全部；管理员可审核视频与分类（reviewer 已并入 manager），站点看板仅管理员及以上。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_type IN ('DIR','MENU','BUTTON')
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_code IN (
  'video-mgmt-root', 'video-audit', 'video-taxonomy',
  'video-audit-review', 'video-taxonomy-manage', 'video-taxonomy-review'
)
WHERE r.role_code = 'manager';

-- 平台运营方分片（customer_id=1）同步复制：seed 默认落在 0 分片（模板），
-- 而平台方用户的权限读取按其 customer_id=1 过滤，缺失会导致 manager 审核接口 403。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.menu_code IN (
  'video-mgmt-root', 'video-audit', 'video-taxonomy',
  'video-audit-review', 'video-taxonomy-manage', 'video-taxonomy-review'
)
WHERE r.role_code = 'manager';

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== 国际化管理：语言注册表 + 管理入口 ====================
-- 中文/英文为内置语言（built_in=1），管理页只可编辑展示信息；其他语言可增删改。
CREATE TABLE IF NOT EXISTS sys_language (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '语言 ID',
  lang_code     VARCHAR(16) NOT NULL UNIQUE COMMENT '语言编码：zh-CN / en-US / ja-JP',
  lang_name     VARCHAR(64) NOT NULL COMMENT '语言名称（该语言下的原生名称）',
  short_label   VARCHAR(8) NOT NULL DEFAULT '' COMMENT '下拉短标识',
  sort_no       INT NOT NULL DEFAULT 0 COMMENT '排序号',
  built_in      TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否内置：1 中英文，不可删除/停用',
  enabled_flag  TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用：0 不在切换列表中展示',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='语言注册表：驱动前端语言切换与后台词条录入列';

INSERT INTO sys_language (lang_code, lang_name, short_label, sort_no, built_in, enabled_flag)
SELECT 'zh-CN', '简体中文', '中', 10, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_language WHERE lang_code = 'zh-CN');
INSERT INTO sys_language (lang_code, lang_name, short_label, sort_no, built_in, enabled_flag)
SELECT 'en-US', 'English', 'EN', 20, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_language WHERE lang_code = 'en-US');

-- 管理页挂在「系统管理」目录下；component_key 必须在后端白名单与前端动态路由中同时存在。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('system-i18n', 'system-root', 'MENU', '国际化管理', '/main/system/i18n', 'I18nManagePage', 'language', 'system:i18n:list', 185, 1, 0);

INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('system-i18n-create', 'system-i18n', 'BUTTON', '新增语言', '', '', '', 'system:i18n:create', 186, 0, 0),
  ('system-i18n-update', 'system-i18n', 'BUTTON', '编辑语言', '', '', '', 'system:i18n:update', 187, 0, 0),
  ('system-i18n-delete', 'system-i18n', 'BUTTON', '删除语言', '', '', '', 'system:i18n:delete', 188, 0, 0),
  ('system-i18n-import', 'system-i18n', 'BUTTON', '导入词条', '', '', '', 'system:i18n:import', 189, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- ==================== 子系统管理（切换器数据源） ====================
-- 菜单与按钮权限 seed：INSERT IGNORE 保证重复执行不覆盖管理员后续调整。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sort_no, visible_flag, cache_flag)
VALUES
  ('system-subsystem', 'system-root', 'MENU', '子系统管理', '/main/system/subsystem', 'SubsystemManagePage', 'gauge', 'system:subsystem:list', 155, 1, 0),
  ('system-subsystem-create', 'system-subsystem', 'BUTTON', '新增子系统', '', '', '', 'system:subsystem:create', 156, 0, 0),
  ('system-subsystem-update', 'system-subsystem', 'BUTTON', '编辑子系统', '', '', '', 'system:subsystem:update', 157, 0, 0),
  ('system-subsystem-delete', 'system-subsystem', 'BUTTON', '删除子系统', '', '', '', 'system:subsystem:delete', 158, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- 初始登记：仅真实接入的子系统进入切换器。主系统（管理控制台）是平台底座，
-- 不在此表登记；其验证码题型存 sys_config.captcha_type，切换器入口由前端内置。
INSERT INTO sys_subsystem
  (sub_code, sub_name, short_name, description, sub_path, icon_key, accent, accent2, group_name, badge, sort_no, enabled_flag, captcha_type)
SELECT 'video', '视频子系统', '影', '影片浏览、上传播放与个人中心', '/video/',
       'video', '#7c5cff', '#38bdf8', '接入系统', '', 20, 1, 'clickWord'
WHERE NOT EXISTS (SELECT 1 FROM sys_subsystem WHERE sub_code = 'video');

-- 超管获得全部子系统权限；管理员可查看/新增/编辑，不可删除。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'system-subsystem' OR m.permission_code LIKE 'system:subsystem:%')
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'system-subsystem' OR m.permission_code IN (
    'system:subsystem:list', 'system:subsystem:create', 'system:subsystem:update'
  ))
WHERE r.role_code = 'manager';

-- ==================== 物业管理子系统 ====================
-- 子系统入口登记；菜单与按钮仅作为权限源，不在控制台动态路由中展示。
INSERT INTO sys_subsystem
  (sub_code, sub_name, short_name, description, sub_path, icon_key, accent, accent2, group_name, badge, sort_no, enabled_flag, captcha_type)
SELECT 'property', '物业子系统', '物', '小区档案、收费、报修与设备巡检', '/property/',
       'house', '#16a34a', '#5dcaa5', '接入系统', '', 30, 1, 'clickWord'
WHERE NOT EXISTS (SELECT 1 FROM sys_subsystem WHERE sub_code = 'property');

INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag, component_props, route_hidden)
VALUES
  ('property-root', '', 'DIR', '物业管理', '/property/', '', 'house', '', 'property', 600, 0, 0, '', 0),
  ('property-dashboard', 'property-root', 'MENU', '经营看板', '/property/dashboard', 'DashboardPage', 'data-analysis', 'property:dashboard:view', 'property', 610, 0, 0, '{}', 0),
  ('property-asset', 'property-root', 'DIR', '空间档案', '/property/assets/communities', 'CrudPage', 'office-building', 'property:asset:list', 'property', 611, 0, 0, '{"resource":"communities"}', 0),
  ('property-customer', 'property-root', 'MENU', '客户档案', '/property/customers/owners', 'CrudPage', 'user', 'property:customer:list', 'property', 612, 0, 0, '{"resource":"owners"}', 0),
  ('property-billing', 'property-root', 'DIR', '收费管理', '/property/billing/items', 'BillingCrudPage', 'money', 'property:billing:list', 'property', 613, 0, 0, '{"resource":"feeItems"}', 0),
  ('property-repair', 'property-root', 'MENU', '报修服务', '/property/repairs', 'ModulePlaceholderPage', 'tools', 'property:repair:list', 'property', 614, 0, 0, '{}', 0),
  ('property-equipment', 'property-root', 'MENU', '设备巡检', '/property/equipment', 'ModulePlaceholderPage', 'monitor', 'property:equipment:list', 'property', 615, 0, 0, '{}', 0),
  ('property-pass', 'property-root', 'MENU', '通行管理', '/property/passes', 'ModulePlaceholderPage', 'ticket', 'property:pass:list', 'property', 616, 0, 0, '{}', 0),
  ('property-notice', 'property-root', 'MENU', '通知与投诉', '/property/notices', 'ModulePlaceholderPage', 'bell', 'property:notice:list', 'property', 617, 0, 0, '{}', 0),
  -- 细粒度资源页：父节点是目录，子页在侧栏可见（route_hidden=0）。
  ('property-asset-buildings', 'property-asset', 'MENU', '楼栋管理', '/property/assets/buildings', 'CrudPage', '', 'property:asset:list', 'property', 624, 0, 0, '{"resource":"buildings"}', 0),
  ('property-asset-units', 'property-asset', 'MENU', '单元管理', '/property/assets/units', 'CrudPage', '', 'property:asset:list', 'property', 625, 0, 0, '{"resource":"units"}', 0),
  ('property-asset-rooms', 'property-asset', 'MENU', '房屋管理', '/property/assets/rooms', 'CrudPage', '', 'property:asset:list', 'property', 626, 0, 0, '{"resource":"rooms"}', 0),
  ('property-billing-bills', 'property-billing', 'MENU', '账单管理', '/property/billing/bills', 'BillingCrudPage', '', 'property:billing:list', 'property', 627, 0, 0, '{"resource":"bills"}', 0),
  ('property-billing-payments', 'property-billing', 'MENU', '收费记录', '/property/billing/payments', 'BillingCrudPage', '', 'property:billing:list', 'property', 628, 0, 0, '{"resource":"payments"}', 0),
  ('property-billing-overdue', 'property-billing', 'MENU', '欠费统计', '/property/billing/overdue', 'OverduePage', '', 'property:billing:list', 'property', 629, 0, 0, '{}', 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- 超管获得物业全部权限；管理员获得看板与各模块只读入口。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'property-root' OR m.permission_code LIKE 'property:%')
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code IN ('property-root', 'property-dashboard') OR m.permission_code IN (
    'property:asset:list', 'property:customer:list', 'property:billing:list',
    'property:repair:list', 'property:equipment:list', 'property:pass:list',
    'property:notice:list'
  ))
WHERE r.role_code = 'manager';

-- 内置英文菜单/按钮译文：此前由前端词典兜底，现统一落到后端词条表。
-- 按 menu_code 匹配，重复执行只更新译文，不改动中文源文案。
INSERT INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', seed.trans
FROM sys_menu m
JOIN (
  SELECT 'system-root' AS code, 'System Management' AS trans
  UNION ALL SELECT 'log-root', 'Audit Logs'
  UNION ALL SELECT 'file-root', 'File Management'
  UNION ALL SELECT 'video-mgmt-root', 'Video Management'
  UNION ALL SELECT 'workbench', 'Workbench'
  UNION ALL SELECT 'system-user', 'User Management'
  UNION ALL SELECT 'system-role', 'Role Management'
  UNION ALL SELECT 'system-menu', 'Menu Management'
  UNION ALL SELECT 'system-dept', 'Department Management'
  UNION ALL SELECT 'system-post', 'Position Management'
  UNION ALL SELECT 'system-subsystem', 'Subsystem Management'
  UNION ALL SELECT 'system-dict', 'Dictionary Management'
  UNION ALL SELECT 'system-config', 'Config Settings'
  UNION ALL SELECT 'system-notice', 'Notices'
  UNION ALL SELECT 'system-i18n', 'Internationalization Management'
  UNION ALL SELECT 'log-operation', 'Operation Logs'
  UNION ALL SELECT 'log-login', 'Login Logs'
  UNION ALL SELECT 'log-exception', 'Exception Logs'
  UNION ALL SELECT 'file-manager', 'File Library'
  UNION ALL SELECT 'video-audit', 'Video Review'
  UNION ALL SELECT 'video-taxonomy', 'Category Management'
  UNION ALL SELECT 'video-site', 'Site Management'
  UNION ALL SELECT 'property-root', 'Property Management'
  UNION ALL SELECT 'property-dashboard', 'Dashboard'
  UNION ALL SELECT 'property-asset', 'Space Archives'
  UNION ALL SELECT 'property-customer', 'Owners & Residents'
  UNION ALL SELECT 'property-billing', 'Billing'
  UNION ALL SELECT 'property-repair', 'Repairs'
  UNION ALL SELECT 'property-equipment', 'Equipment Inspection'
  UNION ALL SELECT 'property-pass', 'Access Control'
  UNION ALL SELECT 'property-notice', 'Notices & Complaints'
) seed ON seed.code = m.menu_code
WHERE m.menu_type <> 'BUTTON'
ON DUPLICATE KEY UPDATE value = VALUES(value);

INSERT INTO sys_i18n_en_us_menu_button (ref_id, field, value)
SELECT m.id, 'desc', seed.trans
FROM sys_menu m
JOIN (
  SELECT 'system-user-create' AS code, 'Add User' AS trans
  UNION ALL SELECT 'system-i18n-create', 'Add Language'
  UNION ALL SELECT 'system-user-update', 'Edit User'
  UNION ALL SELECT 'system-i18n-update', 'Edit Language'
  UNION ALL SELECT 'system-user-delete', 'Delete User'
  UNION ALL SELECT 'system-i18n-delete', 'Delete Language'
  UNION ALL SELECT 'system-user-import', 'Import Users'
  UNION ALL SELECT 'system-i18n-import', 'Import Entries'
  UNION ALL SELECT 'system-user-export', 'Export Users'
  UNION ALL SELECT 'system-user-reset-pwd', 'Reset Password'
  UNION ALL SELECT 'system-role-create', 'Add Role'
  UNION ALL SELECT 'system-role-update', 'Edit Role'
  UNION ALL SELECT 'system-role-delete', 'Delete Role'
  UNION ALL SELECT 'system-role-assign', 'Assign Permissions'
  UNION ALL SELECT 'system-menu-create', 'Add Menu'
  UNION ALL SELECT 'system-menu-update', 'Edit Menu'
  UNION ALL SELECT 'system-menu-delete', 'Delete Menu'
  UNION ALL SELECT 'system-dept-create', 'Add Department'
  UNION ALL SELECT 'system-dept-update', 'Edit Department'
  UNION ALL SELECT 'system-dept-delete', 'Delete Department'
  UNION ALL SELECT 'system-post-create', 'Add Position'
  UNION ALL SELECT 'system-post-update', 'Edit Position'
  UNION ALL SELECT 'system-post-delete', 'Delete Position'
  UNION ALL SELECT 'system-subsystem-create', 'Add Subsystem'
  UNION ALL SELECT 'system-subsystem-update', 'Edit Subsystem'
  UNION ALL SELECT 'system-subsystem-delete', 'Delete Subsystem'
  UNION ALL SELECT 'system-dict-create', 'Add Dictionary Type'
  UNION ALL SELECT 'system-dict-update', 'Edit Dictionary Type'
  UNION ALL SELECT 'system-dict-delete', 'Delete Dictionary Type'
  UNION ALL SELECT 'system-dict-item', 'Manage Dictionary Items'
  UNION ALL SELECT 'system-config-create', 'Add Config'
  UNION ALL SELECT 'system-config-update', 'Edit Config'
  UNION ALL SELECT 'system-config-delete', 'Delete Config'
  UNION ALL SELECT 'system-config-refresh', 'Refresh Config Cache'
  UNION ALL SELECT 'system-notice-create', 'Add Notice'
  UNION ALL SELECT 'system-notice-update', 'Edit Notice'
  UNION ALL SELECT 'system-notice-delete', 'Delete Notice'
  UNION ALL SELECT 'system-notice-publish', 'Publish Notice'
  UNION ALL SELECT 'system-notice-withdraw', 'Withdraw Notice'
  UNION ALL SELECT 'system-notice-read', 'View Notices'
  UNION ALL SELECT 'video-audit-review', 'Review Video'
  UNION ALL SELECT 'video-taxonomy-manage', 'Manage Categories'
  UNION ALL SELECT 'video-taxonomy-review', 'Review Categories'
  UNION ALL SELECT 'video-admin-manage', 'Manage Accounts & Paths'
  UNION ALL SELECT 'video-admin-log', 'View Audit Logs'
  UNION ALL SELECT 'property-asset', 'Property Assets'
  UNION ALL SELECT 'property-customer', 'Residents & Owners'
  UNION ALL SELECT 'property-billing', 'Billing & Payments'
  UNION ALL SELECT 'property-repair', 'Repair Orders'
  UNION ALL SELECT 'property-equipment', 'Equipment & Inspection'
  UNION ALL SELECT 'property-pass', 'Access & Visitors'
  UNION ALL SELECT 'property-notice', 'Notices & Complaints'
) seed ON seed.code = m.menu_code
WHERE m.menu_type = 'BUTTON'
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- 超管获得语言管理全部权限；管理员可查看、新增、编辑与导入，不可删除语言。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'system-i18n' OR m.permission_code LIKE 'system:i18n:%')
WHERE r.role_code = 'admin';

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'system-i18n' OR m.permission_code IN (
    'system:i18n:create', 'system:i18n:update', 'system:i18n:import'
  ))
WHERE r.role_code = 'manager';

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== Phase 1：物业基础档案五张表 ====================
-- 空间档案：项目 -> 楼栋 -> 单元 -> 房屋；客户档案：业主/住户挂在房屋下。
-- dept_id 映射 sys_dept，供数据范围复用；所有语句可重复执行。

CREATE TABLE IF NOT EXISTS prop_community (
  id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
  community_code VARCHAR(64) NOT NULL COMMENT '项目编码',
  community_name VARCHAR(128) NOT NULL COMMENT '项目名称',
  community_type VARCHAR(32) NOT NULL DEFAULT 'RESIDENTIAL' COMMENT '项目类型字典值',
  province       VARCHAR(64) NOT NULL DEFAULT '',
  city           VARCHAR(64) NOT NULL DEFAULT '',
  district       VARCHAR(64) NOT NULL DEFAULT '',
  address        VARCHAR(255) NOT NULL DEFAULT '',
  dept_id        INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '归属部门，映射 sys_dept.id',
  company_name   VARCHAR(128) NOT NULL DEFAULT '' COMMENT '物业公司',
  contact_name   VARCHAR(64) NOT NULL DEFAULT '',
  contact_phone  VARCHAR(32) NOT NULL DEFAULT '',
  status         TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1 启用 / 0 停用',
  remark         VARCHAR(500) NOT NULL DEFAULT '',
  created_by     INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by     INT UNSIGNED NOT NULL DEFAULT 0,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_community_code (community_code),
  KEY idx_prop_community_dept (dept_id),
  KEY idx_prop_community_status (status)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业项目/小区档案';

CREATE TABLE IF NOT EXISTS prop_building (
  id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
  community_id   INT UNSIGNED NOT NULL COMMENT '所属项目',
  building_code  VARCHAR(64) NOT NULL COMMENT '楼栋编码（项目内唯一）',
  building_name  VARCHAR(128) NOT NULL COMMENT '楼栋名称',
  building_type  VARCHAR(32) NOT NULL DEFAULT 'RESIDENTIAL' COMMENT '楼栋类型字典值',
  floors         SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '地上层数',
  unit_count     SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '单元数',
  completed_at   DATE DEFAULT NULL COMMENT '竣工日期',
  status         TINYINT(1) NOT NULL DEFAULT 1,
  remark         VARCHAR(500) NOT NULL DEFAULT '',
  created_by     INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by     INT UNSIGNED NOT NULL DEFAULT 0,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_building_code (community_id, building_code),
  KEY idx_prop_building_community (community_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业楼栋档案';

CREATE TABLE IF NOT EXISTS prop_unit (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  community_id  INT UNSIGNED NOT NULL COMMENT '所属项目（冗余，便于数据范围过滤）',
  building_id   INT UNSIGNED NOT NULL COMMENT '所属楼栋',
  unit_code     VARCHAR(64) NOT NULL COMMENT '单元编码（楼栋内唯一）',
  unit_name     VARCHAR(128) NOT NULL COMMENT '单元名称',
  floors        SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '单元层数',
  elevator_flag TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否有电梯',
  stair_count   SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '楼梯数',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  remark        VARCHAR(500) NOT NULL DEFAULT '',
  created_by    INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by    INT UNSIGNED NOT NULL DEFAULT 0,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_unit_code (building_id, unit_code),
  KEY idx_prop_unit_community (community_id),
  KEY idx_prop_unit_building (building_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业单元档案';

CREATE TABLE IF NOT EXISTS prop_room (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  community_id  INT UNSIGNED NOT NULL COMMENT '所属项目（冗余，便于数据范围过滤）',
  building_id   INT UNSIGNED NOT NULL COMMENT '所属楼栋',
  unit_id       INT UNSIGNED NOT NULL COMMENT '所属单元',
  room_code     VARCHAR(64) NOT NULL COMMENT '房屋编码（单元内唯一）',
  room_name     VARCHAR(128) NOT NULL COMMENT '房屋名称，如 601',
  floor         INT NOT NULL DEFAULT 0 COMMENT '所在楼层',
  room_type     VARCHAR(32) NOT NULL DEFAULT 'RESIDENTIAL' COMMENT '房屋类型字典值',
  area          DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '建筑面积（平方米）',
  orientation   VARCHAR(16) NOT NULL DEFAULT '' COMMENT '朝向字典值',
  use_status    VARCHAR(32) NOT NULL DEFAULT 'IDLE' COMMENT '使用状态字典值：IDLE/OCCUPIED',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  remark        VARCHAR(500) NOT NULL DEFAULT '',
  created_by    INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by    INT UNSIGNED NOT NULL DEFAULT 0,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_room_code (unit_id, room_code),
  KEY idx_prop_room_community (community_id),
  KEY idx_prop_room_building (building_id),
  KEY idx_prop_room_unit (unit_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业房屋档案';

CREATE TABLE IF NOT EXISTS prop_owner (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  community_id  INT UNSIGNED NOT NULL COMMENT '所属项目（冗余，便于数据范围过滤）',
  room_id       INT UNSIGNED NOT NULL COMMENT '关联房屋',
  owner_name    VARCHAR(64) NOT NULL COMMENT '业主/住户姓名',
  owner_type    VARCHAR(32) NOT NULL DEFAULT 'OWNER' COMMENT '客户类型字典值：OWNER/RESIDENT',
  id_type       VARCHAR(32) NOT NULL DEFAULT 'IDCARD' COMMENT '证件类型字典值',
  id_no         VARCHAR(64) NOT NULL DEFAULT '' COMMENT '证件号码（接口按需脱敏）',
  phone         VARCHAR(32) NOT NULL DEFAULT '',
  gender        VARCHAR(16) NOT NULL DEFAULT '',
  relation      VARCHAR(32) NOT NULL DEFAULT '' COMMENT '与业主关系字典值',
  is_primary    TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否主业主',
  move_in_date  DATE DEFAULT NULL COMMENT '入住日期',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  remark        VARCHAR(500) NOT NULL DEFAULT '',
  created_by    INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by    INT UNSIGNED NOT NULL DEFAULT 0,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_prop_owner_community (community_id),
  KEY idx_prop_owner_room (room_id),
  KEY idx_prop_owner_name (owner_name),
  KEY idx_prop_owner_phone (phone)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业业主/住户档案';

-- Phase 1 业务字典：与平台字典管理共用同一套缓存与 i18n 机制。
INSERT IGNORE INTO sys_dict_type (dict_code, dict_name, remark) VALUES
  ('prop_community_type', '物业项目类型', '物业子系统基础档案'),
  ('prop_building_type', '物业楼栋类型', '物业子系统基础档案'),
  ('prop_room_type', '物业房屋类型', '物业子系统基础档案'),
  ('prop_orientation', '房屋朝向', '物业子系统基础档案'),
  ('prop_room_status', '房屋使用状态', '物业子系统基础档案'),
  ('prop_owner_type', '物业客户类型', '物业子系统基础档案'),
  ('prop_id_type', '物业证件类型', '物业子系统基础档案'),
  ('prop_relation', '业主关系', '物业子系统基础档案');

INSERT IGNORE INTO sys_dict_item (dict_type_id, item_value, item_label, sort_no)
SELECT t.id, seed.item_value, seed.item_label, seed.sort_no
FROM sys_dict_type t
JOIN (
  SELECT 'prop_community_type' AS dict_code, 'RESIDENTIAL' AS item_value, '住宅' AS item_label, 1 AS sort_no
  UNION ALL SELECT 'prop_community_type', 'COMMERCIAL', '商业', 2
  UNION ALL SELECT 'prop_community_type', 'MIXED', '综合', 3
  UNION ALL SELECT 'prop_building_type', 'RESIDENTIAL', '住宅楼', 1
  UNION ALL SELECT 'prop_building_type', 'APARTMENT', '公寓', 2
  UNION ALL SELECT 'prop_building_type', 'OFFICE', '写字楼', 3
  UNION ALL SELECT 'prop_room_type', 'RESIDENTIAL', '住宅', 1
  UNION ALL SELECT 'prop_room_type', 'SHOP', '商铺', 2
  UNION ALL SELECT 'prop_room_type', 'PARKING', '车位', 3
  UNION ALL SELECT 'prop_orientation', 'SOUTH', '朝南', 1
  UNION ALL SELECT 'prop_orientation', 'NORTH', '朝北', 2
  UNION ALL SELECT 'prop_orientation', 'EAST', '朝东', 3
  UNION ALL SELECT 'prop_orientation', 'WEST', '朝西', 4
  UNION ALL SELECT 'prop_room_status', 'IDLE', '空置', 1
  UNION ALL SELECT 'prop_room_status', 'OCCUPIED', '已入住', 2
  UNION ALL SELECT 'prop_owner_type', 'OWNER', '业主', 1
  UNION ALL SELECT 'prop_owner_type', 'RESIDENT', '住户', 2
  UNION ALL SELECT 'prop_id_type', 'IDCARD', '身份证', 1
  UNION ALL SELECT 'prop_id_type', 'PASSPORT', '护照', 2
  UNION ALL SELECT 'prop_id_type', 'UNIFIED_CODE', '统一社会信用代码', 3
  UNION ALL SELECT 'prop_relation', 'SELF', '本人', 1
  UNION ALL SELECT 'prop_relation', 'SPOUSE', '配偶', 2
  UNION ALL SELECT 'prop_relation', 'FAMILY', '家属', 3
  UNION ALL SELECT 'prop_relation', 'TENANT', '租户', 4
) seed ON seed.dict_code = t.dict_code
WHERE t.dict_code = seed.dict_code;

INSERT INTO sys_i18n_en_us_other (module, ref_id, field, value)
SELECT 'dict_item', i.id, 'label', seed.value
FROM sys_dict_item i
JOIN sys_dict_type t ON t.id = i.dict_type_id
JOIN (
  SELECT 'RESIDENTIAL' AS item_value, 'Residential' AS value
  UNION ALL SELECT 'COMMERCIAL', 'Commercial'
  UNION ALL SELECT 'MIXED', 'Mixed'
  UNION ALL SELECT 'APARTMENT', 'Apartment'
  UNION ALL SELECT 'OFFICE', 'Office'
  UNION ALL SELECT 'SHOP', 'Shop'
  UNION ALL SELECT 'PARKING', 'Parking space'
  UNION ALL SELECT 'SOUTH', 'South facing'
  UNION ALL SELECT 'NORTH', 'North facing'
  UNION ALL SELECT 'EAST', 'East facing'
  UNION ALL SELECT 'WEST', 'West facing'
  UNION ALL SELECT 'IDLE', 'Vacant'
  UNION ALL SELECT 'OCCUPIED', 'Occupied'
  UNION ALL SELECT 'OWNER', 'Owner'
  UNION ALL SELECT 'RESIDENT', 'Resident'
  UNION ALL SELECT 'IDCARD', 'ID card'
  UNION ALL SELECT 'PASSPORT', 'Passport'
  UNION ALL SELECT 'UNIFIED_CODE', 'Unified social credit code'
  UNION ALL SELECT 'SELF', 'Self'
  UNION ALL SELECT 'SPOUSE', 'Spouse'
  UNION ALL SELECT 'FAMILY', 'Family member'
  UNION ALL SELECT 'TENANT', 'Tenant'
) seed ON seed.item_value = i.item_value
WHERE t.dict_code LIKE 'prop_%'
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- 新增/编辑/删除按钮作为独立权限行，供角色授权树勾选。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag)
VALUES
  ('property-asset-create', 'property-asset-buildings', 'BUTTON', '新增空间档案', '', '', '', 'property:asset:create', 'property', 618, 0, 0),
  ('property-asset-update', 'property-asset-buildings', 'BUTTON', '编辑空间档案', '', '', '', 'property:asset:update', 'property', 619, 0, 0),
  ('property-asset-delete', 'property-asset-buildings', 'BUTTON', '删除空间档案', '', '', '', 'property:asset:delete', 'property', 620, 0, 0),
  ('property-customer-create', 'property-customer', 'BUTTON', '新增客户档案', '', '', '', 'property:customer:create', 'property', 621, 0, 0),
  ('property-customer-update', 'property-customer', 'BUTTON', '编辑客户档案', '', '', '', 'property:customer:update', 'property', 622, 0, 0),
  ('property-customer-delete', 'property-customer', 'BUTTON', '删除客户档案', '', '', '', 'property:customer:delete', 'property', 623, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.permission_code LIKE 'property:%'
WHERE r.role_code = 'admin';

INSERT INTO sys_i18n_en_us_menu_button (ref_id, field, value)
SELECT m.id, 'desc', seed.value
FROM sys_menu m
JOIN (
  SELECT 'property-asset-create' AS code, 'Create property assets' AS value
  UNION ALL SELECT 'property-asset-update', 'Edit property assets'
  UNION ALL SELECT 'property-asset-delete', 'Delete property assets'
  UNION ALL SELECT 'property-customer-create', 'Create owners and residents'
  UNION ALL SELECT 'property-customer-update', 'Edit owners and residents'
  UNION ALL SELECT 'property-customer-delete', 'Delete owners and residents'
) seed ON seed.code = m.menu_code
WHERE m.menu_type = 'BUTTON'
ON DUPLICATE KEY UPDATE value = VALUES(value);

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'dict_version');

-- 验证码题型已改为每个子系统独立配置（sys_subsystem.captcha_type），
-- 旧的全局参数 captcha.type 不再使用；存量数据保留但不再读取。

-- ==================== Phase 2：物业收费闭环 ====================
-- 收费项目 -> 账单 -> 收费记录 -> 欠费统计。三张表均冗余 community_id，
-- 通过 prop_community.dept_id 复用 sys_dept 数据范围；所有语句可重复执行。

CREATE TABLE IF NOT EXISTS prop_fee_item (
  id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
  community_id INT UNSIGNED NOT NULL COMMENT '所属项目',
  fee_code     VARCHAR(64) NOT NULL COMMENT '收费项目编码（项目内唯一）',
  fee_name     VARCHAR(128) NOT NULL COMMENT '收费项目名称',
  fee_type     VARCHAR(32) NOT NULL DEFAULT 'PROPERTY' COMMENT '费用类型字典值',
  charge_mode  VARCHAR(32) NOT NULL DEFAULT 'MONTHLY' COMMENT '计费方式字典值',
  unit_price   DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '单价',
  price_unit   VARCHAR(32) NOT NULL DEFAULT '元/月' COMMENT '单价单位说明',
  area_based   TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否按建筑面积计费：1 单价乘以房屋面积',
  status       TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1 启用 / 0 停用',
  remark       VARCHAR(500) NOT NULL DEFAULT '',
  created_by   INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by   INT UNSIGNED NOT NULL DEFAULT 0,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_fee_item_code (community_id, fee_code),
  KEY idx_prop_fee_item_community (community_id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业收费项目';

CREATE TABLE IF NOT EXISTS prop_bill (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  bill_no          VARCHAR(64) NOT NULL COMMENT '账单号',
  community_id     INT UNSIGNED NOT NULL COMMENT '所属项目（冗余，便于数据范围过滤）',
  room_id          INT UNSIGNED NOT NULL COMMENT '关联房屋',
  owner_id         INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '关联业主：0 表示尚未指定',
  fee_item_id      INT UNSIGNED NOT NULL COMMENT '关联收费项目',
  billing_period   VARCHAR(7) NOT NULL COMMENT '账期 YYYY-MM',
  period_start     DATE DEFAULT NULL COMMENT '计费周期起',
  period_end       DATE DEFAULT NULL COMMENT '计费周期止',
  charge_amount    DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '计费金额',
  discount_amount  DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '减免金额',
  receivable_amount DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '应收金额=计费-减免',
  received_amount  DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '已收金额（由收费记录核销）',
  due_date         DATE DEFAULT NULL COMMENT '应收日期/到期日',
  bill_status      VARCHAR(16) NOT NULL DEFAULT 'UNPAID' COMMENT '账单状态字典值：UNPAID/PARTIAL/PAID/VOID',
  remark           VARCHAR(500) NOT NULL DEFAULT '',
  created_by       INT UNSIGNED NOT NULL DEFAULT 0,
  updated_by       INT UNSIGNED NOT NULL DEFAULT 0,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_bill_no (bill_no),
  UNIQUE KEY uk_prop_bill_period (fee_item_id, room_id, billing_period),
  KEY idx_prop_bill_community (community_id),
  KEY idx_prop_bill_room (room_id),
  KEY idx_prop_bill_owner (owner_id),
  KEY idx_prop_bill_status (bill_status),
  KEY idx_prop_bill_due (due_date)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业收费账单';

CREATE TABLE IF NOT EXISTS prop_payment (
  id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
  payment_no   VARCHAR(64) NOT NULL COMMENT '收费流水号',
  bill_id      INT UNSIGNED NOT NULL COMMENT '关联账单',
  community_id INT UNSIGNED NOT NULL COMMENT '所属项目（冗余，便于数据范围过滤）',
  room_id      INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '关联房屋（冗余）',
  owner_id     INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '关联业主（冗余）',
  amount       DECIMAL(10, 2) NOT NULL DEFAULT 0.00 COMMENT '本次收款金额',
  pay_method   VARCHAR(32) NOT NULL DEFAULT 'CASH' COMMENT '收款方式字典值',
  paid_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '收款时间',
  payee        VARCHAR(64) NOT NULL DEFAULT '' COMMENT '收款人',
  remark       VARCHAR(500) NOT NULL DEFAULT '',
  created_by   INT UNSIGNED NOT NULL DEFAULT 0,
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_prop_payment_no (payment_no),
  KEY idx_prop_payment_bill (bill_id),
  KEY idx_prop_payment_community (community_id),
  KEY idx_prop_payment_paid (paid_at)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='物业收费记录（核销账单）';

-- Phase 2 业务字典
INSERT IGNORE INTO sys_dict_type (dict_code, dict_name, remark) VALUES
  ('prop_fee_type', '物业费用类型', '物业子系统收费闭环'),
  ('prop_charge_mode', '物业计费方式', '物业子系统收费闭环'),
  ('prop_pay_method', '物业收款方式', '物业子系统收费闭环'),
  ('prop_bill_status', '物业账单状态', '物业子系统收费闭环');

INSERT IGNORE INTO sys_dict_item (dict_type_id, item_value, item_label, sort_no)
SELECT t.id, seed.item_value, seed.item_label, seed.sort_no
FROM sys_dict_type t
JOIN (
  SELECT 'prop_fee_type' AS dict_code, 'PROPERTY' AS item_value, '物业费' AS item_label, 1 AS sort_no
  UNION ALL SELECT 'prop_fee_type', 'PARKING', '停车费', 2
  UNION ALL SELECT 'prop_fee_type', 'UTILITY', '水电费', 3
  UNION ALL SELECT 'prop_fee_type', 'PUBLIC', '公摊费', 4
  UNION ALL SELECT 'prop_fee_type', 'OTHER', '其他费用', 5
  UNION ALL SELECT 'prop_charge_mode', 'MONTHLY', '按月', 1
  UNION ALL SELECT 'prop_charge_mode', 'QUARTERLY', '按季', 2
  UNION ALL SELECT 'prop_charge_mode', 'YEARLY', '按年', 3
  UNION ALL SELECT 'prop_charge_mode', 'ONE_TIME', '一次性', 4
  UNION ALL SELECT 'prop_pay_method', 'CASH', '现金', 1
  UNION ALL SELECT 'prop_pay_method', 'WECHAT', '微信', 2
  UNION ALL SELECT 'prop_pay_method', 'ALIPAY', '支付宝', 3
  UNION ALL SELECT 'prop_pay_method', 'BANK', '银行转账', 4
  UNION ALL SELECT 'prop_pay_method', 'OTHER', '其他', 5
  UNION ALL SELECT 'prop_bill_status', 'UNPAID', '待缴费', 1
  UNION ALL SELECT 'prop_bill_status', 'PARTIAL', '部分缴费', 2
  UNION ALL SELECT 'prop_bill_status', 'PAID', '已缴清', 3
  UNION ALL SELECT 'prop_bill_status', 'VOID', '已作废', 4
) seed ON seed.dict_code = t.dict_code
WHERE t.dict_code = seed.dict_code;

-- 新增收费菜单指向收费项目页；子页由前端路由承载。
UPDATE sys_menu SET route_path = '/property/billing/items'
WHERE menu_code = 'property-billing' AND route_path <> '/property/billing/items';

-- 收费闭环按钮权限（授权树独立可勾选）
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag)
VALUES
  ('property-billing-create', 'property-billing-bills', 'BUTTON', '新增收费数据', '', '', '', 'property:billing:create', 'property', 624, 0, 0),
  ('property-billing-update', 'property-billing-bills', 'BUTTON', '编辑收费数据', '', '', '', 'property:billing:update', 'property', 625, 0, 0),
  ('property-billing-delete', 'property-billing-bills', 'BUTTON', '删除收费数据', '', '', '', 'property:billing:delete', 'property', 626, 0, 0),
  ('property-billing-collect', 'property-billing-bills', 'BUTTON', '账单收费', '', '', '', 'property:billing:collect', 'property', 627, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1 AND m.permission_code LIKE 'property:billing:%'
WHERE r.role_code = 'admin';

-- 英文词条：分类名、字典项与按钮
INSERT INTO sys_i18n_en_us_other (module, ref_id, field, value)
SELECT 'dict_item', i.id, 'label', seed.value
FROM sys_dict_item i
JOIN sys_dict_type t ON t.id = i.dict_type_id
JOIN (
  SELECT 'PROPERTY' AS code, 'Property fee' AS value
  UNION ALL SELECT 'PARKING', 'Parking fee'
  UNION ALL SELECT 'UTILITY', 'Utilities'
  UNION ALL SELECT 'PUBLIC', 'Public share'
  UNION ALL SELECT 'OTHER', 'Other'
  UNION ALL SELECT 'MONTHLY', 'Monthly'
  UNION ALL SELECT 'QUARTERLY', 'Quarterly'
  UNION ALL SELECT 'YEARLY', 'Yearly'
  UNION ALL SELECT 'ONE_TIME', 'One time'
  UNION ALL SELECT 'CASH', 'Cash'
  UNION ALL SELECT 'WECHAT', 'WeChat'
  UNION ALL SELECT 'ALIPAY', 'Alipay'
  UNION ALL SELECT 'BANK', 'Bank transfer'
  UNION ALL SELECT 'UNPAID', 'Unpaid'
  UNION ALL SELECT 'PARTIAL', 'Partial'
  UNION ALL SELECT 'PAID', 'Paid'
  UNION ALL SELECT 'VOID', 'Void'
) seed ON seed.code = i.item_value
WHERE t.dict_code IN ('prop_fee_type', 'prop_charge_mode', 'prop_pay_method', 'prop_bill_status')
ON DUPLICATE KEY UPDATE value = VALUES(value);

INSERT INTO sys_i18n_en_us_menu_button (ref_id, field, value)
SELECT m.id, 'desc', seed.value
FROM sys_menu m
JOIN (
  SELECT 'property-billing-create' AS code, 'Create billing data' AS value
  UNION ALL SELECT 'property-billing-update', 'Edit billing data'
  UNION ALL SELECT 'property-billing-delete', 'Delete billing data'
  UNION ALL SELECT 'property-billing-collect', 'Collect payment'
) seed ON seed.code = m.menu_code
WHERE m.menu_type = 'BUTTON'
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- 主系统标识统一为 main：存量库空串菜单幂等迁移（子系统行不受影响）。
UPDATE sys_menu SET sub_code = 'main' WHERE sub_code = '' OR sub_code IS NULL;

-- 默认主页（仅当对应系统尚无主页时设置，重复执行不覆盖用户配置）。
UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'workbench' AND sub_code = 'main'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'main' AND is_home = 1) x);

UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'property-dashboard' AND sub_code = 'property'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'property' AND is_home = 1) x);

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'dict_version');

-- ------------------------------------------------------------------------
-- [2/22] SOURCE: sql/common/schema_customer.sql
-- ------------------------------------------------------------------------
-- 多客户（租户）与子系统订阅：增量幂等 DDL
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/schema_customer.sql
-- 与 backend/sql/common/base_schema.sql 同范式（CREATE TABLE IF NOT EXISTS + information_schema 幂等补列 + INSERT IGNORE seed）
-- 不改动现有表语义；独立文件，可重复执行。执行后递增 permission_version 清权限缓存。
-- 决策依据：角色按客户隔离；保持单一 Flask 入口 + 路径前缀挂载；视频纳入统一 RBAC 并保留 role 兼容层。

USE video_manager;

-- ==================== 1. 客户主体 ====================
CREATE TABLE IF NOT EXISTS sys_customer (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '客户 ID',
  customer_code VARCHAR(64) NOT NULL UNIQUE COMMENT '客户编码：稳定键',
  customer_name VARCHAR(64) NOT NULL COMMENT '客户名称',
  short_name    VARCHAR(16) NOT NULL DEFAULT '' COMMENT '简称',
  contact_name  VARCHAR(50) NOT NULL DEFAULT '' COMMENT '联系人',
  contact_phone VARCHAR(30) NOT NULL DEFAULT '' COMMENT '联系电话',
  status        TINYINT(1) NOT NULL DEFAULT 1 COMMENT '状态：1 启用 / 0 停用',
  remark        VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  KEY idx_status (status)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='客户（租户）主体：账号、角色、部门均归属客户';

-- 固定 id=1 为平台运营方：存量账号补列时 DEFAULT 1 指向本行，不产生无主账号。
INSERT IGNORE INTO sys_customer
  (id, customer_code, customer_name, short_name, status, remark)
VALUES
  (1, 'platform', '平台运营方', '平台', 1, '内置客户：平台超管与内置角色归属，不对外交付');

-- ==================== 2. 客户与子系统订阅 ====================
CREATE TABLE IF NOT EXISTS sys_customer_subsystem (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '订阅 ID',
  customer_id  INT UNSIGNED NOT NULL COMMENT '客户 ID，指向 sys_customer.id',
  sub_code     VARCHAR(64) NOT NULL COMMENT '子系统编码，对应 sys_subsystem.sub_code',
  enabled_flag TINYINT(1) NOT NULL DEFAULT 1 COMMENT '订阅状态：1 启用 / 0 暂停',
  expires_at   DATETIME NULL COMMENT '到期时间，NULL 表示长期有效',
  remark       VARCHAR(255) NOT NULL DEFAULT '' COMMENT '备注',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  UNIQUE KEY uk_customer_sub (customer_id, sub_code),
  KEY idx_sub (sub_code)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='客户-子系统订阅：决定该客户可见与可用的子系统';

-- 主系统（管理控制台）是平台底座，所有客户天然可用，不参与订阅；
-- 视频/物业等真实子系统按 sys_subsystem 登记，由管理员逐客户授权订阅。

-- ==================== 3. 幂等补列：客户归属 ====================
-- users.customer_id：存量账号补列后归到平台客户，由管理员再逐个迁移到目标客户。
SET @uc_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'users' AND column_name = 'customer_id'
);
SET @uc_ddl = IF(
  @uc_exists = 0,
  'ALTER TABLE users ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 1 COMMENT ''所属客户 ID，指向 sys_customer.id；1 为平台运营方'' AFTER id',
  'SELECT ''users.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @uc_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
-- 索引单独补：列已存在但索引缺失的库也能补齐。
SET @uc_idx = (
  SELECT COUNT(*) FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'users' AND index_name = 'idx_customer'
);
SET @uc_idx_ddl = IF(
  @uc_idx = 0,
  'ALTER TABLE users ADD KEY idx_customer (customer_id)',
  'SELECT ''users.idx_customer 已存在，跳过'' AS msg'
);
PREPARE stmt FROM @uc_idx_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- sys_role.customer_id：0 表示平台内置角色（模板/平台方专用），>0 表示客户自有角色。
SET @rc_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_role' AND column_name = 'customer_id'
);
SET @rc_ddl = IF(
  @rc_exists = 0,
  'ALTER TABLE sys_role ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''所属客户 ID：0 平台内置角色，>0 客户自有角色'' AFTER id',
  'SELECT ''sys_role.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @rc_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 角色编码唯一键改为（客户, 编码）复合唯一：不同客户可各有一套 manager / operator。
SET @rc_uniq = (
  SELECT COUNT(*) FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role' AND index_name = 'uk_customer_role'
);
SET @rc_uniq_ddl = IF(
  @rc_uniq = 0,
  'ALTER TABLE sys_role DROP INDEX role_code, ADD UNIQUE KEY uk_customer_role (customer_id, role_code)',
  'SELECT ''sys_role.uk_customer_role 已存在，跳过'' AS msg'
);
PREPARE stmt FROM @rc_uniq_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量四个内置角色归入平台客户维度（customer_id=0），保持 admin/reviewer/manager/user 编码不变。
UPDATE sys_role SET customer_id = 0 WHERE customer_id = 0 OR customer_id IS NULL;

-- sys_dept.customer_id：部门树按客户隔离，CUSTOM 数据范围只在客户内部生效。
SET @dc_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_dept' AND column_name = 'customer_id'
);
SET @dc_ddl = IF(
  @dc_exists = 0,
  'ALTER TABLE sys_dept ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 1 COMMENT ''所属客户 ID，指向 sys_customer.id；1 为平台运营方'' AFTER id',
  'SELECT ''sys_dept.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @dc_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ==================== 4. 幂等补列：审计上下文 ====================
-- 三列同批新增，以首列是否存在作为整批判定；缺列的历史库一次补齐。
SET @ol_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_operate_log' AND column_name = 'customer_id'
);
SET @ol_ddl = IF(
  @ol_exists = 0,
  'ALTER TABLE sys_operate_log ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''操作人所属客户 ID，未登录为 0'' AFTER operator_id, ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT '''' COMMENT ''操作所在子系统编码，空为主系统'' AFTER customer_id, ADD COLUMN permission_code VARCHAR(100) NOT NULL DEFAULT '''' COMMENT ''命中的功能权限码'' AFTER sub_code, ADD KEY idx_customer (customer_id, created_at), ADD KEY idx_sub (sub_code)',
  'SELECT ''sys_operate_log 审计上下文字段已存在，跳过'' AS msg'
);
PREPARE stmt FROM @ol_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @ll_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_login_log' AND column_name = 'customer_id'
);
SET @ll_ddl = IF(
  @ll_exists = 0,
  'ALTER TABLE sys_login_log ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''登录账号所属客户 ID，失败且账号不存在为 0'' AFTER user_id, ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT '''' COMMENT ''登录入口子系统编码，空为主系统'' AFTER customer_id, ADD KEY idx_customer (customer_id, created_at)',
  'SELECT ''sys_login_log 审计上下文字段已存在，跳过'' AS msg'
);
PREPARE stmt FROM @ll_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @el_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_exception_log' AND column_name = 'customer_id'
);
SET @el_ddl = IF(
  @el_exists = 0,
  'ALTER TABLE sys_exception_log ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''触发账号所属客户 ID，未登录为 0'' AFTER user_id, ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT '''' COMMENT ''发生异常的子系统编码，空为主系统'' AFTER customer_id, ADD KEY idx_customer (customer_id, created_at)',
  'SELECT ''sys_exception_log 审计上下文字段已存在，跳过'' AS msg'
);
PREPARE stmt FROM @el_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ==================== 5. 中控配置台菜单与按钮 ====================
-- component_key 留空，与 property-* seed 一致；路由组件由前端动态路由白名单注册。
INSERT IGNORE INTO sys_menu
  (menu_code, parent_code, menu_type, title, route_path, component_key, icon_key, permission_code, sub_code, sort_no, visible_flag, cache_flag)
VALUES
  ('customer-root',        '',              'DIR',    '客户与授权',        '/main/customer',            '', 'user',        '',                             '', 700, 1, 0),
  ('customer-list',        'customer-root', 'MENU',   '客户管理',          '/main/customer/list',       '', 'office-building', 'system:customer:list',       '', 701, 1, 0),
  -- 订阅与跨系统权限都依赖「先选定客户」，已并入客户管理页的行内按钮；
  -- 菜单保留仅为承载权限码（授权树仍可勾选），visible_flag=0 避免出现空壳页。
  ('customer-subscription','customer-root', 'MENU',   '子系统订阅',        '/main/customer/subscription','', 'app-store',    'system:subscription:list',     '', 702, 0, 0),
  ('customer-auth',        'customer-root', 'MENU',   '跨系统权限配置',    '/main/customer/auth',       '', 'lock',         'system:customer:auth:view',    '', 703, 0, 0),
  ('customer-create',      'customer-list', 'BUTTON', '新增客户',          '',                              '', '',           'system:customer:create',       '', 704, 0, 0),
  ('customer-update',      'customer-list', 'BUTTON', '编辑客户',          '',                              '', '',           'system:customer:update',       '', 705, 0, 0),
  ('customer-delete',      'customer-list', 'BUTTON', '删除客户',          '',                              '', '',           'system:customer:delete',       '', 706, 0, 0),
  ('subscription-assign',  'customer-subscription', 'BUTTON', '保存订阅',  '',                              '', '',           'system:subscription:assign',   '', 707, 0, 0),
  ('customer-auth-save',   'customer-auth', 'BUTTON', '保存权限',          '',                              '', '',           'system:customer:auth:save',    '', 708, 0, 0);

UPDATE sys_menu m
JOIN sys_menu p ON p.menu_code = m.parent_code
SET m.parent_id = p.id
WHERE m.parent_code <> '' AND m.parent_id = 0;

-- 平台超管获得全部新增菜单与按钮。
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT r.id, m.id FROM sys_role r
JOIN sys_menu m ON m.status = 1
  AND (m.menu_code = 'customer-root' OR m.permission_code LIKE 'system:customer:%' OR m.permission_code LIKE 'system:subscription:%')
WHERE r.role_code = 'admin' AND r.customer_id = 0;

-- 内置英文译文：中文源文案仍在 sys_menu.title，此处只补译文。
INSERT INTO sys_i18n_en_us_menu (ref_id, field, value)
SELECT m.id, 'title', seed.trans
FROM sys_menu m
JOIN (
  SELECT 'customer-root' AS code, 'Customers & access' AS trans
  UNION ALL SELECT 'customer-list', 'Customers'
  UNION ALL SELECT 'customer-subscription', 'Subscriptions'
  UNION ALL SELECT 'customer-auth', 'Cross-system permissions'
  UNION ALL SELECT 'customer-create', 'Create customer'
  UNION ALL SELECT 'customer-update', 'Edit customer'
  UNION ALL SELECT 'customer-delete', 'Delete customer'
  UNION ALL SELECT 'subscription-assign', 'Save subscriptions'
  UNION ALL SELECT 'customer-auth-save', 'Save permissions'
) seed ON seed.code = m.menu_code
ON DUPLICATE KEY UPDATE value = VALUES(value);

-- ==================== 6. 缓存失效 ====================
-- 菜单、权限、字典缓存统一按版本号失效；接口写操作也会调用 bump_permission_version()。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== 7. 取消平台模板归属 ====================
-- 已移至 schema_customer_role.sql 末尾：该段依赖本脚本建立的 sys_customer_role
-- 以及 sys_role_menu / sys_role_dept 的 customer_id 客户维度结构，须在其后执行。

-- ------------------------------------------------------------------------
-- [3/22] SOURCE: sql/common/schema_customer_role.sql
-- ------------------------------------------------------------------------
-- 角色模型重构：模板角色共用引用 + 客户自建角色并存
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/schema_customer_role.sql
-- 对应回滚：backend/sql/common/rollback_customer_role.sql
--
-- 设计要点：
-- 1. sys_role 保留两种角色：customer_id=0 平台内置模板（admin/manager/reviewer/user），
--    customer_id>0 客户自建角色；不再在建客户时克隆模板角色到客户名下。
-- 2. 新增 sys_customer_role：客户"启用"的角色清单（引用模板或自建），承载该客户下
--    这个角色的数据范围（data_scope），实现"角色共用、数据范围按客户隔离"。
-- 3. sys_role_menu / sys_role_dept 增加 customer_id 列并纳入主键，授权按客户维度隔离；
--    customer_id=0 的行表示平台方自身的授权（历史 seed 授权均落此维度）。
-- 4. 幂等：所有补列/改主键/建表/迁移均通过 information_schema 判断，可重复执行。
-- 5. 迁移：把历史"克隆角色"(customer_id>0) 的菜单/部门授权折算到共用模板角色的
--    customer_id 维度；克隆角色无用户引用时直接删除，有引用时保留并登记为自建角色。
--    执行后递增 permission_version 清权限缓存。

USE video_manager;

-- ==================== 1. sys_customer_role：客户启用的角色 ====================
CREATE TABLE IF NOT EXISTS sys_customer_role (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键',
  customer_id   INT UNSIGNED NOT NULL COMMENT '客户 ID，指向 sys_customer.id',
  role_id       INT UNSIGNED NOT NULL COMMENT '角色 ID，指向 sys_role.id（模板 0 或自建 >0）',
  role_kind     VARCHAR(16) NOT NULL DEFAULT 'template' COMMENT '来源：template 平台模板 / own 客户自建',
  data_scope    VARCHAR(20) NOT NULL DEFAULT 'SELF' COMMENT '该客户下此角色的数据范围：ALL/DEPT/DEPT_TREE/SELF/CUSTOM',
  sort_no       INT NOT NULL DEFAULT 0 COMMENT '排序号',
  enabled_flag  TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用：1 启用 / 0 停用',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  UNIQUE KEY uk_customer_role (customer_id, role_id),
  KEY idx_customer (customer_id, enabled_flag),
  CONSTRAINT fk_cr_customer FOREIGN KEY (customer_id) REFERENCES sys_customer (id) ON DELETE CASCADE,
  CONSTRAINT fk_cr_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='客户-角色关联：共用模板角色的启用与按客户的数据范围';

-- ==================== 2. sys_role_menu 增加 customer_id 维度 ====================
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_menu' AND column_name = 'customer_id'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE sys_role_menu ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''授权所属客户：0 平台方，>0 客户'' AFTER role_id',
  'SELECT ''sys_role_menu.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 主键改为 (customer_id, role_id, menu_id)：主键被外键引用，需先删外键，改完再重建。
SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_menu' AND index_name = 'PRIMARY'
);
-- 注意：MySQL 外键名在 schema 内全局唯一，DROP 与 ADD 同名不能在一条 ALTER 中完成，故拆步。
SET @need_change = IF(@pk_cols = 'role_id,menu_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_menu', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP PRIMARY KEY, ADD PRIMARY KEY (customer_id, role_id, menu_id)', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_menu FOREIGN KEY (menu_id) REFERENCES sys_menu (id) ON DELETE CASCADE', 'SELECT ''sys_role_menu 主键已是客户维度，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 3. sys_role_dept 增加 customer_id 维度 ====================
SET @col_exists = (
  SELECT COUNT(*) FROM information_schema.columns
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_dept' AND column_name = 'customer_id'
);
SET @sql = IF(@col_exists = 0,
  'ALTER TABLE sys_role_dept ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT ''授权所属客户：0 平台方，>0 客户'' AFTER role_id',
  'SELECT ''sys_role_dept.customer_id 已存在，跳过补列'' AS msg'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_dept' AND index_name = 'PRIMARY'
);
SET @need_change = IF(@pk_cols = 'role_id,dept_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_dept', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP PRIMARY KEY, ADD PRIMARY KEY (customer_id, role_id, dept_id)', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_dept FOREIGN KEY (dept_id) REFERENCES sys_dept (id) ON DELETE CASCADE', 'SELECT ''sys_role_dept 主键已是客户维度，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 4. 存量数据迁移 ====================
-- 4.1 为每个客户登记其"启用"的模板角色（沿用原克隆角色的数据范围作为起始值）。
--     仅登记该客户名下存在克隆角色的模板，避免给所有客户灌入 4 个模板造成角色页再膨胀。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT r.customer_id, t.id, 'template', r.data_scope, r.sort_no, r.status
FROM sys_role r
JOIN sys_role t ON t.customer_id = 0 AND t.role_code = r.role_code
WHERE r.customer_id > 0 AND r.built_in = 1;

-- 4.2 把克隆角色(id>0)的菜单授权折算到共用模板角色(t.id)的客户维度。
--     IGNORE 处理目标已存在的冲突（幂等重跑）。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT r.customer_id, t.id, rm.menu_id
FROM sys_role r
JOIN sys_role t ON t.customer_id = 0 AND t.role_code = r.role_code
JOIN sys_role_menu rm ON rm.role_id = r.id AND rm.customer_id = 0
WHERE r.customer_id > 0 AND r.built_in = 1;

-- 4.3 同理迁移部门授权。
INSERT IGNORE INTO sys_role_dept (customer_id, role_id, dept_id)
SELECT r.customer_id, t.id, rd.dept_id
FROM sys_role r
JOIN sys_role t ON t.customer_id = 0 AND t.role_code = r.role_code
JOIN sys_role_dept rd ON rd.role_id = r.id AND rd.customer_id = 0
WHERE r.customer_id > 0 AND r.built_in = 1;

-- 4.4 清理克隆角色的旧授权行（customer_id=0 且 role_id 指向克隆角色）。
DELETE rm FROM sys_role_menu rm
JOIN sys_role r ON r.id = rm.role_id
WHERE r.customer_id > 0 AND r.built_in = 1 AND rm.customer_id = 0;

DELETE rd FROM sys_role_dept rd
JOIN sys_role r ON r.id = rd.role_id
WHERE r.customer_id > 0 AND r.built_in = 1 AND rd.customer_id = 0;

-- 4.5 克隆角色的用户引用重定向到对应模板角色。
--     克隆角色判定 = customer_id>0 且 built_in=1（建客户时的自动克隆）。
--     先删掉"用户已持有对应模板角色"的重复引用，避免重定向时主键冲突。
DELETE ur FROM sys_user_role ur
JOIN sys_role clone ON clone.id = ur.role_id AND clone.customer_id > 0 AND clone.built_in = 1
JOIN sys_role tpl ON tpl.customer_id = 0 AND tpl.role_code = clone.role_code
JOIN sys_user_role exist ON exist.user_id = ur.user_id AND exist.role_id = tpl.id;

UPDATE sys_user_role ur
JOIN sys_role clone ON clone.id = ur.role_id AND clone.customer_id > 0 AND clone.built_in = 1
JOIN sys_role tpl ON tpl.customer_id = 0 AND tpl.role_code = clone.role_code
SET ur.role_id = tpl.id;

-- 4.6 删除全部克隆角色（此时已无用户/授权引用）。
DELETE FROM sys_role WHERE customer_id > 0 AND built_in = 1;

-- 4.7 真正的自建角色（customer_id>0 且 built_in=0）登记为 own。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT r.customer_id, r.id, 'own', r.data_scope, r.sort_no, r.status
FROM sys_role r
WHERE r.customer_id > 0 AND r.built_in = 0;

-- 4.8 平台方登记：平台运营方(customer_id=1)启用全部 4 个模板角色，数据范围取模板自身。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT 1, r.id, 'template', r.data_scope, r.sort_no, r.status
FROM sys_role r WHERE r.customer_id = 0;

-- ==================== 5. 取消平台模板归属（2026-12-07，幂等） ====================
-- 「平台角色模板」虚拟归属(customer_id=0)取消：内置角色统一归属平台运营方(id=1)，
-- 每条角色数据都有真实客户归属可查；跨客户复用走 sys_customer_role 登记记录。
-- 依赖本脚本 §1-§4 建立的 sys_customer_role 与客户维度授权结构，故放在 §4.8 之后。
UPDATE sys_role SET customer_id = 1 WHERE customer_id = 0;
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, role_id, menu_id FROM sys_role_menu WHERE customer_id = 0;
DELETE FROM sys_role_menu WHERE customer_id = 0;
INSERT IGNORE INTO sys_role_dept (customer_id, role_id, dept_id)
SELECT 1, role_id, dept_id FROM sys_role_dept WHERE customer_id = 0;
DELETE FROM sys_role_dept WHERE customer_id = 0;
-- 内置角色登记给已存在客户（不含平台运营方自身，其已有登记），客户可按需在授权台移除。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT c.id, r.id, 'template', r.data_scope, r.sort_no, 1
FROM sys_customer c
JOIN sys_role r ON r.customer_id = 1 AND r.built_in = 1
WHERE c.id <> 1;

-- ==================== 6. 递增权限缓存版本 ====================
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ==================== 校验输出 ====================
SELECT 'sys_customer_role' AS tbl, COUNT(*) AS rows_count FROM sys_customer_role
UNION ALL SELECT 'sys_role_menu(customer>0)', COUNT(*) FROM sys_role_menu WHERE customer_id > 0
UNION ALL SELECT 'sys_role(customer>0)', COUNT(*) FROM sys_role WHERE customer_id > 0;

-- ------------------------------------------------------------------------
-- [4/22] SOURCE: sql/common/schema_menu_component.sql
-- ------------------------------------------------------------------------
-- 组件标识注册表：菜单管理页「组件标识」下拉的数据源，按子系统隔离。
-- 幂等；主系统 sub_code='main'（与 sys_menu 约定一致），子系统用 sys_subsystem.sub_code。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_menu_component.sql

-- 1) 表
CREATE TABLE IF NOT EXISTS sys_menu_component (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  sub_code      VARCHAR(64)  NOT NULL DEFAULT 'main' COMMENT '所属系统：main=主系统，其余为 sys_subsystem.sub_code',
  component_key VARCHAR(64)  NOT NULL COMMENT '组件标识（菜单表单下拉值）',
  component_path VARCHAR(255) NOT NULL DEFAULT '' COMMENT '前端 views 下的组件相对路径，动态路由按此解析',
  label         VARCHAR(100) NOT NULL DEFAULT '' COMMENT '下拉显示名',
  sort_no       INT          NOT NULL DEFAULT 0,
  status        TINYINT(1)   NOT NULL DEFAULT 1 COMMENT '1=启用 0=停用',
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_sub_component (sub_code, component_key),
  KEY idx_sub_status (sub_code, status, sort_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='菜单组件标识注册表';

-- 2) seed 主系统标识（沿用原硬编码白名单；补 CustomerManagePage）
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, label, sort_no) VALUES
  ('main', 'WorkbenchPage',       '工作台',           10),
  ('main', 'SystemPlaceholder',   '系统占位页',       20),
  ('main', 'UserManagePage',      '用户管理',         30),
  ('main', 'RoleManagePage',      '角色管理',         40),
  ('main', 'MenuManagePage',      '菜单管理',         50),
  ('main', 'DeptManagePage',      '部门管理',         60),
  ('main', 'PostManagePage',      '岗位管理',         70),
  ('main', 'SubsystemManagePage', '子系统管理',       80),
  ('main', 'CustomerManagePage',  '客户管理',         85),
  ('main', 'DictManagePage',      '字典管理',         90),
  ('main', 'ConfigManagePage',    '参数配置',        100),
  ('main', 'NoticeManagePage',    '通知公告',        110),
  ('main', 'NoticeCenterPage',    '通知中心',        120),
  ('main', 'I18nManagePage',      '国际化管理',      130),
  ('main', 'OperationLogPage',    '操作日志',        140),
  ('main', 'LoginLogPage',        '登录日志',        150),
  ('main', 'ExceptionLogPage',    '异常日志',        160),
  ('main', 'ComponentManagePage', '组件标识管理',    170);

-- 3) seed 视频子系统标识（componentMap 中视频专属组件）
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, label, sort_no) VALUES
  ('video', 'VideoAuditPage',      '视频审核',     10),
  ('video', 'TaxonomyManagePage',  '分类标签管理', 20),
  ('video', 'VideoSiteManagePage', '站点管理',     30);

-- 4) seed 物业子系统标识（property 前端 router/dynamic.ts 按登记路径解析，无 componentMap）
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, component_path, label, sort_no) VALUES
  ('property', 'DashboardPage',         'DashboardPage.vue',         '经营看板',     10),
  ('property', 'CrudPage',              'CrudPage.vue',              '通用增删改查', 20),
  ('property', 'BillingCrudPage',       'BillingCrudPage.vue',       '收费管理',     30),
  ('property', 'OverduePage',           'OverduePage.vue',           '欠费统计',     40),
  ('property', 'ModulePlaceholderPage', 'ModulePlaceholderPage.vue', '模块占位页',   50);

-- 5) 新增「组件标识管理」菜单（挂系统管理 id=1，sort=190），以及增删改按钮。
--    用 NOT EXISTS 保证幂等；菜单编码固定 system-component。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'system-component', 1, 'MENU', '组件标识管理', '/main/system/component',
       'ComponentManagePage', 'system:component:list', 1, 0, 190, 1, ''
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component');
-- 主系统正式标识为 main（历史空串视为待迁移值）。
UPDATE sys_menu SET sub_code = 'main' WHERE menu_code = 'system-component' AND (sub_code = '' OR sub_code IS NULL);

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-component-btn-create',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-component' LIMIT 1),
       'BUTTON', '新增组件标识', 'system:component:create', 1, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component-btn-create');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-component-btn-update',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-component' LIMIT 1),
       'BUTTON', '编辑组件标识', 'system:component:update', 2, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component-btn-update');

INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, permission_code, sort_no, status)
SELECT 'system-component-btn-delete',
       (SELECT id FROM sys_menu WHERE menu_code = 'system-component' LIMIT 1),
       'BUTTON', '删除组件标识', 'system:component:delete', 3, 1
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'system-component-btn-delete');

-- 6) 让已有管理员角色可见新菜单（admin 角色按设计本就下发全量权限，这里仅补授权行保证普通管理员可见）。
--    superadmin 走 '*' 无需处理；manager 若需可见由中控角色授权页勾选。
--    有迹可查铁律：授权行落平台运营方维度(customer_id=1)，customer_id=0 旧机制已废弃。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.menu_code IN (
    'system-component', 'system-component-btn-create',
    'system-component-btn-update', 'system-component-btn-delete'
  )
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 7) 主系统标识统一：存量库空串菜单/组件幂等迁移为 main。
UPDATE sys_menu SET sub_code = 'main' WHERE sub_code = '' OR sub_code IS NULL;
UPDATE sys_menu_component SET sub_code = 'main' WHERE sub_code = '' OR sub_code IS NULL;

-- 8) 组件路径登记：新增页面只需在「组件标识管理」页选择 views 下的 .vue 文件，
--    动态路由按登记路径自动解析，不再手改 dynamic.ts。存量标识一次性补齐路径。
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, label, component_path, sort_no)
VALUES
  ('main', 'customer-list',         '客户管理',       'system/CustomerManagePage.vue', 175),
  ('main', 'customer-subscription', '子系统订阅',     'system/CustomerManagePage.vue', 176),
  ('main', 'customer-auth',         '跨系统权限配置', 'system/CustomerManagePage.vue', 177);

UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'WorkbenchPage'       THEN 'workbench/WorkbenchPage.vue'
  WHEN 'SystemPlaceholder'   THEN 'system/SystemPlaceholder.vue'
  WHEN 'UserManagePage'      THEN 'system/UserManagePage.vue'
  WHEN 'RoleManagePage'      THEN 'system/RoleManagePage.vue'
  WHEN 'MenuManagePage'      THEN 'system/MenuManagePage.vue'
  WHEN 'ComponentManagePage' THEN 'system/ComponentManagePage.vue'
  WHEN 'DeptManagePage'      THEN 'system/DeptManagePage.vue'
  WHEN 'PostManagePage'      THEN 'system/PostManagePage.vue'
  WHEN 'SubsystemManagePage' THEN 'system/SubsystemManagePage.vue'
  WHEN 'CustomerManagePage'  THEN 'system/CustomerManagePage.vue'
  WHEN 'DictManagePage'      THEN 'system/DictManagePage.vue'
  WHEN 'ConfigManagePage'    THEN 'system/ConfigManagePage.vue'
  WHEN 'NoticeManagePage'    THEN 'system/NoticeManagePage.vue'
  WHEN 'NoticeCenterPage'    THEN 'system/NoticeCenterPage.vue'
  WHEN 'I18nManagePage'      THEN 'system/I18nManagePage.vue'
  WHEN 'OperationLogPage'    THEN 'system/OperationLogPage.vue'
  WHEN 'LoginLogPage'        THEN 'system/LoginLogPage.vue'
  WHEN 'ExceptionLogPage'    THEN 'system/ExceptionLogPage.vue'
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'main';

UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'DashboardPage'         THEN 'DashboardPage.vue'
  WHEN 'CrudPage'              THEN 'CrudPage.vue'
  WHEN 'BillingCrudPage'       THEN 'BillingCrudPage.vue'
  WHEN 'OverduePage'           THEN 'OverduePage.vue'
  WHEN 'ModulePlaceholderPage' THEN 'ModulePlaceholderPage.vue'
END
WHERE component_path = '' AND sub_code = 'property';

UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'video';

-- 9) 递增权限缓存版本，触发前端菜单/权限刷新。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
SELECT CONCAT('permission_version=', config_value) AS result FROM sys_config WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [5/22] SOURCE: sql/common/schema_component_path.sql
-- ------------------------------------------------------------------------
-- 组件标识注册表：新增 component_path（前滚，幂等）
-- 作用：把「组件标识」升级为「标识 -> 前端 views 下 .vue 路径」的登记表，
--       平台动态路由按登记路径自动解析，不再需要手改 dynamic.ts。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_component_path.sql
-- 回滚：backend/sql/common/rollback_component_path.sql
--
-- 顺序说明：本脚本不依赖 schema_main_code.sql。主系统标识统一为 'main'
--       （唯一真源 backend/core/subsystem_code.py），此处一律用 'main'；
--       存量库若仍是历史值，由 schema_main_code.sql 归一后再跑本脚本。

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'component_path'
);
SET @ddl = IF(@has_col = 0,
  'ALTER TABLE sys_menu_component ADD COLUMN component_path VARCHAR(255) NOT NULL DEFAULT '''' COMMENT ''views 下的组件相对路径'' AFTER component_key',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 主系统既有标识：登记对应前端文件（已有自定义路径的不覆盖）。
UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'WorkbenchPage'       THEN 'workbench/WorkbenchPage.vue'
  WHEN 'SystemPlaceholder'   THEN 'system/SystemPlaceholder.vue'
  WHEN 'UserManagePage'      THEN 'system/UserManagePage.vue'
  WHEN 'RoleManagePage'      THEN 'system/RoleManagePage.vue'
  WHEN 'MenuManagePage'      THEN 'system/MenuManagePage.vue'
  WHEN 'ComponentManagePage' THEN 'system/ComponentManagePage.vue'
  WHEN 'DeptManagePage'      THEN 'system/DeptManagePage.vue'
  WHEN 'PostManagePage'      THEN 'system/PostManagePage.vue'
  WHEN 'SubsystemManagePage' THEN 'system/SubsystemManagePage.vue'
  WHEN 'CustomerManagePage'  THEN 'system/CustomerManagePage.vue'
  WHEN 'DictManagePage'      THEN 'system/DictManagePage.vue'
  WHEN 'ConfigManagePage'    THEN 'system/ConfigManagePage.vue'
  WHEN 'NoticeManagePage'    THEN 'system/NoticeManagePage.vue'
  WHEN 'NoticeCenterPage'    THEN 'system/NoticeCenterPage.vue'
  WHEN 'I18nManagePage'      THEN 'system/I18nManagePage.vue'
  WHEN 'OperationLogPage'    THEN 'system/OperationLogPage.vue'
  WHEN 'LoginLogPage'        THEN 'system/LoginLogPage.vue'
  WHEN 'ExceptionLogPage'    THEN 'system/ExceptionLogPage.vue'
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'main';

-- 三个客户菜单原先 component_key 留空、靠 dynamic.ts 硬编码别名兜底；
-- 现在登记为正式的组件标识，彻底移除前端别名表。
INSERT IGNORE INTO sys_menu_component
  (sub_code, component_key, label, component_path, sort_no)
VALUES
  ('main', 'customer-list',         '客户管理',     'system/CustomerManagePage.vue', 175),
  ('main', 'customer-subscription', '子系统订阅',   'system/CustomerManagePage.vue', 176),
  ('main', 'customer-auth',         '跨系统权限配置', 'system/CustomerManagePage.vue', 177);

-- 物业前端组件（尚未切到登记驱动，先把路径登记完整，后续切换零改库）。
UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'DashboardPage'         THEN 'DashboardPage.vue'
  WHEN 'CrudPage'              THEN 'CrudPage.vue'
  WHEN 'BillingCrudPage'       THEN 'BillingCrudPage.vue'
  WHEN 'OverduePage'           THEN 'OverduePage.vue'
  WHEN 'ModulePlaceholderPage' THEN 'ModulePlaceholderPage.vue'
END
WHERE component_path = '' AND sub_code = 'property';

-- 视频运营管理虽 sub_code=video，但页面就是中控 system 目录下的三个组件。
UPDATE sys_menu_component
SET component_path = CASE component_key
  WHEN 'VideoAuditPage'      THEN 'system/VideoAuditPage.vue'
  WHEN 'TaxonomyManagePage'  THEN 'system/TaxonomyManagePage.vue'
  WHEN 'VideoSiteManagePage' THEN 'system/VideoSiteManagePage.vue'
END
WHERE component_path = '' AND sub_code = 'video';

-- 版本号递增，令菜单/权限缓存立即失效，前端下次同步动态路由时带上新路径。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');

-- ------------------------------------------------------------------------
-- [6/22] SOURCE: sql/common/schema_component_path_type.sql
-- ------------------------------------------------------------------------
-- 组件路径按目录 / 页面分类：sys_menu_component 增加 path_type。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/schema_component_path_type.sql
--
-- 约定：
-- 1. path_type = DIR 表示「目录」，component_path 是 views 下的目录相对路径（如 system/）。
-- 2. path_type = MENU 表示「页面」，component_path 是 views 下的 .vue 相对路径（如 system/UserManagePage.vue）。
-- 3. 菜单管理页按菜单类型过滤组件标识：DIR 只能选目录标识，MENU 只能选页面标识。
-- 4. 动态路由保持平铺，DIR 仍由首个可见 MENU 承载，不受本字段影响。

-- 1) 幂等加列
SET @col_cpt = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu_component' AND COLUMN_NAME = 'path_type');
SET @sql_cpt = IF(@col_cpt = 0,
  'ALTER TABLE sys_menu_component ADD COLUMN path_type VARCHAR(10) NOT NULL DEFAULT ''MENU'' COMMENT ''路径类型：DIR=目录，MENU=页面'' AFTER component_path',
  'SELECT 1');
PREPARE stmt_cpt FROM @sql_cpt;
EXECUTE stmt_cpt;
DEALLOCATE PREPARE stmt_cpt;

-- 2) 存量回填：登记路径均为 .vue 文件，归类为 MENU
UPDATE sys_menu_component SET path_type = 'MENU'
 WHERE path_type IS NULL OR path_type = ''
    OR (component_path LIKE '%.vue' AND path_type <> 'MENU');
UPDATE sys_menu_component SET path_type = 'DIR'
 WHERE component_path <> '' AND component_path NOT LIKE '%.vue' AND path_type <> 'DIR';

-- 3) 按系统 + 类型过滤的索引
SET @idx_cpt = (SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu_component' AND INDEX_NAME = 'idx_component_scope_type');
SET @sql_cpt_idx = IF(@idx_cpt = 0,
  'ALTER TABLE sys_menu_component ADD KEY idx_component_scope_type (sub_code, path_type, status)',
  'SELECT 1');
PREPARE stmt_cpt_idx FROM @sql_cpt_idx;
EXECUTE stmt_cpt_idx;
DEALLOCATE PREPARE stmt_cpt_idx;

-- 4) 字段影响接口返回，递增版本号让前端缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [7/22] SOURCE: sql/common/schema_menu_home.sql
-- ------------------------------------------------------------------------
-- 菜单主页配置：sys_menu 增加 is_home，按系统唯一；菜单管理页「设为主页」写入。
-- 幂等；可重复执行。执行：mysql -u<user> -p<db> < backend/sql/common/schema_menu_home.sql
--
-- 约定：每个 sub_code 只允许一条 is_home=1。前端侧栏优先使用菜单接口下发的
-- homeCode 置顶主页；未配置时回退到各系统内置编码（workbench / property-dashboard /
-- school-dashboard），保证历史库与全新安装行为一致。

-- 1) 幂等加列
SET @col_home = (SELECT COUNT(*) FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu' AND COLUMN_NAME = 'is_home');
SET @sql_home = IF(@col_home = 0,
  'ALTER TABLE sys_menu ADD COLUMN is_home TINYINT(1) NOT NULL DEFAULT 0 COMMENT ''1=该系统主页,侧栏置顶''',
  'SELECT 1');
PREPARE stmt_home FROM @sql_home;
EXECUTE stmt_home;
DEALLOCATE PREPARE stmt_home;

-- 2) 初始化各系统主页：仅当该系统尚无主页时设置，避免覆盖用户已配置的主页。
UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'workbench' AND sub_code = 'main'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'main' AND is_home = 1) x);

UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'property-dashboard' AND sub_code = 'property'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'property' AND is_home = 1) x);

UPDATE sys_menu SET is_home = 1
 WHERE menu_code = 'school-dashboard' AND sub_code = 'school'
   AND NOT EXISTS (SELECT 1 FROM (SELECT 1 FROM sys_menu WHERE sub_code = 'school' AND is_home = 1) x);

-- 3) 缓存失效：菜单树按 permission_version 缓存，切换主页后需立即生效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [8/22] SOURCE: sql/common/schema_notice_scope.sql
-- ------------------------------------------------------------------------
-- 通知公告按客户 / 系统隔离：sys_notice 增加 customer_id、sub_code。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/schema_notice_scope.sql
--
-- 归属约定：
-- 1. customer_id 为公告归属客户，创建时取当前用户的客户归属；客户管理员只能读改本客户公告。
-- 2. sub_code 为公告归属系统（main / property / school / video），由 API 挂载前缀推导；
--    主系统管理页创建的公告记 main。
-- 3. 平台超管（customer_id=1 且持 admin 角色）按现有权限模型豁免隔离，可读写全部公告；
--    按钮级授权对超管仍不生效，此项保持不变。
-- 4. 存量公告均为平台方历史数据，回填 customer_id=1、sub_code=main。

-- 1) 幂等加列
SET @col_notice_customer = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND COLUMN_NAME = 'customer_id');
SET @sql_notice_customer = IF(@col_notice_customer = 0,
  'ALTER TABLE sys_notice ADD COLUMN customer_id INT UNSIGNED NOT NULL DEFAULT 1 COMMENT ''归属客户：sys_customer.id，1=平台运营方'' AFTER publisher_id',
  'SELECT 1');
PREPARE stmt_notice_customer FROM @sql_notice_customer;
EXECUTE stmt_notice_customer;
DEALLOCATE PREPARE stmt_notice_customer;

SET @col_notice_sub = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND COLUMN_NAME = 'sub_code');
SET @sql_notice_sub = IF(@col_notice_sub = 0,
  'ALTER TABLE sys_notice ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT ''main'' COMMENT ''归属子系统：main/video/property/school'' AFTER customer_id',
  'SELECT 1');
PREPARE stmt_notice_sub FROM @sql_notice_sub;
EXECUTE stmt_notice_sub;
DEALLOCATE PREPARE stmt_notice_sub;

-- 2) 存量回填：历史公告归平台运营方 + 主系统
UPDATE sys_notice SET customer_id = 1 WHERE customer_id IS NULL OR customer_id = 0;
UPDATE sys_notice SET sub_code = 'main' WHERE sub_code IS NULL OR sub_code = '';

-- 3) 隔离查询索引
SET @idx_notice_scope = (SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND INDEX_NAME = 'idx_notice_scope');
SET @sql_notice_idx = IF(@idx_notice_scope = 0,
  'ALTER TABLE sys_notice ADD KEY idx_notice_scope (customer_id, sub_code, status, publish_at)',
  'SELECT 1');
PREPARE stmt_notice_idx FROM @sql_notice_idx;
EXECUTE stmt_notice_idx;
DEALLOCATE PREPARE stmt_notice_idx;

-- 4) 授权种子对齐：manager 在原注释中标注「不含删除与撤回」，但开发库实际已授。
--    这里把两者统一为「可管理公告」口径，按角色已有的每个 customer_id 维度补齐，
--    与 core/rbac.py 的 rm.customer_id 过滤保持一致；INSERT IGNORE 保证幂等。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, scope.customer_id, m.id
  FROM sys_role r
  JOIN (SELECT DISTINCT customer_id FROM sys_role_menu
         WHERE role_id IN (SELECT id FROM sys_role WHERE role_code = 'manager')) scope
  JOIN sys_menu m ON m.menu_code IN ('system-notice-withdraw', 'system-notice-delete')
 WHERE r.role_code = 'manager';

-- 5) 公告归属字段影响接口返回，但权限码未变；仍递增版本号以便前端缓存失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [9/22] SOURCE: sql/common/schema_audit_switch.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [10/22] SOURCE: sql/common/schema_customer_zero_traceable.sql
-- ------------------------------------------------------------------------
-- 有迹可查铁律收尾迁移：全库消除 customer_id=0。
-- 幂等，可重复执行。回滚：rollback_customer_zero_traceable.sql
--
-- 背景（2026-12-08）：平台模板 customer_id=0 归属已废弃（schema_customer.sql 尾段），
-- 平台运营方统一为 sys_customer.id=1。本迁移处理最后两类残留：
--   1) 审计日志表：主体未知（未登录 / 账号不存在）事件此前以 customer_id=0 落库，
--      改为 NULL——0 不是合法客户 ID；主体靠 account_snapshot / operator_snapshot + IP 追溯。
--   2) 核心归属表安全网：users / sys_dept / sys_role 存量 0 或 NULL 一律归平台运营方(1)。
-- 校验工具：backend/scripts/scan_customer_zero.py（只读扫描，全库应零异常）。

-- ==================== 1. 三张审计日志表：customer_id 允许 NULL ====================
SET @ddl = (SELECT IF(
  COUNT(*) = 0,
  'ALTER TABLE sys_login_log MODIFY customer_id INT UNSIGNED NULL COMMENT ''登录账号所属客户 ID；账号不存在（主体未知）为 NULL''',
  'SELECT ''sys_login_log.customer_id 已允许 NULL，跳过'' AS msg')
  FROM information_schema.COLUMNS
  WHERE table_schema = DATABASE() AND table_name = 'sys_login_log'
    AND column_name = 'customer_id' AND is_nullable = 'NO');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = (SELECT IF(
  COUNT(*) = 0,
  'ALTER TABLE sys_operate_log MODIFY customer_id INT UNSIGNED NULL COMMENT ''操作人所属客户 ID；未登录（主体未知）为 NULL''',
  'SELECT ''sys_operate_log.customer_id 已允许 NULL，跳过'' AS msg')
  FROM information_schema.COLUMNS
  WHERE table_schema = DATABASE() AND table_name = 'sys_operate_log'
    AND column_name = 'customer_id' AND is_nullable = 'NO');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = (SELECT IF(
  COUNT(*) = 0,
  'ALTER TABLE sys_exception_log MODIFY customer_id INT UNSIGNED NULL COMMENT ''触发账号所属客户 ID；未登录（主体未知）为 NULL''',
  'SELECT ''sys_exception_log.customer_id 已允许 NULL，跳过'' AS msg')
  FROM information_schema.COLUMNS
  WHERE table_schema = DATABASE() AND table_name = 'sys_exception_log'
    AND column_name = 'customer_id' AND is_nullable = 'NO');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 存量 0 归属的日志行：主体未知语义归位为 NULL（不改写 account_snapshot 等追溯信息）。
UPDATE sys_login_log    SET customer_id = NULL WHERE customer_id = 0;
UPDATE sys_operate_log  SET customer_id = NULL WHERE customer_id = 0;
UPDATE sys_exception_log SET customer_id = NULL WHERE customer_id = 0;

-- ==================== 2. 核心归属表安全网：0/NULL 一律归平台运营方 ====================
UPDATE users               SET customer_id = 1 WHERE customer_id = 0 OR customer_id IS NULL;
UPDATE sys_dept            SET customer_id = 1 WHERE customer_id = 0 OR customer_id IS NULL;
UPDATE sys_role            SET customer_id = 1 WHERE customer_id = 0 OR customer_id IS NULL;

-- ==================== 3. 缓存失效（角色归属可能变化） ====================
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

-- ------------------------------------------------------------------------
-- [11/22] SOURCE: sql/common/schema_main_code.sql
-- ------------------------------------------------------------------------
-- 主系统标识与 URL 前缀统一为 main
-- 背景：主系统标识历经 console → mainsystem → main，历史库同时存在三种值；
--       URL 前缀 /console 与前端路由 /console 绑定，一并改为 /main。
-- 本脚本幂等，可重复执行。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_main_code.sql
-- 回滚：backend/sql/common/rollback_main_code.sql

-- 1) 菜单：系统标识归一（空串 / console / mainsystem → main）
UPDATE sys_menu SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');

-- 2) 菜单：路由前缀 /console → /main（含视频运营管理菜单，它们属主系统控制台）
UPDATE sys_menu SET route_path = CONCAT('/main', SUBSTRING(route_path, 9))
WHERE route_path LIKE '/console%';

-- 3) 组件标识注册表的系统标识同步
UPDATE sys_menu_component SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');

-- 4) 审计日志：一次性归一历史 sub_code，保证迁移后按 main 过滤仍可查到旧日志。
--    日志业务上只增不改；此处仅做标识字段归一，不触碰任何业务内容。
UPDATE sys_operate_log SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');
UPDATE sys_login_log SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');
UPDATE sys_exception_log SET sub_code = 'main'
WHERE sub_code IS NULL OR sub_code IN ('', 'console', 'mainsystem');

-- 5) 客户订阅表不登记主系统（主系统豁免订阅），历史 console 订阅行已在
--    schema_remove_console_subsystem.sql 清理；此处兜底清理，幂等。
DELETE FROM sys_customer_subsystem WHERE sub_code IN ('console', 'mainsystem', 'main');

-- 6) 校验：应无残留
-- SELECT sub_code, COUNT(*) FROM sys_menu GROUP BY sub_code;
-- SELECT sub_code, COUNT(*) FROM sys_menu_component GROUP BY sub_code;
-- SELECT COUNT(*) FROM sys_menu WHERE route_path LIKE '/console%';

-- ------------------------------------------------------------------------
-- [12/22] SOURCE: sql/common/schema_remove_console_subsystem.sql
-- ------------------------------------------------------------------------
-- 主系统与子系统注册表解耦：删除 sys_subsystem 中的 console 占位记录。
-- 幂等，可重复执行。执行：mysql -u<user> -p<db> < backend/sql/common/schema_remove_console_subsystem.sql
-- 回滚：backend/sql/common/rollback_remove_console_subsystem.sql

-- 1) 先把 console 记录上的验证码题型迁到 sys_config；
--    已存在 captcha_type 时保留现值与 remark 之外的字段，不覆盖管理员更新过的配置。
INSERT INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
SELECT 'captcha_type', captcha_type, '登录与验证', 'string', 1,
       '主系统（管理控制台）登录验证码题型；子系统题型在 sys_subsystem.captcha_type'
  FROM sys_subsystem
 WHERE sub_code = 'console'
ON DUPLICATE KEY UPDATE remark = VALUES(remark);

-- 历史库没有 console 记录时补一条默认值，保证 captcha_config 始终有配置源。
INSERT IGNORE INTO sys_config (config_key, config_value, config_group, value_type, cache_flag, remark)
VALUES ('captcha_type', 'clickWord', '登录与验证', 'string', 1,
        '主系统（管理控制台）登录验证码题型；子系统题型在 sys_subsystem.captcha_type');

-- 2) 主系统是平台底座，不参与子系统订阅与切换注册。
DELETE FROM sys_customer_subsystem WHERE sub_code = 'console';
DELETE FROM sys_subsystem WHERE sub_code = 'console';

-- 3) 让菜单/权限、参数缓存同时失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

SELECT config_key, config_value FROM sys_config
 WHERE config_key IN ('captcha_type', 'permission_version', 'config_version')
 ORDER BY config_key;
SELECT sub_code, sub_name FROM sys_subsystem ORDER BY sort_no, id;

-- ------------------------------------------------------------------------
-- [13/22] SOURCE: sql/common/schema_subsystem_admin.sql
-- ------------------------------------------------------------------------
-- 子系统自有「菜单 / 角色 / 用户」管理：菜单由主系统建立，子系统管理员只做分配。
-- 角色增加 sub_code 归属，使子系统可自建/编辑本系统角色；账号仍由主系统统一维护。
-- 幂等；可重复执行。执行：mysql -u<user> -p<db> < backend/sql/common/schema_subsystem_admin.sql
--
-- 职责边界（2026-12-10 整合）：本脚本只负责 property 侧管理菜单（物业前端
-- 实际存在 Subsystem*Page 共用组件）。校务侧管理页面（账号/角色）由
-- schema_school_system_admin.sql + school/seed_def.py 以专属编码
-- school-system-account/-role 统一种子（校务前端无 Subsystem*Page 组件，
-- 历史上在此种下的 school-system-menu/-user 菜单与共用组件注册均为死代码，
-- 已废除并纳入 §4.1 存量清理）。

-- 1) sys_role.sub_code：角色归属子系统。存量角色归 main，主系统角色管理只显示 main。
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'sub_code');
SET @sql = IF(@col = 0,
  'ALTER TABLE sys_role ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT ''main'' COMMENT ''角色归属系统：main/property/school'' AFTER customer_id',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE sys_role SET sub_code = 'main' WHERE sub_code IS NULL OR sub_code = '';

-- 2) 组件标识：物业侧共用页面组件（页面按 sub_code 读取各自 API）。
--    校务侧不注册共用组件：校务前端无 Subsystem*Page 文件，
--    校务管理页组件（SchoolAccountManage/SchoolRoleManage）由
--    schema_school_system_admin.sql §4 与 school/seed_def.py 注册。
INSERT IGNORE INTO sys_menu_component (sub_code, component_key, component_path, label, sort_no) VALUES
  ('property', 'SubsystemMenuManagePage',  'system/SubsystemMenuManagePage.vue',  '菜单管理', 60),
  ('property', 'SubsystemRoleManagePage',  'system/SubsystemRoleManagePage.vue',  '角色管理', 70),
  ('property', 'SubsystemUserManagePage',  'system/SubsystemUserManagePage.vue',  '用户管理', 80);

-- 3) 物业：系统管理目录 + 三个菜单。component_key 指向组件注册表。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system', COALESCE((SELECT id FROM sys_menu WHERE menu_code = 'property-root'), 0),
       'DIR', '系统管理', '', '', '', 0, 0, 618, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-menu', (SELECT id FROM sys_menu WHERE menu_code = 'property-system'),
       'MENU', '菜单管理', '/property/system/menus', 'SubsystemMenuManagePage',
       'property:system:menu:list', 0, 0, 619, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-menu');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role', (SELECT id FROM sys_menu WHERE menu_code = 'property-system'),
       'MENU', '角色管理', '/property/system/roles', 'SubsystemRoleManagePage',
       'property:system:role:list', 0, 0, 620, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role');
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user', (SELECT id FROM sys_menu WHERE menu_code = 'property-system'),
       'MENU', '用户管理', '/property/system/users', 'SubsystemUserManagePage',
       'property:system:user:list', 0, 0, 621, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user');

-- 4) 校务：仅建「平台治理」目录。管理页面（school-system-account/-role）
--    与按钮种子统一由 schema_school_system_admin.sql §2/§3 建立
--    （其父菜单子查询指向本步建立的 school-system 目录）。
INSERT INTO sys_menu
  (menu_code, parent_id, menu_type, title, route_path, component_key, permission_code,
   visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'school-system', 0, 'DIR', '系统管理', '', '', '', 0, 0, 790, 1, 'school'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'school-system');

-- 4.1) 存量清理：早期版本在此种下的校务菜单/按钮/组件注册已全部废弃——
--      school-system-menu（菜单授权单页已下线）、school-system-user
--      （被 school-system-account 取代，权限码 school:system:user:* 已无后端校验）、
--      school 侧 Subsystem*Page 组件注册（校务前端无对应组件文件）。
DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE sub_code = 'school' AND (
    menu_code LIKE 'school-system-menu%'
    OR menu_code LIKE 'school-system-user%'));
DELETE FROM sys_menu WHERE sub_code = 'school' AND (
  menu_code LIKE 'school-system-menu%'
  OR menu_code LIKE 'school-system-user%');
DELETE FROM sys_menu_component
 WHERE sub_code = 'school'
   AND component_key IN ('SubsystemMenuManagePage', 'SubsystemRoleManagePage', 'SubsystemUserManagePage');

-- 5) 按钮权限码：物业侧（菜单分配 / 角色增删改 / 用户分配角色）。
--    校务侧按钮种子统一由 schema_school_system_admin.sql §3 提供（§5 历史上的
--    school-system-menu-assign / school-system-role-* / school-system-user-assign
--    已随 §4.1 一并废除，其权限码由校务脚本按后端实际校验码重建）。
--    挂在对应 MENU 下。
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-menu-assign', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-menu'),
       'BUTTON', '分配菜单', '', 'property:system:menu:assign', 0, 0, 1, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-menu-assign');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-create', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '新增角色', '', 'property:system:role:create', 0, 0, 1, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-create');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-update', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '编辑角色', '', 'property:system:role:update', 0, 0, 2, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-update');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-delete', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '删除角色', '', 'property:system:role:delete', 0, 0, 3, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-delete');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-role-assign', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-role'),
       'BUTTON', '分配菜单', '', 'property:system:role:assign', 0, 0, 4, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-role-assign');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-assign', (SELECT id FROM sys_menu WHERE menu_code = 'property-system-user'),
       'BUTTON', '分配角色', '', 'property:system:user:assign', 0, 0, 1, 1, 'property'
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-assign');

-- 6) admin 角色补授权：平台方 admin（customer_id=1）已享受全量码，这里给按角色授权的
--    客户方 admin 也补上，保证子系统管理员进入三个页面后按钮可用。
--    有迹可查铁律：授权行落平台运营方维度(customer_id=1)，customer_id=0 旧机制已废弃。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT 1, r.id, m.id
  FROM sys_role r
  JOIN sys_menu m ON m.sub_code IN ('property', 'school')
                 AND (m.menu_code IN ('property-system', 'property-system-menu', 'property-system-role',
                                      'property-system-user', 'school-system')
                      OR m.permission_code LIKE 'property:system:%'
                      OR m.permission_code LIKE 'school:system:%')
 WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 7) 触发权限缓存刷新。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [14/22] SOURCE: sql/common/schema_subsystem_admin_v2.sql
-- ------------------------------------------------------------------------
-- 子系统管理优化 v2：区分「主系统创建的管理账号」与「子系统自建用户」；菜单页支持管理员分配权限。
-- 幂等，可重复执行。回滚：rollback_subsystem_admin_v2.sql

-- 1) users 增加账号归属字段。
--    sub_code: 账号归属系统，main=主系统管理账号，property/school=子系统自建用户。
--    is_subsystem_admin: 1=主系统创建并分配的子系统管理账号（子系统侧只读，不可删改）。
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'sub_code');
SET @sql = IF(@col = 0,
  'ALTER TABLE users ADD COLUMN sub_code VARCHAR(64) NOT NULL DEFAULT ''main'' COMMENT ''账号归属系统'' AFTER customer_id',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'is_subsystem_admin');
SET @sql = IF(@col = 0,
  'ALTER TABLE users ADD COLUMN is_subsystem_admin TINYINT NOT NULL DEFAULT 0 COMMENT ''1=主系统创建分配的子系统管理账号'' AFTER sub_code',
  'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE users SET sub_code = 'main' WHERE sub_code IS NULL OR sub_code = '';

-- 2) 内置子系统管理角色（平台模板，主系统分配用）。拥有本系统全部菜单与按钮权限。
--    有迹可查铁律：模板角色归属平台运营方(customer_id=1)，禁止 customer_id=0。
INSERT INTO sys_role (customer_id, sub_code, role_code, role_name, data_scope, sort_no, status, built_in, remark)
SELECT 1, 'property', 'property-admin', '物业管理账号', 'ALL', 5, 1, 1, '主系统创建分配，子系统内只读'
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE sub_code = 'property' AND role_code = 'property-admin');
INSERT INTO sys_role (customer_id, sub_code, role_code, role_name, data_scope, sort_no, status, built_in, remark)
SELECT 1, 'school', 'school-admin', '校务管理账号', 'ALL', 5, 1, 1, '主系统创建分配，子系统内只读'
WHERE NOT EXISTS (SELECT 1 FROM sys_role WHERE sub_code = 'school' AND role_code = 'school-admin');

-- 3) 用户 CRUD 按钮权限码。
--    幂等写法：父菜单用 FROM sys_menu p 取，父菜单不存在时该 INSERT 天然跳过，
--    不会因 parent_id 为 NULL 触发 IntegrityError(1048) 中断整个脚本。
--    （历史故障：school 段引用了已废弃的 school-system-user 菜单，
--      而 sys_menu.parent_id 为 NOT NULL，导致脚本在此报错中断、
--      property-admin 角色与其授权从未落库。）
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-create', p.id, 'BUTTON', '新增用户', '', 'property:system:user:create', 0, 0, 2, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-create');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-update', p.id, 'BUTTON', '编辑用户', '', 'property:system:user:update', 0, 0, 3, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-update');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-delete', p.id, 'BUTTON', '删除用户', '', 'property:system:user:delete', 0, 0, 4, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-delete');
INSERT INTO sys_menu (menu_code, parent_id, menu_type, title, route_path, permission_code,
                      visible_flag, cache_flag, sort_no, status, sub_code)
SELECT 'property-system-user-reset-pwd', p.id, 'BUTTON', '重置密码', '', 'property:system:user:reset-pwd', 0, 0, 5, 1, 'property'
FROM sys_menu p
WHERE p.menu_code = 'property-system-user' AND p.sub_code = 'property'
  AND NOT EXISTS (SELECT 1 FROM sys_menu WHERE menu_code = 'property-system-user-reset-pwd');

-- 3.1) 存量库清理：早期 v2 曾种下 school-system-user-* 按钮行（父菜单已被
--      school-system-account 取代，权限码 school:system:user:* 已无后端校验）。
--      属于死数据，且会出现在角色管理「分配菜单」树中误导授权，统一清除。
--      校务侧现行按钮种子（school-system-account-*，权限码 school:system:account:*）
--      移至 schema_school_system_admin.sql §3（装机顺序在本脚本之后，
--      父菜单 school-system-account 由该脚本建立，放这里首轮会因父菜单缺失被跳过）。
DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu
   WHERE menu_code IN ('school-system-user-create','school-system-user-update',
                       'school-system-user-delete','school-system-user-reset-pwd'));
DELETE FROM sys_menu
 WHERE menu_code IN ('school-system-user-create','school-system-user-update',
                     'school-system-user-delete','school-system-user-reset-pwd');

-- 4) 内置管理角色授权：本系统全部菜单/按钮（含新增的 CRUD 权限码）。
--    内核 _load_permissions 按 rm.customer_id 过滤，因此模板角色的授权需按客户维度落库：
--    平台运营方(customer_id=1)维度 + 已订阅本系统且已启用该角色的客户维度各自复制一份；
--    customer_id=0 的「全量」旧机制已废弃（平台 admin 由 rbac 内核分支直接放行）。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m ON m.sub_code = r.sub_code AND m.status = 1
WHERE r.role_code IN ('property-admin', 'school-admin') AND r.customer_id = 1;

-- 5) 客户启用模板管理角色，保证主系统分配时可通过 sys_customer_role 校验。
--    仅对「已订阅本系统」的客户登记，避免把 property-admin / school-admin
--    授予未订阅对应子系统的客户（与 schema_school_system_admin.sql §5.3 同口径）。
INSERT IGNORE INTO sys_customer_role (customer_id, role_id, role_kind, data_scope, sort_no, enabled_flag)
SELECT c.id, r.id, 'template', 'ALL', 5, 1
  FROM sys_customer c
  JOIN sys_role r ON r.role_code IN ('property-admin', 'school-admin') AND r.customer_id = 1
  JOIN sys_customer_subsystem cs ON cs.customer_id = c.id AND cs.sub_code = r.sub_code
   AND cs.enabled_flag = 1 AND (cs.expires_at IS NULL OR cs.expires_at > NOW())
 WHERE c.status = 1;

-- 4.1) 客户维度授权（依赖 §5 已建立的 sys_customer_role 登记）。
--      顺序要求：必须排在 §5 之后，否则首轮执行时该步查不到客户登记而不落库。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, cr.customer_id, m.id
  FROM sys_role r
  JOIN sys_customer_role cr ON cr.role_id = r.id AND cr.enabled_flag = 1
  JOIN sys_menu m ON m.sub_code = r.sub_code AND m.status = 1
 WHERE r.role_code IN ('property-admin', 'school-admin') AND r.customer_id = 1;

-- 6) admin 模板角色也补上新按钮，平台超管按角色授权时可用。
INSERT IGNORE INTO sys_role_menu (role_id, customer_id, menu_id)
SELECT r.id, 1, m.id FROM sys_role r JOIN sys_menu m
  ON m.sub_code IN ('property', 'school') AND (m.permission_code LIKE 'property:system:%' OR m.permission_code LIKE 'school:system:%')
WHERE r.role_code = 'admin' AND r.customer_id = 1;

-- 7) 缓存失效。
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [15/22] SOURCE: sql/common/schema_role_created_scope.sql
-- ------------------------------------------------------------------------
-- =============================================================================
-- schema_role_created_scope.sql
-- 作用：sys_role 增加创建来源字段 created_scope——
--       'main' = 主系统建立（主系统可见可管）；
--       子系统编码（如 'school'/'property'）= 子系统管理员在其系统内自建，
--       属子系统隐私数据，主系统一律不下发、不可经主系统 CRUD。
--       ⚖️ 子系统隐私红线（2026-12-09 定）：主系统建立子系统管理员并分配；
--       子系统管理员自建的角色/用户等属子系统隐私，主系统不可见。
-- 幂等性：information_schema 判列 + PREPARE/EXECUTE，可重复执行；
--         回填仅命中存量行（customer_id<>1 且 sub_code 非空），语义幂等。
-- 依赖：sys_role 表存在（video/schema.sql 基线）。
-- 回滚：rollback_role_created_scope.sql。
-- 校验：SHOW COLUMNS FROM sys_role LIKE 'created_scope';
--       SELECT created_scope, COUNT(*) FROM sys_role GROUP BY created_scope;
-- =============================================================================
USE video_manager;

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'created_scope'
);
SET @ddl = IF(@has_col = 0,
  "ALTER TABLE sys_role ADD COLUMN created_scope VARCHAR(20) NOT NULL DEFAULT 'main' "
  "COMMENT '创建来源：main=主系统建立；子系统编码=该子系统管理员自建（子系统隐私，主系统不下发）' AFTER sub_code",
  "SELECT 1");
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 存量回填：真实客户 + 子系统归属的存量角色按子系统自建处理（主系统隔离）；
-- 平台模板与主系统角色（customer_id=1 或 main 归属）保持默认 'main'。
UPDATE sys_role
SET created_scope = COALESCE(NULLIF(sub_code, ''), 'main')
WHERE customer_id <> 1 AND COALESCE(NULLIF(sub_code, ''), 'main') <> 'main';

-- ------------------------------------------------------------------------
-- [16/22] SOURCE: sql/common/schema_user_preferences.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- schema_user_preferences.sql (A 类·装机基线)
-- 用户级偏好持久化：sys_user_profile.preferences（JSON 文本）
-- 用途：工作台组件布局等按账号保存的前端偏好；NULL = 未自定义（走默认布局）
-- 幂等：information_schema 判列 + PREPARE，重复执行安全
-- 回滚：rollback_user_preferences.sql
-- =====================================================================
USE video_manager;

-- 1. sys_user_profile 增加 preferences 列（TEXT，NULL 允许未自定义）
SET @col_exists = (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'sys_user_profile'
    AND column_name = 'preferences'
);
SET @ddl = IF(
  @col_exists = 0,
  'ALTER TABLE sys_user_profile ADD COLUMN preferences TEXT NULL COMMENT ''用户级偏好 JSON（工作台组件布局等），NULL=未自定义'' AFTER force_pwd_flag',
  'SELECT 1'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. 验证
SELECT column_name, column_type, is_nullable
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'sys_user_profile'
  AND column_name = 'preferences';

-- ------------------------------------------------------------------------
-- [17/22] SOURCE: sql/common/schema_orphan_menu_cleanup.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [18/22] SOURCE: sql/common/schema_option_file.sql
-- ------------------------------------------------------------------------
-- =============================================================================
-- schema_option_file.sql
-- 作用：tvue crud 页面 option 配置文件存储表 sys_option_file——
--       支撑组件 optionFileBtn / optionFileUrl / optionFileUploadUrl 能力：
--       页面用唯一 key 标识区分（约定命名 <子系统>-<页面语义名>，如 school-student-list），
--       上传时按 content_hash（规范化 JSON 的 SHA-256）去重：内容未变跳过写入，
--       内容变化则覆盖旧配置（一页一配置，唯一索引保证）。
--       表定位为平台级 UI 配置（类 sys_config），不携带 customer 维度，
--       不参与 scan_customer_zero 校验。
-- 幂等性：CREATE TABLE IF NOT EXISTS，可重复执行。
-- 依赖：users 表存在（video/schema.sql 基线，updated_by 引用 users.id）。
-- 回滚：rollback_option_file.sql。
-- 校验：SHOW CREATE TABLE sys_option_file;
--       SELECT option_key, sub_code, content_hash, updated_at FROM sys_option_file;
-- =============================================================================
USE video_manager;

CREATE TABLE IF NOT EXISTS sys_option_file (
  id           INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT '主键 ID',
  option_key   VARCHAR(191) NOT NULL COMMENT '配置标识：<子系统>-<页面语义名>，全局唯一（uk_option_key）',
  sub_code     VARCHAR(20)  NOT NULL DEFAULT 'main' COMMENT '最近上传会话的子系统编码（参考字段，不参与唯一性）',
  content_hash CHAR(64)     NOT NULL COMMENT '配置正文规范化 JSON 的 SHA-256，上传去重依据',
  content      LONGTEXT     NOT NULL COMMENT 'option 配置 JSON 原文（组件直读直传的对象本体）',
  updated_by   INT UNSIGNED NOT NULL COMMENT '最近上传人 users.id',
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '首次上传时间',
  updated_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最近上传时间',
  UNIQUE KEY uk_option_key (option_key)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT='tvue crud 页面 option 配置文件存储：optionFileUrl 拉取 / optionFileUploadUrl 上传（按标识去重）';

-- ------------------------------------------------------------------------
-- [19/22] SOURCE: sql/common/schema_option_file_menu.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [20/22] SOURCE: sql/common/schema_option_file_edit.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [21/22] SOURCE: sql/common/schema_component_option_key.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- schema_component_option_key.sql (A 类·装机基线)
-- 组件标识注册表新增 option_key：统一管理 tvue crud optionFileUrl 的配置标识
-- 作用：页面只声明 component + subCode，后端在同一次请求内解析出 option_key，
--       避免把配置 key 硬编码在页面源码中，也不产生额外网络请求。
-- 幂等：判列 + 判索引 + 回填仅写 NULL 值；重复执行安全。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/schema_component_option_key.sql
-- 回滚：backend/sql/common/rollback_component_option_key.sql
-- =====================================================================
USE video_manager;

-- 1) 加列（仅 MENU 类型可填；NULL 表示按 <subCode>-<componentKey> 约定推导）
SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'option_key'
);
SET @ddl = IF(@has_col = 0,
  'ALTER TABLE sys_menu_component ADD COLUMN option_key VARCHAR(64) NULL DEFAULT NULL COMMENT ''页面 option 配置标识（仅 MENU 类型）'' AFTER component_path',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2) 唯一索引：防止两个组件声明同一配置标识造成串配置（MySQL 允许多个 NULL）
SET @has_idx = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND INDEX_NAME = 'uk_component_option_key'
);
SET @idx_ddl = IF(@has_idx = 0,
  'CREATE UNIQUE INDEX uk_component_option_key ON sys_menu_component (option_key)',
  'SELECT 1');
PREPARE stmt FROM @idx_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3) 存量硬编码 key 回填（只回填 NULL，不覆盖已声明值）
UPDATE sys_menu_component SET option_key = 'system-main-notices'
 WHERE sub_code = 'main' AND component_key = 'NoticeCenterPage'
   AND path_type = 'MENU' AND option_key IS NULL;

UPDATE sys_menu_component SET option_key = 'school-student-list'
 WHERE sub_code = 'main' AND component_key = 'OptionFilePage'
   AND path_type = 'MENU' AND option_key IS NULL;

-- 4) 权限版本递增，令菜单/组件缓存失效
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

-- 5) 验证
SELECT id, sub_code, component_key, option_key
  FROM sys_menu_component WHERE option_key IS NOT NULL;

-- ------------------------------------------------------------------------
-- [22/22] SOURCE: sql/common/schema_menu_icons.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- schema_menu_icons.sql（B 类存量补丁）：三端菜单 icon_key 补齐
-- 范围：main 3 条 / property 11 条 / school 158 条（DIR + MENU）
-- 图标口径：el-icon-xxx（Element Plus，tvue 全局注册，前端 AppIcon 直接渲染）
-- 幂等性：按 (sub_code, menu_code) 定值更新，可重复执行
-- 回滚：rollback_menu_icons.sql
-- =====================================================================

UPDATE sys_menu SET icon_key = 'el-icon-office-building' WHERE sub_code = 'main' AND menu_code = 'customer-list';
UPDATE sys_menu SET icon_key = 'el-icon-box' WHERE sub_code = 'main' AND menu_code = 'customer-subscription';
UPDATE sys_menu SET icon_key = 'el-icon-key' WHERE sub_code = 'main' AND menu_code = 'customer-auth';
UPDATE sys_menu SET icon_key = 'el-icon-house' WHERE sub_code = 'property' AND menu_code = 'property-root';
UPDATE sys_menu SET icon_key = 'el-icon-setting' WHERE sub_code = 'property' AND menu_code = 'property-system';
UPDATE sys_menu SET icon_key = 'el-icon-menu' WHERE sub_code = 'property' AND menu_code = 'property-system-menu';
UPDATE sys_menu SET icon_key = 'el-icon-stamp' WHERE sub_code = 'property' AND menu_code = 'property-system-role';
UPDATE sys_menu SET icon_key = 'el-icon-user' WHERE sub_code = 'property' AND menu_code = 'property-system-user';
UPDATE sys_menu SET icon_key = 'el-icon-office-building' WHERE sub_code = 'property' AND menu_code = 'property-asset-buildings';
UPDATE sys_menu SET icon_key = 'el-icon-grid' WHERE sub_code = 'property' AND menu_code = 'property-asset-units';
UPDATE sys_menu SET icon_key = 'el-icon-location' WHERE sub_code = 'property' AND menu_code = 'property-asset-rooms';
UPDATE sys_menu SET icon_key = 'el-icon-tickets' WHERE sub_code = 'property' AND menu_code = 'property-billing-bills';
UPDATE sys_menu SET icon_key = 'el-icon-money' WHERE sub_code = 'property' AND menu_code = 'property-billing-payments';
UPDATE sys_menu SET icon_key = 'el-icon-warning' WHERE sub_code = 'property' AND menu_code = 'property-billing-overdue';
UPDATE sys_menu SET icon_key = 'el-icon-home-filled' WHERE sub_code = 'school' AND menu_code = 'school-portal';
UPDATE sys_menu SET icon_key = 'el-icon-reading' WHERE sub_code = 'school' AND menu_code = 'school-academic';
UPDATE sys_menu SET icon_key = 'el-icon-user' WHERE sub_code = 'school' AND menu_code = 'school-student';
UPDATE sys_menu SET icon_key = 'el-icon-search' WHERE sub_code = 'school' AND menu_code = 'school-research';
UPDATE sys_menu SET icon_key = 'el-icon-document-add' WHERE sub_code = 'school' AND menu_code = 'school-admission';
UPDATE sys_menu SET icon_key = 'el-icon-avatar' WHERE sub_code = 'school' AND menu_code = 'school-hr';
UPDATE sys_menu SET icon_key = 'el-icon-map-location' WHERE sub_code = 'school' AND menu_code = 'school-space';
UPDATE sys_menu SET icon_key = 'el-icon-box' WHERE sub_code = 'school' AND menu_code = 'school-asset';
UPDATE sys_menu SET icon_key = 'el-icon-chat-dot-round' WHERE sub_code = 'school' AND menu_code = 'school-cms';
UPDATE sys_menu SET icon_key = 'el-icon-notebook' WHERE sub_code = 'school' AND menu_code = 'school-library';
UPDATE sys_menu SET icon_key = 'el-icon-credit-card' WHERE sub_code = 'school' AND menu_code = 'school-ecard';
UPDATE sys_menu SET icon_key = 'el-icon-camera' WHERE sub_code = 'school' AND menu_code = 'school-security';
UPDATE sys_menu SET icon_key = 'el-icon-set-up' WHERE sub_code = 'school' AND menu_code = 'school-workflow';
UPDATE sys_menu SET icon_key = 'el-icon-basketball' WHERE sub_code = 'school' AND menu_code = 'school-activity';
UPDATE sys_menu SET icon_key = 'el-icon-money' WHERE sub_code = 'school' AND menu_code = 'school-finance';
UPDATE sys_menu SET icon_key = 'el-icon-data-line' WHERE sub_code = 'school' AND menu_code = 'school-databoard';
UPDATE sys_menu SET icon_key = 'el-icon-bell' WHERE sub_code = 'school' AND menu_code = 'school-message';
UPDATE sys_menu SET icon_key = 'el-icon-files' WHERE sub_code = 'school' AND menu_code = 'school-resource';
UPDATE sys_menu SET icon_key = 'el-icon-tools' WHERE sub_code = 'school' AND menu_code = 'school-system';
UPDATE sys_menu SET icon_key = 'el-icon-finished' WHERE sub_code = 'school' AND menu_code = 'school-portal-todo';
UPDATE sys_menu SET icon_key = 'el-icon-calendar' WHERE sub_code = 'school' AND menu_code = 'school-portal-calendar';
UPDATE sys_menu SET icon_key = 'el-icon-chat-dot-square' WHERE sub_code = 'school' AND menu_code = 'school-portal-messages';
UPDATE sys_menu SET icon_key = 'el-icon-timer' WHERE sub_code = 'school' AND menu_code = 'school-academic-term';
UPDATE sys_menu SET icon_key = 'el-icon-collection' WHERE sub_code = 'school' AND menu_code = 'school-academic-course';
UPDATE sys_menu SET icon_key = 'el-icon-management' WHERE sub_code = 'school' AND menu_code = 'school-academic-class';
UPDATE sys_menu SET icon_key = 'el-icon-clock' WHERE sub_code = 'school' AND menu_code = 'school-academic-schedule';
UPDATE sys_menu SET icon_key = 'el-icon-edit-pen' WHERE sub_code = 'school' AND menu_code = 'school-academic-exam';
UPDATE sys_menu SET icon_key = 'el-icon-document-checked' WHERE sub_code = 'school' AND menu_code = 'school-academic-score';
UPDATE sys_menu SET icon_key = 'el-icon-notebook' WHERE sub_code = 'school' AND menu_code = 'school-academic-textbook';
UPDATE sys_menu SET icon_key = 'el-icon-data-board' WHERE sub_code = 'school' AND menu_code = 'school-academic-workload';
UPDATE sys_menu SET icon_key = 'el-icon-position' WHERE sub_code = 'school' AND menu_code = 'school-academic-visit';
UPDATE sys_menu SET icon_key = 'el-icon-star' WHERE sub_code = 'school' AND menu_code = 'school-academic-eval';
UPDATE sys_menu SET icon_key = 'el-icon-document' WHERE sub_code = 'school' AND menu_code = 'school-academic-program';
UPDATE sys_menu SET icon_key = 'el-icon-postcard' WHERE sub_code = 'school' AND menu_code = 'school-student-profile';
UPDATE sys_menu SET icon_key = 'el-icon-user-filled' WHERE sub_code = 'school' AND menu_code = 'school-student-class';
UPDATE sys_menu SET icon_key = 'el-icon-refresh' WHERE sub_code = 'school' AND menu_code = 'school-student-status';
UPDATE sys_menu SET icon_key = 'el-icon-alarm-clock' WHERE sub_code = 'school' AND menu_code = 'school-student-attendance';
UPDATE sys_menu SET icon_key = 'el-icon-document-remove' WHERE sub_code = 'school' AND menu_code = 'school-student-leave';
UPDATE sys_menu SET icon_key = 'el-icon-medal' WHERE sub_code = 'school' AND menu_code = 'school-student-award';
UPDATE sys_menu SET icon_key = 'el-icon-warning' WHERE sub_code = 'school' AND menu_code = 'school-student-punish';
UPDATE sys_menu SET icon_key = 'el-icon-present' WHERE sub_code = 'school' AND menu_code = 'school-student-aid';
UPDATE sys_menu SET icon_key = 'el-icon-magic-stick' WHERE sub_code = 'school' AND menu_code = 'school-student-psych';
UPDATE sys_menu SET icon_key = 'el-icon-circle-check' WHERE sub_code = 'school' AND menu_code = 'school-student-moral';
UPDATE sys_menu SET icon_key = 'el-icon-select' WHERE sub_code = 'school' AND menu_code = 'school-student-eval';
UPDATE sys_menu SET icon_key = 'el-icon-cellphone' WHERE sub_code = 'school' AND menu_code = 'school-student-guardian';
UPDATE sys_menu SET icon_key = 'el-icon-house' WHERE sub_code = 'school' AND menu_code = 'school-student-dorm';
UPDATE sys_menu SET icon_key = 'el-icon-checked' WHERE sub_code = 'school' AND menu_code = 'school-student-checkin';
UPDATE sys_menu SET icon_key = 'el-icon-files' WHERE sub_code = 'school' AND menu_code = 'school-research-project';
UPDATE sys_menu SET icon_key = 'el-icon-trophy' WHERE sub_code = 'school' AND menu_code = 'school-research-achievement';
UPDATE sys_menu SET icon_key = 'el-icon-cpu' WHERE sub_code = 'school' AND menu_code = 'school-research-lab';
UPDATE sys_menu SET icon_key = 'el-icon-user' WHERE sub_code = 'school' AND menu_code = 'school-research-supervisor';
UPDATE sys_menu SET icon_key = 'el-icon-memo' WHERE sub_code = 'school' AND menu_code = 'school-research-thesis';
UPDATE sys_menu SET icon_key = 'el-icon-opportunity' WHERE sub_code = 'school' AND menu_code = 'school-research-employment';
UPDATE sys_menu SET icon_key = 'el-icon-search' WHERE sub_code = 'school' AND menu_code = 'school-research-recruit';
UPDATE sys_menu SET icon_key = 'el-icon-tickets' WHERE sub_code = 'school' AND menu_code = 'school-admission-plan';
UPDATE sys_menu SET icon_key = 'el-icon-edit' WHERE sub_code = 'school' AND menu_code = 'school-admission-enroll';
UPDATE sys_menu SET icon_key = 'el-icon-circle-check' WHERE sub_code = 'school' AND menu_code = 'school-admission-admit';
UPDATE sys_menu SET icon_key = 'el-icon-guide' WHERE sub_code = 'school' AND menu_code = 'school-admission-checkin';
UPDATE sys_menu SET icon_key = 'el-icon-bell' WHERE sub_code = 'school' AND menu_code = 'school-admission-notice';
UPDATE sys_menu SET icon_key = 'el-icon-folder' WHERE sub_code = 'school' AND menu_code = 'school-hr-employee';
UPDATE sys_menu SET icon_key = 'el-icon-grid' WHERE sub_code = 'school' AND menu_code = 'school-hr-position';
UPDATE sys_menu SET icon_key = 'el-icon-paperclip' WHERE sub_code = 'school' AND menu_code = 'school-hr-contract';
UPDATE sys_menu SET icon_key = 'el-icon-switch' WHERE sub_code = 'school' AND menu_code = 'school-hr-transfer';
UPDATE sys_menu SET icon_key = 'el-icon-alarm-clock' WHERE sub_code = 'school' AND menu_code = 'school-hr-attendance';
UPDATE sys_menu SET icon_key = 'el-icon-coin' WHERE sub_code = 'school' AND menu_code = 'school-hr-payroll';
UPDATE sys_menu SET icon_key = 'el-icon-medal' WHERE sub_code = 'school' AND menu_code = 'school-hr-performance';
UPDATE sys_menu SET icon_key = 'el-icon-stamp' WHERE sub_code = 'school' AND menu_code = 'school-hr-title';
UPDATE sys_menu SET icon_key = 'el-icon-lightning' WHERE sub_code = 'school' AND menu_code = 'school-hr-training';
UPDATE sys_menu SET icon_key = 'el-icon-office-building' WHERE sub_code = 'school' AND menu_code = 'school-space-building';
UPDATE sys_menu SET icon_key = 'el-icon-menu' WHERE sub_code = 'school' AND menu_code = 'school-space-floor';
UPDATE sys_menu SET icon_key = 'el-icon-location' WHERE sub_code = 'school' AND menu_code = 'school-space-room';
UPDATE sys_menu SET icon_key = 'el-icon-picture' WHERE sub_code = 'school' AND menu_code = 'school-space-map';
UPDATE sys_menu SET icon_key = 'el-icon-pie-chart' WHERE sub_code = 'school' AND menu_code = 'school-space-distribution';
UPDATE sys_menu SET icon_key = 'el-icon-stopwatch' WHERE sub_code = 'school' AND menu_code = 'school-space-booking';
UPDATE sys_menu SET icon_key = 'el-icon-odometer' WHERE sub_code = 'school' AND menu_code = 'school-space-energy';
UPDATE sys_menu SET icon_key = 'el-icon-collection-tag' WHERE sub_code = 'school' AND menu_code = 'school-asset-category';
UPDATE sys_menu SET icon_key = 'el-icon-goods' WHERE sub_code = 'school' AND menu_code = 'school-asset-item';
UPDATE sys_menu SET icon_key = 'el-icon-sort' WHERE sub_code = 'school' AND menu_code = 'school-asset-transaction';
UPDATE sys_menu SET icon_key = 'el-icon-view' WHERE sub_code = 'school' AND menu_code = 'school-asset-check';
UPDATE sys_menu SET icon_key = 'el-icon-setting' WHERE sub_code = 'school' AND menu_code = 'school-asset-maintain';
UPDATE sys_menu SET icon_key = 'el-icon-shop' WHERE sub_code = 'school' AND menu_code = 'school-supplier';
UPDATE sys_menu SET icon_key = 'el-icon-shopping-cart' WHERE sub_code = 'school' AND menu_code = 'school-requirement';
UPDATE sys_menu SET icon_key = 'el-icon-shopping-bag' WHERE sub_code = 'school' AND menu_code = 'school-purchase';
UPDATE sys_menu SET icon_key = 'el-icon-suitcase' WHERE sub_code = 'school' AND menu_code = 'school-receipt';
UPDATE sys_menu SET icon_key = 'el-icon-document-copy' WHERE sub_code = 'school' AND menu_code = 'school-proc-contract';
UPDATE sys_menu SET icon_key = 'el-icon-tools' WHERE sub_code = 'school' AND menu_code = 'school-repair';
UPDATE sys_menu SET icon_key = 'el-icon-brush' WHERE sub_code = 'school' AND menu_code = 'school-clean';
UPDATE sys_menu SET icon_key = 'el-icon-cherry' WHERE sub_code = 'school' AND menu_code = 'school-green';
UPDATE sys_menu SET icon_key = 'el-icon-dish' WHERE sub_code = 'school' AND menu_code = 'school-canteen';
UPDATE sys_menu SET icon_key = 'el-icon-van' WHERE sub_code = 'school' AND menu_code = 'school-traffic';
UPDATE sys_menu SET icon_key = 'el-icon-notification' WHERE sub_code = 'school' AND menu_code = 'school-cms-notice';
UPDATE sys_menu SET icon_key = 'el-icon-folder-opened' WHERE sub_code = 'school' AND menu_code = 'school-cms-board';
UPDATE sys_menu SET icon_key = 'el-icon-chat-line-round' WHERE sub_code = 'school' AND menu_code = 'school-cms-topic';
UPDATE sys_menu SET icon_key = 'el-icon-comment' WHERE sub_code = 'school' AND menu_code = 'school-cms-comment';
UPDATE sys_menu SET icon_key = 'el-icon-circle-close' WHERE sub_code = 'school' AND menu_code = 'school-cms-report';
UPDATE sys_menu SET icon_key = 'el-icon-lock' WHERE sub_code = 'school' AND menu_code = 'school-cms-sensitive';
UPDATE sys_menu SET icon_key = 'el-icon-connection' WHERE sub_code = 'school' AND menu_code = 'school-cms-alumnus';
UPDATE sys_menu SET icon_key = 'el-icon-reading' WHERE sub_code = 'school' AND menu_code = 'school-lib-book';
UPDATE sys_menu SET icon_key = 'el-icon-copy-document' WHERE sub_code = 'school' AND menu_code = 'school-lib-copy';
UPDATE sys_menu SET icon_key = 'el-icon-sort-down' WHERE sub_code = 'school' AND menu_code = 'school-lib-lend';
UPDATE sys_menu SET icon_key = 'el-icon-ticket' WHERE sub_code = 'school' AND menu_code = 'school-lib-reader';
UPDATE sys_menu SET icon_key = 'el-icon-place' WHERE sub_code = 'school' AND menu_code = 'school-lib-seat';
UPDATE sys_menu SET icon_key = 'el-icon-message' WHERE sub_code = 'school' AND menu_code = 'school-lib-purchase';
UPDATE sys_menu SET icon_key = 'el-icon-wallet' WHERE sub_code = 'school' AND menu_code = 'school-ecard-account';
UPDATE sys_menu SET icon_key = 'el-icon-circle-plus' WHERE sub_code = 'school' AND menu_code = 'school-ecard-topup';
UPDATE sys_menu SET icon_key = 'el-icon-list' WHERE sub_code = 'school' AND menu_code = 'school-ecard-txn';
UPDATE sys_menu SET icon_key = 'el-icon-present' WHERE sub_code = 'school' AND menu_code = 'school-ecard-subsidy';
UPDATE sys_menu SET icon_key = 'el-icon-remove' WHERE sub_code = 'school' AND menu_code = 'school-ecard-limit';
UPDATE sys_menu SET icon_key = 'el-icon-shop' WHERE sub_code = 'school' AND menu_code = 'school-ecard-merchant';
UPDATE sys_menu SET icon_key = 'el-icon-data-analysis' WHERE sub_code = 'school' AND menu_code = 'school-ecard-reconcile';
UPDATE sys_menu SET icon_key = 'el-icon-monitor' WHERE sub_code = 'school' AND menu_code = 'school-sec-device';
UPDATE sys_menu SET icon_key = 'el-icon-open' WHERE sub_code = 'school' AND menu_code = 'school-sec-access';
UPDATE sys_menu SET icon_key = 'el-icon-headset' WHERE sub_code = 'school' AND menu_code = 'school-sec-visitor';
UPDATE sys_menu SET icon_key = 'el-icon-compass' WHERE sub_code = 'school' AND menu_code = 'school-sec-patrol';
UPDATE sys_menu SET icon_key = 'el-icon-warn-triangle-filled' WHERE sub_code = 'school' AND menu_code = 'school-sec-hazard';
UPDATE sys_menu SET icon_key = 'el-icon-phone' WHERE sub_code = 'school' AND menu_code = 'school-sec-emergency';
UPDATE sys_menu SET icon_key = 'el-icon-warning-filled' WHERE sub_code = 'school' AND menu_code = 'school-sec-incident';
UPDATE sys_menu SET icon_key = 'el-icon-share' WHERE sub_code = 'school' AND menu_code = 'school-wf-instance';
UPDATE sys_menu SET icon_key = 'el-icon-tickets' WHERE sub_code = 'school' AND menu_code = 'school-wf-task';
UPDATE sys_menu SET icon_key = 'el-icon-operation' WHERE sub_code = 'school' AND menu_code = 'school-wf-definition';
UPDATE sys_menu SET icon_key = 'el-icon-basketball' WHERE sub_code = 'school' AND menu_code = 'school-evt-activity';
UPDATE sys_menu SET icon_key = 'el-icon-plus' WHERE sub_code = 'school' AND menu_code = 'school-evt-signup';
UPDATE sys_menu SET icon_key = 'el-icon-trophy-base' WHERE sub_code = 'school' AND menu_code = 'school-evt-award';
UPDATE sys_menu SET icon_key = 'el-icon-service' WHERE sub_code = 'school' AND menu_code = 'school-vol-record';
UPDATE sys_menu SET icon_key = 'el-icon-briefcase' WHERE sub_code = 'school' AND menu_code = 'school-union';
UPDATE sys_menu SET icon_key = 'el-icon-football' WHERE sub_code = 'school' AND menu_code = 'school-club';
UPDATE sys_menu SET icon_key = 'el-icon-coin' WHERE sub_code = 'school' AND menu_code = 'school-fin-fee';
UPDATE sys_menu SET icon_key = 'el-icon-tickets' WHERE sub_code = 'school' AND menu_code = 'school-fin-bill';
UPDATE sys_menu SET icon_key = 'el-icon-credit-card' WHERE sub_code = 'school' AND menu_code = 'school-fin-payment';
UPDATE sys_menu SET icon_key = 'el-icon-delete' WHERE sub_code = 'school' AND menu_code = 'school-fin-arrears';
UPDATE sys_menu SET icon_key = 'el-icon-postcard' WHERE sub_code = 'school' AND menu_code = 'school-fin-voucher';
UPDATE sys_menu SET icon_key = 'el-icon-histogram' WHERE sub_code = 'school' AND menu_code = 'school-fin-budget';
UPDATE sys_menu SET icon_key = 'el-icon-wallet-filled' WHERE sub_code = 'school' AND menu_code = 'school-fin-reimburse';
UPDATE sys_menu SET icon_key = 'el-icon-data-board' WHERE sub_code = 'school' AND menu_code = 'school-dwt-overview';
UPDATE sys_menu SET icon_key = 'el-icon-message-box' WHERE sub_code = 'school' AND menu_code = 'school-dwt-warning';
UPDATE sys_menu SET icon_key = 'el-icon-aim' WHERE sub_code = 'school' AND menu_code = 'school-dwt-indicator';
UPDATE sys_menu SET icon_key = 'el-icon-printer' WHERE sub_code = 'school' AND menu_code = 'school-dwt-report';
UPDATE sys_menu SET icon_key = 'el-icon-document-copy' WHERE sub_code = 'school' AND menu_code = 'school-msg-template';
UPDATE sys_menu SET icon_key = 'el-icon-link' WHERE sub_code = 'school' AND menu_code = 'school-msg-channel';
UPDATE sys_menu SET icon_key = 'el-icon-promotion' WHERE sub_code = 'school' AND menu_code = 'school-msg-task';
UPDATE sys_menu SET icon_key = 'el-icon-memo' WHERE sub_code = 'school' AND menu_code = 'school-msg-record';
UPDATE sys_menu SET icon_key = 'el-icon-film' WHERE sub_code = 'school' AND menu_code = 'school-res-library';
UPDATE sys_menu SET icon_key = 'el-icon-question-filled' WHERE sub_code = 'school' AND menu_code = 'school-res-question';
UPDATE sys_menu SET icon_key = 'el-icon-video-play' WHERE sub_code = 'school' AND menu_code = 'school-res-course';
UPDATE sys_menu SET icon_key = 'el-icon-edit-pen' WHERE sub_code = 'school' AND menu_code = 'school-res-homework';
UPDATE sys_menu SET icon_key = 'el-icon-close' WHERE sub_code = 'school' AND menu_code = 'school-res-wrong';
UPDATE sys_menu SET icon_key = 'el-icon-chat-round' WHERE sub_code = 'school' AND menu_code = 'school-res-qa';
UPDATE sys_menu SET icon_key = 'el-icon-collection' WHERE sub_code = 'school' AND menu_code = 'school-sys-profile';
UPDATE sys_menu SET icon_key = 'el-icon-location-information' WHERE sub_code = 'school' AND menu_code = 'school-sys-campus';
UPDATE sys_menu SET icon_key = 'el-icon-rank' WHERE sub_code = 'school' AND menu_code = 'school-sys-org';
UPDATE sys_menu SET icon_key = 'el-icon-user' WHERE sub_code = 'school' AND menu_code = 'school-sys-user';
UPDATE sys_menu SET icon_key = 'el-icon-unlock' WHERE sub_code = 'school' AND menu_code = 'school-sys-scope';
UPDATE sys_menu SET icon_key = 'el-icon-magnet' WHERE sub_code = 'school' AND menu_code = 'school-sys-code';
UPDATE sys_menu SET icon_key = 'el-icon-watch' WHERE sub_code = 'school' AND menu_code = 'school-sys-job';
UPDATE sys_menu SET icon_key = 'el-icon-download' WHERE sub_code = 'school' AND menu_code = 'school-sys-file';
UPDATE sys_menu SET icon_key = 'el-icon-copy-document' WHERE sub_code = 'school' AND menu_code = 'school-sys-template';
UPDATE sys_menu SET icon_key = 'el-icon-user-filled' WHERE sub_code = 'school' AND menu_code = 'school-system-account';
UPDATE sys_menu SET icon_key = 'el-icon-key' WHERE sub_code = 'school' AND menu_code = 'school-system-role';
