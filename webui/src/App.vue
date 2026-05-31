<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { computed } from 'vue'
import { Camera, Upload, Clock } from 'lucide-vue-next'

const route = useRoute()
const navItems = [
  { to: '/', label: '新建任务', icon: Upload },
  { to: '/history', label: '历史任务', icon: Clock },
]
const activePath = computed(() => {
  if (route.path.startsWith('/history')) return '/history'
  if (route.path.startsWith('/tasks/')) return '/history'
  return '/'
})
</script>

<template>
  <div class="flex h-full w-full bg-gray-50">
    <!-- Sider -->
    <aside class="flex w-60 shrink-0 flex-col border-r border-gray-200 bg-white">
      <div class="flex items-center gap-2 px-5 py-4 border-b border-gray-200">
        <Camera class="h-5 w-5 text-blue-600" />
        <span class="text-base font-semibold text-gray-900">Photo Agent</span>
      </div>
      <nav class="flex-1 px-3 py-4 space-y-1">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors"
          :class="
            activePath === item.to
              ? 'bg-blue-50 text-blue-700 font-medium'
              : 'text-gray-700 hover:bg-gray-100'
          "
        >
          <component :is="item.icon" class="h-4 w-4" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
      <div class="px-5 py-3 border-t border-gray-200 text-xs text-gray-500">
        本地工具 · v0.1.0
      </div>
    </aside>

    <!-- Main -->
    <main class="flex-1 overflow-auto">
      <RouterView />
    </main>
  </div>
</template>
