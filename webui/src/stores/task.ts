import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { SseLlm, StageName, StageState, TaskDetail } from '@/types'

const STAGES: StageName[] = ['analyzer', 'planner', 'executor', 'reporter']

function emptyStages(): StageState[] {
  return STAGES.map((s) => ({ stage: s, status: 'pending', duration_ms: null, message: null }))
}

export const useTaskStore = defineStore('task', () => {
  const detail = ref<TaskDetail | null>(null)
  const stages = ref<StageState[]>(emptyStages())
  const llmEntries = ref<SseLlm[]>([])
  const status = ref<TaskDetail['status']>('pending')
  const errorMsg = ref<string | null>(null)
  const sseAlive = ref(false)
  const lastPingAt = ref<number | null>(null)

  function reset() {
    detail.value = null
    stages.value = emptyStages()
    llmEntries.value = []
    status.value = 'pending'
    errorMsg.value = null
    sseAlive.value = false
    lastPingAt.value = null
  }

  function applyDetail(d: TaskDetail) {
    detail.value = d
    if (d.stages?.length) {
      // 把后端返回的 stages 合并到本地 STAGES 顺序
      const map = new Map(d.stages.map((s) => [s.stage, s]))
      stages.value = STAGES.map((name) => map.get(name) ?? {
        stage: name,
        status: 'pending',
        duration_ms: null,
        message: null,
      })
    }
    status.value = d.status
    errorMsg.value = d.error
  }

  function applyProgress(stage: StageName, statusVal: 'start' | 'done' | 'error', duration_ms: number | null, message: string | null) {
    const target = stages.value.find((s) => s.stage === stage)
    if (!target) return
    target.status = statusVal === 'start' ? 'running' : statusVal === 'done' ? 'done' : 'error'
    if (duration_ms != null) target.duration_ms = duration_ms
    if (message) target.message = message
    if (statusVal === 'start') status.value = 'running'
  }

  function pushLlm(entry: SseLlm) {
    llmEntries.value = [entry, ...llmEntries.value].slice(0, 50)
  }

  function markDone() {
    status.value = 'done'
  }

  function markError(msg: string) {
    status.value = 'error'
    errorMsg.value = msg
  }

  return {
    detail,
    stages,
    llmEntries,
    status,
    errorMsg,
    sseAlive,
    lastPingAt,
    reset,
    applyDetail,
    applyProgress,
    pushLlm,
    markDone,
    markError,
  }
})
