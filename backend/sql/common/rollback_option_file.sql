-- =============================================================================
-- rollback_option_file.sql
-- 作用：回滚 schema_option_file.sql——删除 sys_option_file 表。
-- 注意：删除前如需保留配置，请先导出：
--       SELECT option_key, content FROM sys_option_file;
-- =============================================================================
USE {{DB_NAME}};

DROP TABLE IF EXISTS sys_option_file;
