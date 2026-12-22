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
USE {{DB_NAME}};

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
