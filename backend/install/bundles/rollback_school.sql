-- ========================================================================
-- 回滚脚本 · 智慧校园子系统（school）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：校务账号权限管理、188 张业务表（生成物）与菜单/演示种子
-- 执行顺序：按本文件自上而下（已按前滚逆序排列）
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

-- ------------------------------------------------------------------------
-- [1/2] SOURCE: sql/school/rollback_school.sql
-- ------------------------------------------------------------------------
-- 智慧校园平台（school 子系统）回滚脚本
-- 由 backend/school/schema_def 元数据自动生成。
-- 注意：执行后 school 全部业务数据将不可恢复，仅用于开发环境重置。

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `cal_attendance_period`;
DROP TABLE IF EXISTS `cal_schedule`;
DROP TABLE IF EXISTS `cal_holiday`;
DROP TABLE IF EXISTS `edu_qa`;
DROP TABLE IF EXISTS `edu_wrong_question`;
DROP TABLE IF EXISTS `edu_homework_submit`;
DROP TABLE IF EXISTS `edu_homework`;
DROP TABLE IF EXISTS `edu_online_course`;
DROP TABLE IF EXISTS `edu_question_bank`;
DROP TABLE IF EXISTS `edu_resource`;
DROP TABLE IF EXISTS `msg_subscription`;
DROP TABLE IF EXISTS `msg_record`;
DROP TABLE IF EXISTS `msg_task`;
DROP TABLE IF EXISTS `msg_channel`;
DROP TABLE IF EXISTS `msg_template`;
DROP TABLE IF EXISTS `dwt_dashboard`;
DROP TABLE IF EXISTS `dwt_warn_record`;
DROP TABLE IF EXISTS `dwt_warn_rule`;
DROP TABLE IF EXISTS `dwt_report`;
DROP TABLE IF EXISTS `dwt_indicator`;
DROP TABLE IF EXISTS `club_member`;
DROP TABLE IF EXISTS `club_info`;
DROP TABLE IF EXISTS `stu_union`;
DROP TABLE IF EXISTS `vol_record`;
DROP TABLE IF EXISTS `evt_award`;
DROP TABLE IF EXISTS `evt_checkin`;
DROP TABLE IF EXISTS `evt_signup`;
DROP TABLE IF EXISTS `evt_activity`;
DROP TABLE IF EXISTS `wf_log`;
DROP TABLE IF EXISTS `wf_task`;
DROP TABLE IF EXISTS `wf_instance`;
DROP TABLE IF EXISTS `wf_node`;
DROP TABLE IF EXISTS `wf_definition`;
DROP TABLE IF EXISTS `sec_incident`;
DROP TABLE IF EXISTS `sec_emergency`;
DROP TABLE IF EXISTS `sec_hazard`;
DROP TABLE IF EXISTS `sec_patrol`;
DROP TABLE IF EXISTS `sec_visitor`;
DROP TABLE IF EXISTS `sec_access_log`;
DROP TABLE IF EXISTS `sec_device`;
DROP TABLE IF EXISTS `ecard_reconcile`;
DROP TABLE IF EXISTS `ecard_merchant`;
DROP TABLE IF EXISTS `ecard_limit`;
DROP TABLE IF EXISTS `ecard_subsidy`;
DROP TABLE IF EXISTS `ecard_txn`;
DROP TABLE IF EXISTS `ecard_topup`;
DROP TABLE IF EXISTS `ecard_account`;
DROP TABLE IF EXISTS `lib_purchase`;
DROP TABLE IF EXISTS `lib_reader`;
DROP TABLE IF EXISTS `lib_seat_booking`;
DROP TABLE IF EXISTS `lib_seat`;
DROP TABLE IF EXISTS `lib_reserve`;
DROP TABLE IF EXISTS `lib_lend`;
DROP TABLE IF EXISTS `lib_copy`;
DROP TABLE IF EXISTS `lib_book`;
DROP TABLE IF EXISTS `cms_alumnus`;
DROP TABLE IF EXISTS `cms_sensitive`;
DROP TABLE IF EXISTS `cms_report`;
DROP TABLE IF EXISTS `cms_reaction`;
DROP TABLE IF EXISTS `cms_comment`;
DROP TABLE IF EXISTS `cms_topic`;
DROP TABLE IF EXISTS `cms_board`;
DROP TABLE IF EXISTS `cms_notice_read`;
DROP TABLE IF EXISTS `cms_notice_target`;
DROP TABLE IF EXISTS `cms_notice`;
DROP TABLE IF EXISTS `fin_reimburse`;
DROP TABLE IF EXISTS `fin_budget`;
DROP TABLE IF EXISTS `fin_voucher`;
DROP TABLE IF EXISTS `fin_arrears`;
DROP TABLE IF EXISTS `fin_payment`;
DROP TABLE IF EXISTS `fin_fee_bill`;
DROP TABLE IF EXISTS `fin_fee_item`;
DROP TABLE IF EXISTS `traf_apply`;
DROP TABLE IF EXISTS `traf_trip`;
DROP TABLE IF EXISTS `traf_vehicle`;
DROP TABLE IF EXISTS `traf_stop`;
DROP TABLE IF EXISTS `traf_line`;
DROP TABLE IF EXISTS `cat_safety`;
DROP TABLE IF EXISTS `cat_menu`;
DROP TABLE IF EXISTS `cat_dish`;
DROP TABLE IF EXISTS `cat_stall`;
DROP TABLE IF EXISTS `cat_canteen`;
DROP TABLE IF EXISTS `proc_green`;
DROP TABLE IF EXISTS `proc_clean`;
DROP TABLE IF EXISTS `proc_repair_plan`;
DROP TABLE IF EXISTS `proc_repair_log`;
DROP TABLE IF EXISTS `proc_repair_order`;
DROP TABLE IF EXISTS `proc_contract`;
DROP TABLE IF EXISTS `proc_receipt`;
DROP TABLE IF EXISTS `proc_purchase`;
DROP TABLE IF EXISTS `proc_requirement`;
DROP TABLE IF EXISTS `proc_supplier`;
DROP TABLE IF EXISTS `ast_maintain`;
DROP TABLE IF EXISTS `ast_check`;
DROP TABLE IF EXISTS `ast_transaction`;
DROP TABLE IF EXISTS `ast_item`;
DROP TABLE IF EXISTS `ast_category`;
DROP TABLE IF EXISTS `hr_workload`;
DROP TABLE IF EXISTS `hr_training`;
DROP TABLE IF EXISTS `hr_title`;
DROP TABLE IF EXISTS `hr_performance`;
DROP TABLE IF EXISTS `hr_payroll`;
DROP TABLE IF EXISTS `hr_attendance`;
DROP TABLE IF EXISTS `hr_transfer`;
DROP TABLE IF EXISTS `hr_contract`;
DROP TABLE IF EXISTS `hr_position`;
DROP TABLE IF EXISTS `hr_employee`;
DROP TABLE IF EXISTS `adm_notice`;
DROP TABLE IF EXISTS `adm_checkin`;
DROP TABLE IF EXISTS `adm_admit`;
DROP TABLE IF EXISTS `adm_score`;
DROP TABLE IF EXISTS `adm_enroll`;
DROP TABLE IF EXISTS `adm_plan`;
DROP TABLE IF EXISTS `emp_dispatch`;
DROP TABLE IF EXISTS `emp_agreement`;
DROP TABLE IF EXISTS `emp_recruit`;
DROP TABLE IF EXISTS `emp_employment`;
DROP TABLE IF EXISTS `emp_intention`;
DROP TABLE IF EXISTS `res_defense`;
DROP TABLE IF EXISTS `res_thesis_topic`;
DROP TABLE IF EXISTS `res_supervisor`;
DROP TABLE IF EXISTS `res_lab`;
DROP TABLE IF EXISTS `res_achievement`;
DROP TABLE IF EXISTS `res_expense`;
DROP TABLE IF EXISTS `res_fund`;
DROP TABLE IF EXISTS `res_project`;
DROP TABLE IF EXISTS `drm_leave_apply`;
DROP TABLE IF EXISTS `stu_checkin`;
DROP TABLE IF EXISTS `drm_bed`;
DROP TABLE IF EXISTS `drm_room`;
DROP TABLE IF EXISTS `drm_building`;
DROP TABLE IF EXISTS `stu_evaluation`;
DROP TABLE IF EXISTS `stu_moral_score`;
DROP TABLE IF EXISTS `stu_psych_assess`;
DROP TABLE IF EXISTS `stu_psych_record`;
DROP TABLE IF EXISTS `stu_aid_work`;
DROP TABLE IF EXISTS `stu_aid_grant`;
DROP TABLE IF EXISTS `stu_aid_family`;
DROP TABLE IF EXISTS `stu_appeal`;
DROP TABLE IF EXISTS `stu_punish`;
DROP TABLE IF EXISTS `stu_award`;
DROP TABLE IF EXISTS `stu_leave`;
DROP TABLE IF EXISTS `stu_attendance`;
DROP TABLE IF EXISTS `stu_class`;
DROP TABLE IF EXISTS `stu_status_change`;
DROP TABLE IF EXISTS `stu_guardian_relation`;
DROP TABLE IF EXISTS `stu_student`;
DROP TABLE IF EXISTS `edu_graduation_check`;
DROP TABLE IF EXISTS `edu_program`;
DROP TABLE IF EXISTS `edu_credit_ledger`;
DROP TABLE IF EXISTS `edu_enrollment`;
DROP TABLE IF EXISTS `edu_course_eval`;
DROP TABLE IF EXISTS `edu_lesson_visit`;
DROP TABLE IF EXISTS `edu_workload`;
DROP TABLE IF EXISTS `edu_textbook`;
DROP TABLE IF EXISTS `edu_score_rule`;
DROP TABLE IF EXISTS `edu_score_item`;
DROP TABLE IF EXISTS `edu_score`;
DROP TABLE IF EXISTS `edu_exam_arrange`;
DROP TABLE IF EXISTS `edu_exam_room`;
DROP TABLE IF EXISTS `edu_exam_plan`;
DROP TABLE IF EXISTS `edu_substitution`;
DROP TABLE IF EXISTS `edu_schedule_change`;
DROP TABLE IF EXISTS `edu_schedule`;
DROP TABLE IF EXISTS `edu_period`;
DROP TABLE IF EXISTS `edu_class_course`;
DROP TABLE IF EXISTS `edu_class`;
DROP TABLE IF EXISTS `edu_course`;
DROP TABLE IF EXISTS `edu_plan`;
DROP TABLE IF EXISTS `edu_term`;
DROP TABLE IF EXISTS `spc_energy_reading`;
DROP TABLE IF EXISTS `spc_booking_apply`;
DROP TABLE IF EXISTS `spc_booking`;
DROP TABLE IF EXISTS `spc_floor_plan`;
DROP TABLE IF EXISTS `spc_space_equip`;
DROP TABLE IF EXISTS `spc_space`;
DROP TABLE IF EXISTS `spc_floor`;
DROP TABLE IF EXISTS `spc_building`;
DROP TABLE IF EXISTS `sys_user_ext`;
DROP TABLE IF EXISTS `sys_tenant_profile`;
DROP TABLE IF EXISTS `sys_template`;
DROP TABLE IF EXISTS `sys_file`;
DROP TABLE IF EXISTS `sys_job`;
DROP TABLE IF EXISTS `sys_code_rule`;
DROP TABLE IF EXISTS `sys_data_scope`;
DROP TABLE IF EXISTS `sys_org_member`;
DROP TABLE IF EXISTS `sys_org`;
DROP TABLE IF EXISTS `sys_campus`;

SET FOREIGN_KEY_CHECKS = 1;

-- ------------------------------------------------------------------------
-- [2/2] SOURCE: sql/school/rollback_school_system_admin.sql
-- ------------------------------------------------------------------------
-- 回滚：schema_school_system_admin.sql
-- 仅删除本次新增的菜单/组件标识/授权关系；
-- school-admin 角色归位（customer_id/sub_code/built_in）与账号标记不自动还原，
-- 因其对应历史偏差，人工按需调整。
-- 模式说明：实际菜单编码为 school-system-account/-role 前缀（含各自按钮行），
-- 旧版回滚误写成 school-sys-*，匹配不到任何行，已修正。
-- 顺带清理早期遗留的 school-system-menu（已下线的菜单授权单页）与
-- school-system-user-*（v2 早期死编码按钮），保持存量库整洁。

DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE sub_code = 'school' AND (
    menu_code LIKE 'school-system-account%'
    OR menu_code LIKE 'school-system-role%'
    OR menu_code LIKE 'school-system-menu%'
    OR menu_code LIKE 'school-system-user-%'
  )
);

-- §3.2 写动作按钮派生行（期 2 写收敛 + 治理按钮种子）：按派生 menu_code 后缀反推，
-- 排除 school-system-% 前缀（那是 §3 的系统管理按钮，随上面段落清理）。
-- 治理按钮（school-sys-<res>-create 等）命中 school-%-<action> 模式，随本段一并清理。
DELETE FROM sys_role_menu WHERE menu_id IN (
  SELECT id FROM sys_menu WHERE sub_code = 'school' AND menu_type = 'BUTTON' AND (
    menu_code LIKE 'school-%-create'
    OR menu_code LIKE 'school-%-update'
    OR menu_code LIKE 'school-%-delete'
  ) AND menu_code NOT LIKE 'school-system-%'
);

DELETE FROM sys_menu WHERE sub_code = 'school' AND (
  menu_code LIKE 'school-system-account%'
  OR menu_code LIKE 'school-system-role%'
  OR menu_code LIKE 'school-system-menu%'
  OR menu_code LIKE 'school-system-user-%'
);

DELETE FROM sys_menu WHERE sub_code = 'school' AND menu_type = 'BUTTON' AND (
  menu_code LIKE 'school-%-create'
  OR menu_code LIKE 'school-%-update'
  OR menu_code LIKE 'school-%-delete'
) AND menu_code NOT LIKE 'school-system-%';

DELETE FROM sys_menu_component WHERE sub_code = 'school' AND component_key IN (
  'SchoolAccountManage', 'SchoolRoleManage', 'SchoolMenuGrant'
);

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';
