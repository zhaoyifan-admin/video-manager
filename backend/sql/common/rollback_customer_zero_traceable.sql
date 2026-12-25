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
