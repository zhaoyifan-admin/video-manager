-- 回滚公告客户 / 系统隔离迁移。
-- 注意：回滚前请先确认所有公告均已回填，删除列会丢失 customer_id / sub_code 归属信息。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/rollback_notice_scope.sql

-- 1) 先删独立索引（列删除会连带删除含该列的索引，故顺序不能颠倒）
SET @idx_notice_scope = (SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND INDEX_NAME = 'idx_notice_scope');
SET @sql_notice_idx = IF(@idx_notice_scope > 0,
  'ALTER TABLE sys_notice DROP INDEX idx_notice_scope',
  'SELECT 1');
PREPARE stmt_notice_idx FROM @sql_notice_idx;
EXECUTE stmt_notice_idx;
DEALLOCATE PREPARE stmt_notice_idx;

-- 2) 后删归属列
SET @col_notice_customer = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND COLUMN_NAME = 'customer_id');
SET @sql_notice_customer = IF(@col_notice_customer > 0,
  'ALTER TABLE sys_notice DROP COLUMN customer_id',
  'SELECT 1');
PREPARE stmt_notice_customer FROM @sql_notice_customer;
EXECUTE stmt_notice_customer;
DEALLOCATE PREPARE stmt_notice_customer;

SET @col_notice_sub = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_notice' AND COLUMN_NAME = 'sub_code');
SET @sql_notice_sub = IF(@col_notice_sub > 0,
  'ALTER TABLE sys_notice DROP COLUMN sub_code',
  'SELECT 1');
PREPARE stmt_notice_sub FROM @sql_notice_sub;
EXECUTE stmt_notice_sub;
DEALLOCATE PREPARE stmt_notice_sub;
