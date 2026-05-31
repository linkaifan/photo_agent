<script setup lang="ts">
import type { SseLlm } from '@/types'
import { ref, computed } from 'vue'
import { ChevronDown, ChevronRight } from 'lucide-vue-next'

const props = defineProps<{ entry: SseLlm; index: number }>()

const expanded = ref(false)

function fmtMs(ms: number | null | undefined) {
  if (ms == null) return '-'
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(2)}s`
}

const usage = computed(() => {
  return props.entry?.response?.usage ?? null
})

const assistantText = computed<string>(() => {
  const choices = props.entry?.response?.choices
  if (!choices || !choices.length) return ''
  return choices[0]?.message?.content ?? ''
})

const requestPreview = computed(() => {
  const msgs = props.entry?.request?.messages ?? []
  // 提取 user 文本部分（去掉 image base64）便于浏览
  return msgs.map((m: any) => {
    if (typeof m.content === 'string') return { role: m.role, content: m.content }
    const parts = (m.content ?? []).map((p: any) => {
      if (p.type === 'image_url') {
        const url = p.image_url?.url ?? ''
        return { type: 'image', preview: url.length > 60 ? url.slice(0, 60) + '…' : url }
      }
      return p
    })
    return { role: m.role, content: parts }
  })
})

const hasError = computed(() => !!props.entry.error)
</script>

<template>
  <div
    class="rounded-md border bg-white px-3 py-2 text-sm shadow-sm transition-shadow hover:shadow"
    :class="hasError ? 'border-red-300' : 'border-gray-200'"
  >
    <!-- 头部 -->
    <div class="flex cursor-pointer items-center gap-2" @click="expanded = !expanded">
      <component :is="expanded ? ChevronDown : ChevronRight" class="h-4 w-4 text-gray-500 shrink-0" />
      <span class="font-mono text-[11px] text-gray-400 shrink-0">#{{ index + 1 }}</span>
      <span
        class="rounded bg-blue-50 px-1.5 py-0.5 font-mono text-[11px] text-blue-700 shrink-0"
      >{{ entry.stage }}</span>
      <span class="truncate text-gray-700">{{ entry.model }}</span>
      <span class="ml-auto flex items-center gap-2 text-[11px] text-gray-500 shrink-0">
        <span>{{ fmtMs(entry.duration_ms) }}</span>
        <span v-if="usage">{{ usage.total_tokens }} tok</span>
        <span v-if="hasError" class="rounded bg-red-100 px-1.5 py-0.5 text-red-700">err</span>
      </span>
    </div>

    <!-- 详情 -->
    <div v-if="expanded" class="mt-2 space-y-2">
      <div v-if="hasError" class="rounded bg-red-50 px-2 py-1 text-xs text-red-700">
        {{ entry.error }}
      </div>
      <div>
        <div class="text-[11px] uppercase tracking-wide text-gray-500 mb-1">Assistant Output</div>
        <pre class="max-h-72 overflow-auto rounded bg-gray-50 p-2 text-[12px] leading-relaxed text-gray-800 whitespace-pre-wrap break-words">{{ assistantText || '(empty)' }}</pre>
      </div>
      <details>
        <summary class="cursor-pointer text-[11px] uppercase tracking-wide text-gray-500">
          Request messages（图片 base64 已脱敏）
        </summary>
        <pre class="mt-1 max-h-60 overflow-auto rounded bg-gray-50 p-2 text-[12px] text-gray-700">{{ JSON.stringify(requestPreview, null, 2) }}</pre>
      </details>
      <details v-if="usage">
        <summary class="cursor-pointer text-[11px] uppercase tracking-wide text-gray-500">Usage</summary>
        <pre class="mt-1 rounded bg-gray-50 p-2 text-[12px] text-gray-700">{{ JSON.stringify(usage, null, 2) }}</pre>
      </details>
    </div>
  </div>
</template>
