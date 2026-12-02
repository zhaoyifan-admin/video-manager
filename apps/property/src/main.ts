import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import Tvue from '@zhaoyifannan/tvue'
import '@zhaoyifannan/tvue/dist/index.css'

import './theme.css'
import App from './App.vue'
import CrudPage from './views/CrudPage.vue'
import DashboardPage from './views/DashboardPage.vue'
import LoginPage from './views/LoginPage.vue'
import ModulePlaceholderPage from './views/ModulePlaceholderPage.vue'
import BillingCrudPage from './views/BillingCrudPage.vue'
import OverduePage from './views/OverduePage.vue'
import PropertyLayout from './layout/PropertyLayout.vue'
import { setUnauthorizedHandler } from './api'
import { i18n } from './locales'
import { useAuthStore } from './stores/auth'
import { useLocaleStore } from './stores/locale'
import { gotoPropertyLogin, propertyHref } from './utils/navigation'

// 登录页与业务布局平级：登录走独立页面，不经过侧栏壳。
// 这样只交付物业子系统给用户时，登录页也能独立使用。
const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: LoginPage,
    meta: { title: '登录', public: true },
  },
  {
    path: '/',
    component: PropertyLayout,
    children: [
      {
        path: '',
        name: 'dashboard',
        component: DashboardPage,
        meta: { title: '经营看板', permission: 'property:dashboard:view' },
      },
      {
        path: 'assets',
        redirect: '/assets/communities',
        meta: { title: '空间档案', permission: 'property:asset:list' },
      },
      {
        path: 'assets/communities',
        name: 'asset-communities',
        component: CrudPage,
        meta: { title: '项目管理', permission: 'property:asset:list', resource: 'communities' },
      },
      {
        path: 'assets/buildings',
        name: 'asset-buildings',
        component: CrudPage,
        meta: { title: '楼栋管理', permission: 'property:asset:list', resource: 'buildings' },
      },
      {
        path: 'assets/units',
        name: 'asset-units',
        component: CrudPage,
        meta: { title: '单元管理', permission: 'property:asset:list', resource: 'units' },
      },
      {
        path: 'assets/rooms',
        name: 'asset-rooms',
        component: CrudPage,
        meta: { title: '房屋管理', permission: 'property:asset:list', resource: 'rooms' },
      },
      {
        path: 'customers',
        redirect: '/customers/owners',
        meta: { title: '客户档案', permission: 'property:customer:list' },
      },
      {
        path: 'customers/owners',
        name: 'customer-owners',
        component: CrudPage,
        meta: { title: '业主/住户', permission: 'property:customer:list', resource: 'owners' },
      },
      {
        path: 'billing',
        redirect: '/billing/items',
        meta: { title: '收费管理', permission: 'property:billing:list' },
      },
      {
        path: 'billing/items',
        name: 'billing-items',
        component: BillingCrudPage,
        meta: { title: '收费项目', permission: 'property:billing:list', resource: 'feeItems' },
      },
      {
        path: 'billing/bills',
        name: 'billing-bills',
        component: BillingCrudPage,
        meta: { title: '账单管理', permission: 'property:billing:list', resource: 'bills' },
      },
      {
        path: 'billing/payments',
        name: 'billing-payments',
        component: BillingCrudPage,
        meta: { title: '收费记录', permission: 'property:billing:list', resource: 'payments' },
      },
      {
        path: 'billing/overdue',
        name: 'billing-overdue',
        component: OverduePage,
        meta: { title: '欠费统计', permission: 'property:billing:list' },
      },
      {
        path: 'repairs',
        name: 'repairs',
        component: ModulePlaceholderPage,
        meta: { title: '报修服务', permission: 'property:repair:list' },
      },
      {
        path: 'equipment',
        name: 'equipment',
        component: ModulePlaceholderPage,
        meta: { title: '设备巡检', permission: 'property:equipment:list' },
      },
      {
        path: 'passes',
        name: 'passes',
        component: ModulePlaceholderPage,
        meta: { title: '通行管理', permission: 'property:pass:list' },
      },
      {
        path: 'notices',
        name: 'notices',
        component: ModulePlaceholderPage,
        meta: { title: '通知与投诉', permission: 'property:notice:list' },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory('/property/'),
  routes,
})

router.beforeEach(async (to) => {
  if (to.meta.public) return true
  const auth = useAuthStore()
  const user = await auth.ensureLoaded()
  if (!user) {
    gotoPropertyLogin(propertyHref(to.fullPath))
    return false
  }
  const required = to.meta.permission as string | undefined
  if (required && user.role !== 'admin' && !user.permissions.includes('*') && !user.permissions.includes(required)) {
    if (to.name === 'dashboard') return false
    return { name: 'dashboard' }
  }
  return true
})

setUnauthorizedHandler(() => {
  useAuthStore().resetAuth()
  // 登录页自身的 401（例如验证码接口过期）不应造成重定向循环。
  if (router.currentRoute.value.name === 'login') return
  gotoPropertyLogin()
})

// 子系统沿用平台深色界面；Element Plus 暗色变量依赖 html.dark。
document.documentElement.classList.add('dark')

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
app.use(ElementPlus)
app.use(Tvue)
app.use(i18n)
app.use(router)
useLocaleStore().init()
app.mount('#app')
