import { t } from '@/locales'
import type { RouteRecordRaw } from 'vue-router'
import LoginPage from '../views/LoginPage.vue'
import SchoolLayout from '../layout/SchoolLayout.vue'
import Forbidden from '../views/error/Forbidden.vue'
import NotFound from '../views/error/NotFound.vue'

// 登录页与业务布局平级（standalone），业务页全部由后端菜单 + componentPath 动态注册。
export const staticRoutes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: LoginPage,
    meta: { title: t('登录'), public: true },
  },
  {
    path: '/',
    name: 'school',
    component: SchoolLayout,
    redirect: '/dashboard',
    meta: { title: t('校务平台') },
    children: [],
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
