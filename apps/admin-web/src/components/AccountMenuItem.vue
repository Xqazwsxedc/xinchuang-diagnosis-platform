<template>
  <details v-if="children.length">
    <summary class="account-menu-item">{{ menu.menuName }}</summary>
    <div class="account-menu-children">
      <AccountMenuItem v-for="child in children" :key="child.id" :menu="child" @navigate="emit('navigate')" />
    </div>
  </details>
  <RouterLink v-else-if="menu.routePath" class="account-menu-item" :to="menu.routePath" @click="emit('navigate')">
    {{ menu.menuName }}
  </RouterLink>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AuthMenuItem } from '@/api/modules/auth'
import { getVisibleMenus } from '@/utils/navigation'

const props = defineProps<{ menu: AuthMenuItem }>()
const emit = defineEmits<{ navigate: [] }>()
const children = computed(() => getVisibleMenus(props.menu.children))
</script>
