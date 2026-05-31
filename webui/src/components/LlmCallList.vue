<script setup lang="ts">
import type { SseLlm } from '@/types'
import LlmCallCard from './LlmCallCard.vue'

defineProps<{ entries: SseLlm[] }>()
</script>

<template>
  <el-card shadow="never" class="h-full rounded-lg" body-class="!p-3">
    <template #header>
      <div class="flex items-center justify-between">
        <span class="font-medium text-gray-900">LLM 调用</span>
        <span class="text-xs text-gray-500">{{ entries.length }} 条</span>
      </div>
    </template>
    <div v-if="!entries.length" class="py-10 text-center text-sm text-gray-400">
      暂无调用，等待任务运行…
    </div>
    <div v-else class="space-y-2">
      <LlmCallCard
        v-for="(e, i) in entries"
        :key="`${e.ts}-${i}`"
        :entry="e"
        :index="entries.length - 1 - i"
      />
    </div>
  </el-card>
</template>
