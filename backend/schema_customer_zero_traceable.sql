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
