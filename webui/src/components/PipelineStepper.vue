<script setup lang="ts">
import type { StageState } from '@/types'
import { computed } from 'vue'

const props = defineProps<{ stages: StageState[] }>()

const STAGE_LABELS: Record<string, string> = {
  analyzer: '诊断',
  planner: '规划',
  executor: '执行+自愈',
  reporter: '出片+报告',
}

const activeIdx = computed(() => {
  // Element Steps 只接受单个 active；找第一个 running，否则最后一个 done 的下一个
  const idx = props.stages.findIndex((s) => s.status === 'running')
  if (idx >= 0) return idx
  // 全部 done
  const lastDone = props.stages.map((s, i) => (s.status === 'done' ? i : -1)).filter((x) => x >= 0).pop() ?? -1
  return lastDone + 1
})

function statusType(status: StageState['status']) {
  if (status === 'done') return 'success'
  if (status === 'running') return 'process'
  if (status === 'error') return 'error'
  return 'wait'
}

function fmt(ms: number | null) {
  if (ms == null) return ''
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(2)}s`
}
</script>

<template>
  <el-card shadow="never" class="rounded-lg">
    <el-steps :active="activeIdx" finish-status="success" align-center>
      <el-step
        v-for="(s, i) in stages"
        :key="i"
        :title="STAGE_LABELS[s.stage] ?? s.stage"
        :status="statusType(s.status)"
        :description="s.duration_ms != null ? fmt(s.duration_ms) : (s.message ?? '')"
      />
    </el-steps>
  </el-card>
</template>
