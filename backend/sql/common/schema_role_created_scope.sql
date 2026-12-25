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
USE {{DB_NAME}};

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
