import type { AuthMenuItem } from '@/api/modules/auth'

export const FALLBACK_ROUTE = '/profile'

export function getVisibleMenus(menus?: AuthMenuItem[] | null): AuthMenuItem[] {
  return (menus ?? []).filter((menu) => menu.menuType === 'MENU' && menu.visible === 1 && menu.status === 'ENABLED')
}

export function findFirstAccessibleRoute(menus: AuthMenuItem[] = []): string {
  for (const menu of getVisibleMenus(menus)) {
    if (menu.routePath) {
      return menu.routePath
    }
    const childRoute = findFirstAccessibleRoute(menu.children || [])
    if (childRoute) {
      return childRoute
    }
  }
  return ''
}

export function resolveHomeRoute(menus: AuthMenuItem[] = []): string {
  return findFirstAccessibleRoute(menus) || FALLBACK_ROUTE
}
