-- ========================================================================
-- 回滚脚本 · 平台（主系统）（main）
-- 由 backend/install/build_bundles.py 依据 catalog.py 生成，请勿手工编辑。
-- 说明：统一登录、动态菜单、RBAC、多客户与审计；公共基线已建立全部基础表
-- 执行顺序：按本文件自上而下（已按前滚逆序排列）
-- 目标库：video_manager（全部源脚本幂等，可重复执行）
-- ========================================================================

-- ------------------------------------------------------------------------
-- [1/2] SOURCE: sql/main/rollback_blind_box_catalog.sql
-- ------------------------------------------------------------------------
-- =====================================================================
-- rollback_blind_box_catalog.sql
-- 回滚 schema_blind_box_catalog.sql：移除「盲盒图鉴」菜单、授权、组件登记与数据源表
-- 幂等，可重复执行；源数据 backend/data/blind_box_catalog.json 不自动删除
-- =====================================================================
USE video_manager;

DELETE FROM sys_role_menu
 WHERE menu_id IN (
   SELECT id FROM sys_menu
    WHERE menu_code IN ('blind-box-catalog', 'catalog-popmart', 'catalog-tntspace',
                        'catalog-popmart-manage', 'catalog-tntspace-manage')
 );

DELETE FROM sys_menu
 WHERE menu_code IN ('blind-box-catalog', 'catalog-popmart', 'catalog-tntspace',
                     'catalog-popmart-manage', 'catalog-tntspace-manage');

DELETE FROM sys_menu_component
 WHERE sub_code = 'main'
   AND component_key IN ('PopmartCatalogPage', 'TntspaceCatalogPage');

DROP TABLE IF EXISTS catalog_wishlist;
DROP TABLE IF EXISTS catalog_ownership;
DROP TABLE IF EXISTS catalog_style;
DROP TABLE IF EXISTS catalog_series;

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
 WHERE config_key = 'permission_version';

-- ------------------------------------------------------------------------
-- [2/2] SOURCE: sql/main/rollback_log_clear.sql
-- ------------------------------------------------------------------------
-- 回滚 schema_log_clear.sql：删除三个清空权限按钮及其授权关联，递增权限版本号。
-- 幂等，可重复执行。执行：mysql -u<user> -p<db> < backend/sql/main/rollback_log_clear.sql

DELETE rm FROM sys_role_menu rm
JOIN sys_menu m ON m.id = rm.menu_id
WHERE m.menu_code IN ('log-operation-clear', 'log-login-clear', 'log-exception-clear');

DELETE FROM sys_menu
WHERE menu_code IN ('log-operation-clear', 'log-login-clear', 'log-exception-clear');

UPDATE sys_config SET config_value = CAST(config_value AS UNSIGNED) + 1
WHERE config_key = 'permission_version';
