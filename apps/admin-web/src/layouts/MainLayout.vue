<template>
  <el-container class="app-shell">
    <el-header class="app-header">
      <div class="brand">
        <el-icon class="brand-icon"><Coin /></el-icon>
        <span>信创数据库智能故障诊断及修复平台</span>
      </div>
      <div class="header-actions">
        <el-input class="global-search" placeholder="全局搜索" clearable />
        <el-badge v-if="notificationStore.unreadCount > 0" :value="notificationBadgeValue" class="notification-badge">
          <el-button :icon="Bell" circle @click="$router.push('/notifications')" />
        </el-badge>
        <el-button v-else :icon="Bell" circle @click="$router.push('/notifications')" />
        <el-popover
          v-model:visible="accountMenuOpen"
          trigger="click"
          placement="bottom-end"
          role="dialog"
          :width="224"
          :show-arrow="false"
          :persistent="false"
          :popper-style="{ padding: '4px', maxWidth: 'calc(100vw - 24px)' }"
          @after-enter="accountMenu?.focus({ preventScroll: true })"
          @after-leave="restoreAccountMenuFocus"
        >
          <template #reference>
            <el-button ref="accountMenuButton" class="user-button" aria-haspopup="dialog" :aria-expanded="accountMenuOpen">
              <el-avatar :src="userStore.avatarUrl" :size="24">{{ userInitial }}</el-avatar>
              {{ userStore.realName || '管理员' }}
              <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </el-button>
          </template>
          <nav ref="accountMenu" class="account-menu" aria-label="账号菜单" tabindex="-1" @keydown.esc.stop="dismissAccountMenu">
            <AccountMenuItem v-for="menu in accountMenus" :key="menu.id" :menu="menu" @navigate="accountMenuOpen = false" />
            <div :class="{ 'account-menu-divider': accountMenus.length }">
              <RouterLink class="account-menu-item" to="/profile" @click="accountMenuOpen = false">个人中心</RouterLink>
              <button v-if="canPublishAnnouncement" class="account-menu-item" type="button" @click="openAnnouncementEditor">发布公告</button>
            </div>
            <div class="account-menu-divider">
              <button class="account-menu-item" type="button" @click="handleLogout">退出登录</button>
            </div>
          </nav>
        </el-popover>
      </div>
    </el-header>

    <el-container class="app-body">
      <el-aside width="240px" class="app-sidebar">
        <el-menu :default-active="$route.path" router class="side-menu">
          <DynamicMenuItem v-for="menu in sidebarMenus" :key="menu.id" :menu="menu" />
        </el-menu>
      </el-aside>

      <div class="app-content">
        <section v-if="announcement" class="announcement-bar" aria-label="系统公告" aria-live="polite">
          <div class="announcement-item">
            <el-icon aria-hidden="true"><Histogram /></el-icon>
            <span>{{ announcement.firstMessage }}</span>
          </div>
          <div v-if="announcement.secondMessage" class="announcement-item">
            <el-icon aria-hidden="true"><Clock /></el-icon>
            <span>{{ announcement.secondMessage }}</span>
          </div>
        </section>
        <el-main class="app-main">
          <router-view />
        </el-main>
      </div>
    </el-container>

    <el-dialog
      v-if="canPublishAnnouncement"
      v-model="announcementEditorOpen"
      title="发布公告"
      width="520px"
      append-to-body
      :close-on-click-modal="!publishingAnnouncement"
      :close-on-press-escape="!publishingAnnouncement"
      :show-close="!publishingAnnouncement"
    >
      <el-form label-position="top">
        <el-form-item label="第一段公告" required>
          <el-input v-model="announcementDraft.firstMessage" type="textarea" :rows="2" :maxlength="160" show-word-limit />
        </el-form-item>
        <el-form-item label="第二段公告（选填）">
          <el-input v-model="announcementDraft.secondMessage" type="textarea" :rows="2" :maxlength="160" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="publishingAnnouncement" @click="announcementEditorOpen = false">取消</el-button>
        <el-button
          type="primary"
          :loading="publishingAnnouncement"
          :disabled="!announcementDraft.firstMessage.trim()"
          @click="saveAnnouncement"
        >发布</el-button>
      </template>
    </el-dialog>
  </el-container>
</template>

<script setup lang="ts">
import {
  ArrowDown,
  Bell,
  Clock,
  Coin,
  Histogram
} from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useNotificationStore } from '@/stores/notification'
import { getCurrentUser, logoutApi } from '@/api/modules/auth'
import { computed, nextTick, onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage, ElPopover, type ButtonInstance } from 'element-plus'
import 'element-plus/es/components/popover/style/css'
import { getAnnouncement, publishAnnouncement, type AnnouncementContent } from '@/api/modules/system'
import AccountMenuItem from '@/components/AccountMenuItem.vue'
import DynamicMenuItem from '@/components/DynamicMenuItem.vue'
import { getVisibleMenus } from '@/utils/navigation'

const router = useRouter()
const userStore = useUserStore()
const notificationStore = useNotificationStore()
const visibleMenus = computed(() => getVisibleMenus(userStore.menus))
const accountMenuPermissions = new Set(['ledger:view', 'dashboard:view', 'system:view'])
const accountMenus = computed(() => visibleMenus.value.filter((item) => accountMenuPermissions.has(item.permissionCode ?? '')))
const sidebarMenus = computed(() => visibleMenus.value.filter((item) => !accountMenus.value.includes(item)))
const accountMenuOpen = ref(false)
const accountMenu = ref<HTMLElement>()
const accountMenuButton = ref<ButtonInstance>()
let returnFocusToAccountButton = false
const notificationBadgeValue = computed(() => notificationStore.unreadCount > 99 ? '99+' : notificationStore.unreadCount)
const userInitial = computed(() => (userStore.realName || userStore.username || '管').slice(0, 1))

const canPublishAnnouncement = computed(() => userStore.hasAnyRole(['admin']))
const announcement = ref<AnnouncementContent>()
const announcementEditorOpen = ref(false)
const publishingAnnouncement = ref(false)
const announcementDraft = reactive<AnnouncementContent>({ firstMessage: '', secondMessage: '' })
let announcementRefreshTimer: number
let announcementRevision = 0

async function refreshAnnouncement() {
  const revision = announcementRevision
  try {
    const content = await getAnnouncement()
    if (revision === announcementRevision &&
        (content.firstMessage !== announcement.value?.firstMessage ||
          content.secondMessage !== announcement.value?.secondMessage)) {
      announcement.value = content
    }
  } catch {
    // Keep the previously loaded announcement when a refresh fails.
  }
}

function openAnnouncementEditor() {
  accountMenuOpen.value = false
  announcementDraft.firstMessage = announcement.value?.firstMessage ?? ''
  announcementDraft.secondMessage = announcement.value?.secondMessage ?? ''
  announcementEditorOpen.value = true
}

function dismissAccountMenu() {
  returnFocusToAccountButton = true
  accountMenuOpen.value = false
}

function restoreAccountMenuFocus() {
  if (returnFocusToAccountButton) {
    returnFocusToAccountButton = false
    void nextTick(() => accountMenuButton.value?.ref?.focus({ preventScroll: true }))
  }
}

async function saveAnnouncement() {
  const firstMessage = announcementDraft.firstMessage.trim()
  if (!firstMessage || publishingAnnouncement.value) return

  publishingAnnouncement.value = true
  try {
    const content = await publishAnnouncement({
      firstMessage,
      secondMessage: announcementDraft.secondMessage.trim()
    })
    announcementRevision += 1
    announcement.value = content
    announcementEditorOpen.value = false
    ElMessage.success('公告已发布')
  } catch {
    // The shared client displays the error and the draft stays open.
  } finally {
    publishingAnnouncement.value = false
  }
}

async function handleLogout() {
  accountMenuOpen.value = false
  await logoutApi().catch(() => undefined)
  notificationStore.clear()
  userStore.logout()
  router.push('/login')
}

onMounted(() => {
  refreshCurrentSession()
  notificationStore.refreshUnreadCount().catch(() => undefined)
  void refreshAnnouncement()
  announcementRefreshTimer = window.setInterval(() => {
    if (!document.hidden && !publishingAnnouncement.value) void refreshAnnouncement()
  }, 30_000)
})

onUnmounted(() => window.clearInterval(announcementRefreshTimer))

async function refreshCurrentSession() {
  try {
    const user = await getCurrentUser()
    userStore.setUser({
      id: user.id,
      username: user.username,
      realName: user.realName,
      avatarUrl: user.avatarUrl || '',
      department: user.department || '',
      phone: user.phone || '',
      email: user.email || '',
      roles: user.roles,
      menus: user.menus,
      permissions: user.permissions
    })
  } catch {
    notificationStore.clear()
    userStore.logout()
    router.push('/login')
  }
}
</script>

<style scoped>
.account-menu {
  max-height: min(420px, calc(100dvh - 80px));
  overflow: auto;
}

.account-menu :deep(.account-menu-item) {
  display: block;
  width: 100%;
  box-sizing: border-box;
  padding: 8px 12px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--el-text-color-regular);
  font: inherit;
  font-size: 14px;
  line-height: 20px;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
}

.account-menu :deep(summary.account-menu-item) {
  display: list-item;
  list-style-position: inside;
}

.account-menu :deep(.account-menu-item:hover),
.account-menu :deep(.account-menu-item.router-link-active) {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.account-menu :deep(.account-menu-children) {
  padding-inline-start: 16px;
}

.account-menu-divider {
  margin-top: 4px;
  padding-top: 4px;
  border-top: 1px solid var(--el-border-color-lighter);
}

.app-content {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.announcement-bar {
  display: flex;
  align-items: center;
  flex: 0 0 auto;
  min-height: 46px;
  margin: 8px 20px 0;
  padding: 10px 20px;
  background: #eaf2ff;
  border: 1px solid #e0eafd;
  border-radius: 8px;
  color: #263d65;
  font-size: 14px;
  line-height: 1.55;
}

.announcement-bar + .app-main {
  padding-block-start: 0;
}

.announcement-item {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.announcement-item + .announcement-item {
  margin-inline-start: 36px;
  padding-inline-start: 34px;
  border-inline-start: 1px solid #aebfda;
}

.announcement-item .el-icon {
  flex: 0 0 auto;
  color: #274e8c;
  font-size: 18px;
}
</style>
