<script setup lang="ts">
import type { TaskDetail } from '@/types'
import { fileUrl } from '@/api/client'
import { computed, ref } from 'vue'
import { Download } from 'lucide-vue-next'

const props = defineProps<{ detail: TaskDetail | null }>()
const tab = ref<'preview' | 'recipe' | 'report'>('preview')

const editedUrl = computed(() => {
  if (!props.detail?.files?.edited) return null
  return fileUrl(props.detail.task_id, props.detail.files.edited!)
})
const compareUrl = computed(() => {
  if (!props.detail?.files?.compare) return null
  return fileUrl(props.detail.task_id, props.detail.files.compare!)
})
const xmpUrl = computed(() => {
  if (!props.detail?.files?.xmp) return null
  return fileUrl(props.detail.task_id, props.detail.files.xmp!)
})
const recipeUrl = computed(() => {
  if (!props.detail?.files?.recipe) return null
  return fileUrl(props.detail.task_id, props.detail.files.recipe!)
})
const reportUrl = computed(() => {
  if (!props.detail?.files?.report) return null
  return fileUrl(props.detail.task_id, props.detail.files.report!)
})

const recipeStr = computed(() => {
  if (!props.detail?.recipe) return ''
  return JSON.stringify(props.detail.recipe, null, 2)
})

const reportText = ref<string>('')
async function loadReport() {
  if (!reportUrl.value || reportText.value) return
  const resp = await fetch(reportUrl.value)
  reportText.value = await resp.text()
}
</script>

<template>
  <el-card shadow="never" class="rounded-lg" body-class="!p-0">
    <template #header>
      <div class="flex items-center justify-between">
        <span class="font-medium text-gray-900">输出结果</span>
        <div class="flex items-center gap-2">
          <a
            v-if="xmpUrl"
            :href="xmpUrl"
            download
            class="inline-flex items-center gap-1 rounded border border-gray-200 px-2 py-1 text-xs text-gray-600 hover:bg-gray-50"
          >
            <Download class="h-3 w-3" /> XMP
          </a>
          <a
            v-if="recipeUrl"
            :href="recipeUrl"
            download
            class="inline-flex items-center gap-1 rounded border border-gray-200 px-2 py-1 text-xs text-gray-600 hover:bg-gray-50"
          >
            <Download class="h-3 w-3" /> Recipe
          </a>
        </div>
      </div>
    </template>

    <div class="px-4 pt-2">
      <el-tabs v-model="tab" @tab-change="tab === 'report' && loadReport()">
        <el-tab-pane label="成片预览" name="preview">
          <div class="space-y-3 pb-4">
            <div v-if="!editedUrl && !compareUrl" class="py-10 text-center text-sm text-gray-400">
              任务进行中，结果稍后呈现…
            </div>
            <div v-if="compareUrl" class="space-y-1">
              <div class="text-xs text-gray-500">对比图（左原图 / 右成片）</div>
              <img :src="compareUrl" class="w-full rounded border border-gray-200" />
            </div>
            <div v-if="editedUrl" class="space-y-1">
              <div class="text-xs text-gray-500">成片</div>
              <img :src="editedUrl" class="w-full rounded border border-gray-200" />
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="Recipe" name="recipe">
          <pre v-if="recipeStr" class="max-h-[60vh] overflow-auto rounded bg-gray-50 p-3 text-[12px] leading-relaxed text-gray-800">{{ recipeStr }}</pre>
          <div v-else class="py-10 text-center text-sm text-gray-400">
            等待 Recipe 生成…
          </div>
        </el-tab-pane>

        <el-tab-pane label="报告" name="report">
          <pre v-if="reportText" class="max-h-[60vh] overflow-auto rounded bg-gray-50 p-3 text-[12px] leading-relaxed text-gray-800 whitespace-pre-wrap">{{ reportText }}</pre>
          <div v-else class="py-10 text-center text-sm text-gray-400">
            <el-button v-if="reportUrl" @click="loadReport" link>点击加载</el-button>
            <span v-else>等待报告生成…</span>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>
  </el-card>
</template>
