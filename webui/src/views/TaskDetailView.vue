<script setup lang="ts">
import { onMounted, onBeforeUnmount, watch, computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Wifi, WifiOff } from 'lucide-vue-next'

import { getTask } from '@/api/client'
import { subscribeTaskEvents, type SseHandle } from '@/api/sse'
import { useTaskStore } from '@/stores/task'
import PipelineStepper from '@/components/PipelineStepper.vue'
import LlmCallList from '@/components/LlmCallList.vue'
import ResultPanel from '@/components/ResultPanel.vue'

const route = useRoute()
const router = useRouter()
const store = useTaskStore()
const { detail, stages, llmEntries, status, errorMsg, sseAlive } = storeToRefs(store)

const taskId = computed(() => String(route.params.id))
let sse: SseHandle | null = null
const refreshAfterDoneTimer = ref<number | null>(null)

async function refreshDetail() {
  try {
    const d = await getTask(taskId.value)
    store.applyDetail(d)
  } catch (err: any) {
    if (err?.response?.status === 404) {
      ElMessage.error('任务不存在')
      router.replace('/history')
    }
  }
}

function attachSse() {
  if (sse) return
  sse = subscribeTaskEvents(taskId.value, {
    onProgress(e) {
      store.applyProgress(e.stage, e.status, e.duration_ms, e.message)
    },
    onLlm(e) {
      store.pushLlm(e)
    },
    async onDone() {
      store.markDone()
      sseAlive.value = false
      // done 后重新拉一次详情，把 files / recipe 同步上来
      await refreshDetail()
    },
    onError(e) {
      store.markError(e.error || '任务失败')
      sseAlive.value = false
    },
    onPing() {
      sseAlive.value = true
      store.lastPingAt = Date.now()
    },
    onConnectionError() {
      sseAlive.value = false
    },
  })
  sseAlive.value = true
}

function detachSse() {
  sse?.close()
  sse = null
  sseAlive.value = false
}

onMounted(async () => {
  store.reset()
  await refreshDetail()
  if (status.value === 'pending' || status.value === 'running' || detail.value === null) {
    attachSse()
  } else {
    // 已 done/error：从历史回放 llm.jsonl —— 暂用一次性获取，未来可加 /api/tasks/{id}/llm
  }
})

watch(taskId, async () => {
  detachSse()
  store.reset()
  await refreshDetail()
  if (status.value === 'pending' || status.value === 'running') attachSse()
})

onBeforeUnmount(() => {
  detachSse()
  if (refreshAfterDoneTimer.value) clearTimeout(refreshAfterDoneTimer.value)
})

const statusText = computed(() => {
  switch (status.value) {
    case 'pending': return '排队中'
    case 'running': return '处理中'
    case 'done': return '完成'
    case 'error': return '失败'
  }
  return ''
})
const statusClass = computed(() => {
  switch (status.value) {
    case 'pending': return 'bg-gray-100 text-gray-700'
    case 'running': return 'bg-blue-100 text-blue-700 animate-pulse'
    case 'done': return 'bg-green-100 text-green-700'
    case 'error': return 'bg-red-100 text-red-700'
  }
  return ''
})
</script>

<template>
  <div class="p-6">
    <!-- 顶部 -->
    <div class="mb-4 flex items-center gap-3">
      <el-button link @click="router.back()">
        <ArrowLeft class="h-4 w-4" /> 返回
      </el-button>
      <div class="text-base font-semibold text-gray-900">
        {{ detail?.image_name || taskId }}
      </div>
      <span
        class="rounded px-2 py-0.5 text-xs"
        :class="statusClass"
      >{{ statusText }}</span>
      <span v-if="detail?.style" class="text-sm text-gray-500">
        风格：<span class="font-medium text-gray-700">{{ detail.style }}</span>
      </span>
      <span class="ml-auto flex items-center gap-1 text-xs text-gray-500">
        <component :is="sseAlive ? Wifi : WifiOff" class="h-3.5 w-3.5" />
        {{ sseAlive ? 'SSE 在线' : '未连接' }}
      </span>
    </div>

    <!-- Stepper -->
    <PipelineStepper :stages="stages" class="mb-4" />

    <!-- 错误提示 -->
    <el-alert
      v-if="errorMsg"
      type="error"
      :title="errorMsg"
      show-icon
      :closable="false"
      class="mb-4"
    />

    <!-- 主体两栏 -->
    <div class="grid grid-cols-1 gap-4 lg:grid-cols-5">
      <div class="lg:col-span-3">
        <ResultPanel :detail="detail" />
      </div>
      <div class="lg:col-span-2">
        <LlmCallList :entries="llmEntries" />
      </div>
    </div>
  </div>
</template>
