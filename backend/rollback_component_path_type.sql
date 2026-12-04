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
