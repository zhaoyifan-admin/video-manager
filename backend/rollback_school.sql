-- 校务平台回滚：删除业务表与所有 seed（不可恢复业务数据，执行前请备份）
-- 执行：mysql -u<user> -p<db> < backend/rollback_school.sql
-- 回滚后需重启 5000 端口 Flask。

DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.id = rm.menu_id WHERE m.sub_code = 'school';

DELETE i FROM sys_i18n_en_us_menu i
JOIN sys_menu m ON m.id = i.ref_id WHERE m.sub_code = 'school';

DELETE FROM sys_menu WHERE sub_code = 'school';
DELETE FROM sys_menu_component WHERE sub_code = 'school';
DELETE FROM sys_customer_subsystem WHERE sub_code = 'school';
DELETE FROM sys_subsystem WHERE sub_code = 'school';

DROP TABLE IF EXISTS school_schedule_change;
DROP TABLE IF EXISTS school_schedule_person;
DROP TABLE IF EXISTS school_schedule;
DROP TABLE IF EXISTS school_course;
DROP TABLE IF EXISTS school_period;
DROP TABLE IF EXISTS school_regulation_version;
DROP TABLE IF EXISTS school_regulation;
DROP TABLE IF EXISTS school_notice_read;
DROP TABLE IF EXISTS school_notice_audience;
DROP TABLE IF EXISTS school_notice;
DROP TABLE IF EXISTS school_parent_student;
DROP TABLE IF EXISTS school_org_member;
DROP TABLE IF EXISTS school_term;
DROP TABLE IF EXISTS school_org;
DROP TABLE IF EXISTS school_feature;
DROP TABLE IF EXISTS school_profile;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key IN ('permission_version', 'config_version');
