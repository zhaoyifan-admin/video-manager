-- ========================================================================
-- 回滚脚本 · 公共预设（common）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：涉及每个系统的预设脚本，任何系统装机/回滚均须执行。
-- 执行顺序：按本文件自上而下（已按前滚逆序排列）
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

-- ------------------------------------------------------------------------
-- [1/21] SOURCE: sql/common/rollback_menu_icons.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- rollback_menu_icons.sql：回滚 schema_menu_icons.sql 的图标补齐
-- =====================================================================

UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'main' AND menu_code = 'customer-list';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'main' AND menu_code = 'customer-subscription';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'main' AND menu_code = 'customer-auth';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-root';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-system';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-system-menu';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-system-role';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-system-user';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-asset-buildings';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-asset-units';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-asset-rooms';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-billing-bills';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-billing-payments';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'property' AND menu_code = 'property-billing-overdue';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-portal';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-admission';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-asset';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-library';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-security';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-workflow';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-activity';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-finance';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-databoard';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-message';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-resource';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-system';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-portal-todo';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-portal-calendar';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-portal-messages';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-term';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-course';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-class';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-schedule';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-exam';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-score';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-textbook';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-workload';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-visit';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-eval';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-academic-program';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-profile';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-class';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-status';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-attendance';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-leave';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-award';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-punish';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-aid';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-psych';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-moral';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-eval';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-guardian';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-dorm';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-student-checkin';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-project';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-achievement';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-lab';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-supervisor';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-thesis';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-employment';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-research-recruit';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-admission-plan';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-admission-enroll';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-admission-admit';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-admission-checkin';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-admission-notice';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-employee';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-position';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-contract';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-transfer';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-attendance';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-payroll';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-performance';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-title';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-hr-training';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-building';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-floor';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-room';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-map';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-distribution';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-booking';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-space-energy';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-asset-category';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-asset-item';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-asset-transaction';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-asset-check';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-asset-maintain';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-supplier';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-requirement';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-purchase';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-receipt';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-proc-contract';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-repair';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-clean';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-green';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-canteen';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-traffic';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-notice';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-board';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-topic';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-comment';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-report';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-sensitive';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-cms-alumnus';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-lib-book';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-lib-copy';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-lib-lend';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-lib-reader';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-lib-seat';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-lib-purchase';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-account';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-topup';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-txn';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-subsidy';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-limit';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-merchant';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-ecard-reconcile';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-device';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-access';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-visitor';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-patrol';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-hazard';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-emergency';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sec-incident';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-wf-instance';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-wf-task';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-wf-definition';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-evt-activity';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-evt-signup';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-evt-award';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-vol-record';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-union';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-club';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-fee';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-bill';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-payment';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-arrears';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-voucher';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-budget';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-fin-reimburse';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-dwt-overview';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-dwt-warning';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-dwt-indicator';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-dwt-report';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-msg-template';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-msg-channel';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-msg-task';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-msg-record';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-res-library';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-res-question';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-res-course';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-res-homework';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-res-wrong';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-res-qa';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-profile';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-campus';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-org';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-user';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-scope';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-code';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-job';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-file';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-sys-template';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-system-account';
UPDATE sys_menu SET icon_key = '' WHERE sub_code = 'school' AND menu_code = 'school-system-role';

-- ------------------------------------------------------------------------
-- [2/21] SOURCE: sql/common/rollback_component_option_key.sql
-- ------------------------------------------------------------------------
-- 组件标识注册表 option_key 回滚（幂等）
-- 回滚：backend/sql/common/rollback_component_option_key.sql
USE video_manager;

SET @has_idx = (
  SELECT COUNT(*) FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND INDEX_NAME = 'uk_component_option_key'
);
SET @idx_ddl = IF(@has_idx > 0,
  'DROP INDEX uk_component_option_key ON sys_menu_component',
  'SELECT 1');
PREPARE stmt FROM @idx_ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'option_key'
);
SET @ddl = IF(@has_col > 0,
  'ALTER TABLE sys_menu_component DROP COLUMN option_key',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

-- ------------------------------------------------------------------------
-- [3/21] SOURCE: sql/common/rollback_option_file_edit.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- rollback_option_file_edit.sql
-- 回滚 schema_option_file_edit.sql：移除「编辑配置文件」按钮及其授权
-- =====================================================================
USE video_manager;

-- 1) 授权行（先删子，防孤儿）
DELETE rm FROM sys_role_menu rm
  JOIN sys_menu m ON m.id = rm.menu_id
 WHERE m.menu_code = 'system-option-file-btn-edit';

-- 2) 按钮行
DELETE FROM sys_menu WHERE menu_code = 'system-option-file-btn-edit';

-- 3) 权限版本递增，刷新前端菜单/权限缓存
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [4/21] SOURCE: sql/common/rollback_option_file_menu.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- rollback_option_file_menu.sql
-- 回滚 schema_option_file_menu.sql：移除「配置文件管理」菜单/按钮/组件注册/授权
-- 注意：仅回滚菜单登记，sys_option_file 表与接口保留（rollback_option_file.sql 另行处理）
-- =====================================================================
USE video_manager;

-- 1) 授权行（先删子，防孤儿；编辑按钮由 rollback_option_file_edit.sql 单独处理，此处兜底）
DELETE rm FROM sys_role_menu rm
  JOIN sys_menu m ON m.id = rm.menu_id
 WHERE m.menu_code IN ('system-option-file', 'system-option-file-btn-delete', 'system-option-file-btn-edit');

-- 2) 按钮 + 菜单
DELETE FROM sys_menu WHERE menu_code IN ('system-option-file', 'system-option-file-btn-delete', 'system-option-file-btn-edit');

-- 3) 组件注册
DELETE FROM sys_menu_component WHERE component_key = 'OptionFilePage';

-- 4) 权限版本递增，刷新前端菜单缓存
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [5/21] SOURCE: sql/common/rollback_option_file.sql
-- ------------------------------------------------------------------------
-- =============================================================================
-- rollback_option_file.sql
-- 作用：回滚 schema_option_file.sql——删除 sys_option_file 表。
-- 注意：删除前如需保留配置，请先导出：
--       SELECT option_key, content FROM sys_option_file;
-- =============================================================================
USE video_manager;

DROP TABLE IF EXISTS sys_option_file;

-- ------------------------------------------------------------------------
-- [6/21] SOURCE: sql/common/rollback_orphan_menu_cleanup.sql
-- ------------------------------------------------------------------------
-- ============================================================================
-- rollback_orphan_menu_cleanup.sql：回滚 schema_orphan_menu_cleanup.sql。
--
-- 作用：从 sys_menu_orphan_archive / sys_role_menu_orphan_archive 两张归档表
--      原样恢复被清理的孤儿菜单行与授权引用，随后清空归档表。
--
-- 幂等性：可重复执行（归档表已空时为 no-op）。
--
-- 依赖：schema_orphan_menu_cleanup.sql 已执行（归档表已建且有数据）。
--
-- 前滚：backend/sql/common/schema_orphan_menu_cleanup.sql
--
-- 校验：SELECT COUNT(*) FROM sys_menu_orphan_archive; 结果应为 0；
--       恢复后原孤儿菜单行重新出现（sys_menu 中 parent_id 指向缺失菜单的行数恢复原值）。
-- ============================================================================

-- 1) 恢复菜单行（已存在则跳过，不覆盖现值）。
INSERT IGNORE INTO sys_menu
  (id, menu_code, parent_id, parent_code, menu_type, title, route_path,
   component_key, redirect_path, icon_key, permission_code, link_url,
   visible_flag, cache_flag, sort_no, status, sub_code, created_at,
   component_props, route_hidden, is_home)
SELECT id, menu_code, parent_id, parent_code, menu_type, title, route_path,
       component_key, redirect_path, icon_key, permission_code, link_url,
       visible_flag, cache_flag, sort_no, status, sub_code, created_at,
       component_props, route_hidden, is_home
FROM sys_menu_orphan_archive;

-- 2) 恢复授权引用。
INSERT IGNORE INTO sys_role_menu (customer_id, role_id, menu_id)
SELECT customer_id, role_id, menu_id
FROM sys_role_menu_orphan_archive;

-- 3) 清空归档表（恢复完成后归档不再需要；保留表结构以便再次前滚）。
DELETE FROM sys_role_menu_orphan_archive;
DELETE FROM sys_menu_orphan_archive;

-- 4) 权限缓存失效。
UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [7/21] SOURCE: sql/common/rollback_user_preferences.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [8/21] SOURCE: sql/common/rollback_role_created_scope.sql
-- ------------------------------------------------------------------------
-- =============================================================================
-- rollback_role_created_scope.sql
-- 作用：回滚 schema_role_created_scope.sql——删除 sys_role.created_scope 列。
-- 幂等性：information_schema 判列 + PREPARE/EXECUTE，可重复执行。
-- 注意：回滚将丢失创建来源标记，主系统可见口径退化为无法区分子系统自建角色。
-- 依赖：schema_role_created_scope.sql 已执行。
-- =============================================================================
USE video_manager;

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'created_scope'
);
SET @ddl = IF(@has_col > 0,
  "ALTER TABLE sys_role DROP COLUMN created_scope",
  "SELECT 1");
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ------------------------------------------------------------------------
-- [9/21] SOURCE: sql/common/rollback_subsystem_admin_v2.sql
-- ------------------------------------------------------------------------
-- 回滚 v2：删除新增权限码、内置管理角色、客户启用记录与 users 字段。
-- 有迹可查铁律：模板角色现归属平台运营方(customer_id=1)，历史 0 归属行一并清理。
DELETE FROM sys_role_menu WHERE role_id IN (
  SELECT id FROM sys_role WHERE role_code IN ('property-admin', 'school-admin')
    AND customer_id IN (0, 1));
DELETE FROM sys_customer_role WHERE role_id IN (
  SELECT id FROM sys_role WHERE role_code IN ('property-admin', 'school-admin')
    AND customer_id IN (0, 1));
DELETE FROM sys_role WHERE customer_id IN (0, 1)
  AND role_code IN ('property-admin', 'school-admin');
DELETE FROM sys_role_menu WHERE menu_id IN (SELECT id FROM sys_menu WHERE menu_code IN (
  'property-system-user-create','property-system-user-update','property-system-user-delete','property-system-user-reset-pwd'));
DELETE FROM sys_menu WHERE menu_code IN (
  'property-system-user-create','property-system-user-update','property-system-user-delete','property-system-user-reset-pwd');
ALTER TABLE users DROP COLUMN is_subsystem_admin;
ALTER TABLE users DROP COLUMN sub_code;
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [10/21] SOURCE: sql/common/rollback_subsystem_admin.sql
-- ------------------------------------------------------------------------
-- 回滚 schema_subsystem_admin.sql：删除新增菜单/按钮与组件标识，移除 sys_role.sub_code。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/rollback_subsystem_admin.sql

DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE menu_code LIKE 'property-system%' OR menu_code LIKE 'school-system%'
);
DELETE FROM sys_menu_component
 WHERE sub_code IN ('property', 'school')
   AND component_key IN ('SubsystemMenuManagePage', 'SubsystemRoleManagePage', 'SubsystemUserManagePage');
DELETE FROM sys_menu
 WHERE menu_code LIKE 'property-system%' OR menu_code LIKE 'school-system%';
SET @col = (SELECT COUNT(*) FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_role' AND COLUMN_NAME = 'sub_code');
SET @sql = IF(@col > 0, 'ALTER TABLE sys_role DROP COLUMN sub_code', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [11/21] SOURCE: sql/common/rollback_remove_console_subsystem.sql
-- ------------------------------------------------------------------------
-- 回滚 schema_remove_console_subsystem.sql：恢复 console 子系统登记行与平台方订阅。
-- 幂等，可重复执行。

INSERT INTO sys_subsystem
  (sub_code, sub_name, short_name, description, sub_path, icon_key,
   accent, accent2, group_name, badge, sort_no, enabled_flag, captcha_type)
SELECT 'console', '管理控制台', '控', '统一权限、组织、字典与运营管理中台', '/console/workbench',
       'house', '#e50914', '#ff6a3d', '接入系统', '主系统', 10, 1,
       COALESCE((SELECT config_value FROM sys_config WHERE config_key = 'captcha_type'), 'clickWord')
 WHERE NOT EXISTS (SELECT 1 FROM sys_subsystem WHERE sub_code = 'console');

INSERT IGNORE INTO sys_customer_subsystem (customer_id, sub_code, enabled_flag)
SELECT 1, 'console', 1 WHERE EXISTS (SELECT 1 FROM sys_customer WHERE id = 1);

DELETE FROM sys_config WHERE config_key = 'captcha_type';

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

SELECT sub_code, sub_name, captcha_type FROM sys_subsystem ORDER BY sort_no, id;

-- ------------------------------------------------------------------------
-- [12/21] SOURCE: sql/common/rollback_main_code.sql
-- ------------------------------------------------------------------------
-- 回滚 schema_main_code.sql：把主系统标识 main 回退为 mainsystem，路由前缀 /main 回退为 /console。
-- 注意：审计日志的历史 sub_code 原值有 '' / console / mainsystem 三种，无法精确还原；
--       回滚统一置为 ''（迁移前最常见的空串形态），日志业务内容不受影响。
-- 幂等，可重复执行。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/rollback_main_code.sql

UPDATE sys_menu SET sub_code = 'mainsystem' WHERE sub_code = 'main';
UPDATE sys_menu SET route_path = CONCAT('/console', SUBSTRING(route_path, 6))
WHERE route_path LIKE '/main%';
UPDATE sys_menu_component SET sub_code = 'mainsystem' WHERE sub_code = 'main';

UPDATE sys_operate_log SET sub_code = '' WHERE sub_code = 'main';
UPDATE sys_login_log SET sub_code = '' WHERE sub_code = 'main';
UPDATE sys_exception_log SET sub_code = '' WHERE sub_code = 'main';

-- ------------------------------------------------------------------------
-- [13/21] SOURCE: sql/common/rollback_customer_zero_traceable.sql
-- ------------------------------------------------------------------------
-- 回滚「有迹可查铁律收尾迁移」：日志表恢复 NOT NULL DEFAULT 0，NULL 归 0。
-- 注意：仅建议在完全回退 0 归属废弃方案的场合执行；核心表安全网不回滚
-- （users/sys_dept/sys_role 归平台运营方 1 是当前唯一合法归属语义）。

ALTER TABLE sys_login_log    MODIFY customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '登录账号所属客户 ID，失败且账号不存在为 0';
ALTER TABLE sys_operate_log  MODIFY customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '操作人所属客户 ID，未登录为 0';
ALTER TABLE sys_exception_log MODIFY customer_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '触发账号所属客户 ID，未登录为 0';

UPDATE sys_login_log    SET customer_id = 0 WHERE customer_id IS NULL;
UPDATE sys_operate_log  SET customer_id = 0 WHERE customer_id IS NULL;
UPDATE sys_exception_log SET customer_id = 0 WHERE customer_id IS NULL;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key IN ('permission_version', 'config_version');

-- ------------------------------------------------------------------------
-- [14/21] SOURCE: sql/common/rollback_audit_switch.sql
-- ------------------------------------------------------------------------
-- 审计总开关（回滚）
-- 注意：回滚后 core/audit.py 的默认语义仍是「关闭」，因此不记录日志的状态不变。
DELETE FROM sys_menu WHERE menu_code = 'system-audit-toggle';
DELETE FROM sys_config WHERE config_key = 'audit_enabled';
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'config_version';

-- ------------------------------------------------------------------------
-- [15/21] SOURCE: sql/common/rollback_notice_scope.sql
-- ------------------------------------------------------------------------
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

-- ------------------------------------------------------------------------
-- [16/21] SOURCE: sql/common/rollback_menu_home.sql
-- ------------------------------------------------------------------------
-- 回滚菜单主页配置：删除 sys_menu.is_home 并递增权限缓存版本。
-- 执行：mysql -u<user> -p<db> < backend/sql/common/rollback_menu_home.sql

SET @col_home = (SELECT COUNT(*) FROM information_schema.COLUMNS
                 WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu' AND COLUMN_NAME = 'is_home');
SET @sql_home = IF(@col_home > 0,
  'ALTER TABLE sys_menu DROP COLUMN is_home',
  'SELECT 1');
PREPARE stmt_home FROM @sql_home;
EXECUTE stmt_home;
DEALLOCATE PREPARE stmt_home;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [17/21] SOURCE: sql/common/rollback_component_path_type.sql
-- ------------------------------------------------------------------------
-- 回滚组件路径分类：索引随列自动删除，只需 drop 列。
SET @col_cpt = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'sys_menu_component' AND COLUMN_NAME = 'path_type');
SET @sql_cpt = IF(@col_cpt > 0,
  'ALTER TABLE sys_menu_component DROP COLUMN path_type',
  'SELECT 1');
PREPARE stmt_cpt FROM @sql_cpt;
EXECUTE stmt_cpt;
DEALLOCATE PREPARE stmt_cpt;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [18/21] SOURCE: sql/common/rollback_component_path.sql
-- ------------------------------------------------------------------------
-- 组件标识注册表 component_path 回滚（幂等）
-- 回滚：backend/sql/common/rollback_component_path.sql

DELETE FROM sys_menu_component
WHERE sub_code = 'main'
  AND component_key IN ('customer-list', 'customer-subscription', 'customer-auth');

SET @has_col = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'sys_menu_component'
    AND COLUMN_NAME = 'component_path'
);
SET @ddl = IF(@has_col > 0,
  'ALTER TABLE sys_menu_component DROP COLUMN component_path',
  'SELECT 1');
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

UPDATE sys_config
SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');

-- ------------------------------------------------------------------------
-- [19/21] SOURCE: sql/common/rollback_menu_component.sql
-- ------------------------------------------------------------------------
-- 回滚组件标识注册表：删除新增菜单/按钮授权、菜单、表，并递增权限版本。
-- 幂等；执行：mysql -u<user> -p<db> < backend/sql/common/rollback_menu_component.sql

DELETE FROM sys_role_menu
 WHERE menu_id IN (
   SELECT id FROM sys_menu WHERE menu_code IN (
     'system-component', 'system-component-btn-create',
     'system-component-btn-update', 'system-component-btn-delete'
   )
 );

DELETE FROM sys_menu WHERE menu_code IN (
  'system-component', 'system-component-btn-create',
  'system-component-btn-update', 'system-component-btn-delete'
);

DROP TABLE IF EXISTS sys_menu_component;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
SELECT CONCAT('permission_version=', config_value) AS result FROM sys_config WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [20/21] SOURCE: sql/common/rollback_customer_role.sql
-- ------------------------------------------------------------------------
-- 回滚：角色模型重构（模板共用引用 + 客户自建）
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/rollback_customer_role.sql
-- 对应前滚：backend/sql/common/schema_customer_role.sql
--
-- 注意：本回滚恢复"每客户克隆角色"的旧模型。
-- 1. 为每个客户按 sys_customer_role 中启用的模板角色重建克隆角色；
-- 2. 把客户维度的授权(sys_role_menu/sys_role_dept customer_id>0)折算回克隆角色 id；
-- 3. 删除 sys_customer_role；移除 sys_role_menu/sys_role_dept 的 customer_id 列并恢复旧主键；
-- 4. 恢复权限缓存版本号。
-- 回滚后需重启后端并清前端缓存。

USE video_manager;

-- 是否已经处于"新模型"（sys_customer_role 存在）= 1；已回滚则为 0。
SET @new_model = (
  SELECT COUNT(*) FROM information_schema.tables
  WHERE table_schema = DATABASE() AND table_name = 'sys_customer_role'
);

-- ==================== 1. 为各客户重建克隆角色 ====================
-- 仅对 role_kind='template' 且客户不是平台方(1)的登记项重建；自建角色(role_kind='own')已存在于 sys_role，跳过。
SET @sql = IF(@new_model = 1, '
INSERT INTO sys_role (role_code, role_name, data_scope, sort_no, status, built_in, remark, customer_id)
SELECT t.role_code, t.role_name, cr.data_scope, cr.sort_no, cr.enabled_flag, t.built_in, t.remark, cr.customer_id
FROM sys_customer_role cr
JOIN sys_role t ON t.id = cr.role_id AND t.customer_id = 0
WHERE cr.role_kind = ''template'' AND cr.customer_id <> 1
  AND NOT EXISTS (
    SELECT 1 FROM sys_role x WHERE x.customer_id = cr.customer_id AND x.role_code = t.role_code
  )', 'SELECT ''已回滚，跳过重建克隆角色'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 2. 把客户维度授权折算回克隆角色 ====================
SET @sql = IF(@new_model = 1, '
INSERT IGNORE INTO sys_role_menu (role_id, menu_id)
SELECT c.id, rm.menu_id
FROM sys_role_menu rm
JOIN sys_role t ON t.id = rm.role_id AND t.customer_id = 0
JOIN sys_customer_role cr ON cr.role_id = t.id AND cr.customer_id = rm.customer_id AND cr.role_kind = ''template''
JOIN sys_role c ON c.customer_id = cr.customer_id AND c.role_code = t.role_code
WHERE rm.customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(@new_model = 1, '
INSERT IGNORE INTO sys_role_dept (role_id, dept_id)
SELECT c.id, rd.dept_id
FROM sys_role_dept rd
JOIN sys_role t ON t.id = rd.role_id AND t.customer_id = 0
JOIN sys_customer_role cr ON cr.role_id = t.id AND cr.customer_id = rd.customer_id AND cr.role_kind = ''template''
JOIN sys_role c ON c.customer_id = cr.customer_id AND c.role_code = t.role_code
WHERE rd.customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 3. 把用户角色引用从模板角色改回客户克隆角色 ====================
UPDATE sys_user_role ur
JOIN users u ON u.id = ur.user_id AND u.customer_id > 1
JOIN sys_role t ON t.id = ur.role_id AND t.customer_id = 0
JOIN sys_role c ON c.customer_id = u.customer_id AND c.role_code = t.role_code
SET ur.role_id = c.id;

-- ==================== 4. 清理客户维度授权与客户-角色关联 ====================
SET @sql = IF(@new_model = 1, 'DELETE FROM sys_role_menu WHERE customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@new_model = 1, 'DELETE FROM sys_role_dept WHERE customer_id > 0', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
DROP TABLE IF EXISTS sys_customer_role;

-- ==================== 5. 恢复 sys_role_menu / sys_role_dept 旧结构 ====================
SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_menu' AND index_name = 'PRIMARY'
);
SET @need_change = IF(@pk_cols = 'customer_id,role_id,menu_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP FOREIGN KEY fk_rm_menu', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu DROP PRIMARY KEY, ADD PRIMARY KEY (role_id, menu_id), DROP COLUMN customer_id', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_menu ADD CONSTRAINT fk_rm_menu FOREIGN KEY (menu_id) REFERENCES sys_menu (id) ON DELETE CASCADE', 'SELECT ''sys_role_menu 已回滚，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @pk_cols = (
  SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index)
  FROM information_schema.statistics
  WHERE table_schema = DATABASE() AND table_name = 'sys_role_dept' AND index_name = 'PRIMARY'
);
SET @need_change = IF(@pk_cols = 'customer_id,role_id,dept_id', 1, 0);
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_role', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP FOREIGN KEY fk_rd_dept', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept DROP PRIMARY KEY, ADD PRIMARY KEY (role_id, dept_id), DROP COLUMN customer_id', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_role FOREIGN KEY (role_id) REFERENCES sys_role (id) ON DELETE CASCADE', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(@need_change = 1, 'ALTER TABLE sys_role_dept ADD CONSTRAINT fk_rd_dept FOREIGN KEY (dept_id) REFERENCES sys_dept (id) ON DELETE CASCADE', 'SELECT ''sys_role_dept 已回滚，跳过'' AS msg');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- ==================== 6. 恢复权限缓存版本号 ====================
UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) - 1
WHERE config_key = 'permission_version' AND CAST(config_value AS UNSIGNED) > 0;

-- ------------------------------------------------------------------------
-- [21/21] SOURCE: sql/common/rollback_customer.sql
-- ------------------------------------------------------------------------
-- 回滚 P0：多客户与子系统订阅增量结构
-- 执行方式：/usr/local/mysql/bin/mysql -u root -p < backend/sql/common/rollback_customer.sql
-- 对应前滚脚本：backend/sql/common/schema_customer.sql
-- 生成时开发库 permission_version = 104（前滚后为 105，回滚恢复为 104）
--
-- 注意：回滚会删除 P0 之后创建的客户自有角色（sys_role.customer_id > 0）及其授权关系，
--       因为恢复 sys_role 的唯一键 role_code 前必须消除跨客户同编码冲突。
--       客户、订阅、菜单授权等 P0 引入的数据一并清除；users / sys_dept 的业务数据不删除，
--       仅移除 customer_id 列（这些账号回到「无客户归属」状态）。

USE video_manager;

-- ==================== 1. 清理客户自有角色及其授权 ====================
DELETE rm FROM sys_role_menu rm
JOIN sys_role r ON r.id = rm.role_id
WHERE r.customer_id > 0;

DELETE ur FROM sys_user_role ur
JOIN sys_role r ON r.id = ur.role_id
WHERE r.customer_id > 0;

DELETE rd FROM sys_role_dept rd
JOIN sys_role r ON r.id = rd.role_id
WHERE r.customer_id > 0;

DELETE FROM sys_role WHERE customer_id > 0;

-- ==================== 2. 清理 P0 引入的菜单、授权与译文 ====================
DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.id = rm.menu_id
WHERE m.menu_code IN (
  'customer-root','customer-list','customer-subscription','customer-auth',
  'customer-create','customer-update','customer-delete','subscription-assign','customer-auth-save'
);

DELETE i FROM sys_i18n_en_us_menu i
JOIN sys_menu m ON m.id = i.ref_id
WHERE m.menu_code IN (
  'customer-root','customer-list','customer-subscription','customer-auth',
  'customer-create','customer-update','customer-delete','subscription-assign','customer-auth-save'
);

DELETE FROM sys_menu
WHERE menu_code IN (
  'customer-root','customer-list','customer-subscription','customer-auth',
  'customer-create','customer-update','customer-delete','subscription-assign','customer-auth-save'
);

-- ==================== 3. 删除订阅与客户表 ====================
DROP TABLE IF EXISTS sys_customer_subsystem;
DROP TABLE IF EXISTS sys_customer;

-- ==================== 4. 移除审计上下文列与索引 ====================
ALTER TABLE sys_operate_log
  DROP INDEX idx_customer,
  DROP INDEX idx_sub,
  DROP COLUMN permission_code,
  DROP COLUMN sub_code,
  DROP COLUMN customer_id;

ALTER TABLE sys_login_log
  DROP INDEX idx_customer,
  DROP COLUMN sub_code,
  DROP COLUMN customer_id;

ALTER TABLE sys_exception_log
  DROP INDEX idx_customer,
  DROP COLUMN sub_code,
  DROP COLUMN customer_id;

-- ==================== 5. 恢复 sys_role 唯一键并移除客户归属列 ====================
ALTER TABLE sys_role
  DROP INDEX uk_customer_role,
  ADD UNIQUE KEY role_code (role_code),
  DROP COLUMN customer_id;

ALTER TABLE users
  DROP INDEX idx_customer,
  DROP COLUMN customer_id;

ALTER TABLE sys_dept
  DROP COLUMN customer_id;

-- ==================== 6. 恢复权限缓存版本号 ====================
UPDATE sys_config SET config_value = 104 WHERE config_key = 'permission_version';
