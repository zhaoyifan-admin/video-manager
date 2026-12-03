import { t } from '@/locales'
import type { RouteRecordRaw } from 'vue-router'
import LoginPage from '../views/LoginPage.vue'
import PropertyLayout from '../layout/PropertyLayout.vue'
import Forbidden from '../views/error/Forbidden.vue'
import NotFound from '../views/error/NotFound.vue'
import CrudPage from '../views/CrudPage.vue'
import BillingCrudPage from '../views/BillingCrudPage.vue'
import OverduePage from '../views/OverduePage.vue'
import DashboardPage from '../views/DashboardPage.vue'

// 静态路由：登录页与业务布局平级；细粒度资源页不在后端菜单里，作为布局的静态子路由保留。
export const staticRoutes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: LoginPage,
    meta: { title: t('登录'), public: true },
  },
  {
    path: '/',
    name: 'property',
    component: PropertyLayout,
    // 菜单经营看板的 route_path 转换后为 /dashboard，根路径重定向过去，
    // 使 route.path 与菜单 index 一致（高亮、面包屑、tabs 都能命中）。
    redirect: '/dashboard',
    meta: { title: t('物业管理') },
    children: [
      // 首页：经营看板固定为由静态提供，动态菜单同步时跳过 property-dashboard。
      {
        path: 'dashboard',
        name: 'dashboard',
        component: DashboardPage,
        meta: { title: t('经营看板'), permission: 'property:dashboard:view' },
      },
      // 空间档案的细分资源：菜单只登记 communities，其余靠路由直达。
      { path: 'assets/buildings', name: 'asset-buildings', component: CrudPage, meta: { title: t('楼栋管理'), permission: 'property:asset:list', resource: 'buildings' } },
      { path: 'assets/units', name: 'asset-units', component: CrudPage, meta: { title: t('单元管理'), permission: 'property:asset:list', resource: 'units' } },
      { path: 'assets/rooms', name: 'asset-rooms', component: CrudPage, meta: { title: t('房屋管理'), permission: 'property:asset:list', resource: 'rooms' } },
      // 收费的细分资源：菜单只登记收费项目（items），其余靠路由直达。
      { path: 'billing/bills', name: 'billing-bills', component: BillingCrudPage, meta: { title: t('账单管理'), permission: 'property:billing:list', resource: 'bills' } },
      { path: 'billing/payments', name: 'billing-payments', component: BillingCrudPage, meta: { title: t('收费记录'), permission: 'property:billing:list', resource: 'payments' } },
      { path: 'billing/overdue', name: 'billing-overdue', component: OverduePage, meta: { title: t('欠费统计'), permission: 'property:billing:list' } },
    ],
  },
  {
    path: '/403',
    name: 'forbidden',
    component: Forbidden,
    meta: { title: t('无权限'), public: true },
  },
  {
    path: '/404',
    name: 'not-found',
    component: NotFound,
    meta: { title: t('页面不存在'), public: true },
  },
]

export const globalFallbackRoute: RouteRecordRaw = {
  path: '/:pathMatch(.*)*',
  name: 'not-found-catch-all',
  component: NotFound,
  meta: { title: t('页面不存在'), public: true },
}
