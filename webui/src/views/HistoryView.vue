<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { RefreshCw } from 'lucide-vue-next'

import { listTasks, fileUrl } from '@/api/client'
import type { TaskBrief } from '@/types'

const router = useRouter()
const tasks = ref<TaskBrief[]>([])
const loading = ref(false)

async function refresh() {
  loading.value = true
  try {
    tasks.value = await listTasks()
  } catch (err) {
    console.error(err)
    ElMessage.error('加载历史任务失败')
  } finally {
    loading.value = false
  }
}

onMounted(refresh)

function go(t: TaskBrief) {
  router.push({ name: 'task-detail', params: { id: t.task_id } })
}

function thumb(t: TaskBrief): string | null {
  if (!t.has_edited) return null
  // 直接拿 edited.jpg 作为缩略图（浏览器会下采样）
  // 文件名是 <stem>_edited.jpg；从 image_name 反推 stem
  const stem = t.image_name.replace(/\.(jpg|jpeg)$/i, '')
  return fileUrl(t.task_id, `${stem}_edited.jpg`)
}

const STATUS_TYPES: Record<string, string> = {
  pending: 'info',
  running: 'warning',
  done: 'success',
  error: 'danger',
}
</script>

<template>
  <div class="p-6">
    <div class="mb-4 flex items-center justify-between">
      <h1 class="text-base font-semibold text-gray-900">历史任务</h1>
      <el-button :loading="loading" @click="refresh">
        <RefreshCw class="mr-1 h-4 w-4" /> 刷新
      </el-button>
    </div>

    <el-card shadow="never" class="rounded-lg">
      <el-table :data="tasks" stripe v-loading="loading" empty-text="暂无任务">
        <el-table-column label="缩略图" width="120">
          <template #default="{ row }">
            <img
              v-if="thumb(row)"
              :src="thumb(row)!"
              class="h-14 w-14 rounded border border-gray-200 object-cover"
            />
            <div v-else class="h-14 w-14 rounded bg-gray-100" />
          </template>
        </el-table-column>
        <el-table-column label="任务" min-width="240">
          <template #default="{ row }">
            <div class="font-medium text-gray-800">{{ row.image_name || '(unknown)' }}</div>
            <div class="text-[11px] font-mono text-gray-400">{{ row.task_id }}</div>
          </template>
        </el-table-column>
        <el-table-column label="风格" min-width="160">
          <template #default="{ row }">
            <span v-if="row.style" class="rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-700">
              {{ row.style }}
            </span>
            <span v-else class="text-xs text-gray-400">—</span>
          </template>
        </el-table-column>
        <el-table-column label="时间" prop="created_at" width="180" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="(STATUS_TYPES[row.status] as any) || 'info'" size="small">
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button link type="primary" @click="go(row)">查看</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>
