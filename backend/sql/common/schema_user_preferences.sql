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
