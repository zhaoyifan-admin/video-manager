-- =====================================================================
-- rollback_user_preferences.sql — 回滚 schema_user_preferences.sql
-- 仅删除 sys_user_profile.preferences 列（用户级偏好数据一并丢失）
-- 幂等：列不存在时跳过
-- =====================================================================
USE video_manager;

SET @col_exists = (
  SELECT COUNT(*)
  FROM information_schema.columns
  WHERE table_schema = DATABASE()
    AND table_name = 'sys_user_profile'
    AND column_name = 'preferences'
);
SET @ddl = IF(
  @col_exists > 0,
  'ALTER TABLE sys_user_profile DROP COLUMN preferences',
  'SELECT 1'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 验证（应为空结果集）
SELECT column_name
FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND table_name = 'sys_user_profile'
  AND column_name = 'preferences';
