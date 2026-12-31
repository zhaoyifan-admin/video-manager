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
