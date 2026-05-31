<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { UploadCloud, Sparkles } from 'lucide-vue-next'
import { createTask, listStyles } from '@/api/client'
import type { StyleBrief } from '@/types'

const router = useRouter()

const styles = ref<StyleBrief[]>([])
const selectedStyleName = ref<string>('')
const customIntent = ref<string>('')
const useVlm = ref(true)
const submitting = ref(false)

const file = ref<File | null>(null)
const previewUrl = ref<string>('')
const dragOver = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

onMounted(async () => {
  try {
    styles.value = await listStyles()
    if (styles.value.length) selectedStyleName.value = styles.value[0].name
  } catch (err) {
    console.error(err)
    ElMessage.error('加载风格列表失败，请确认后端服务已启动')
  }
})

function pickFile(f: File | null | undefined) {
  if (!f) return
  if (!/\.(jpe?g)$/i.test(f.name)) {
    ElMessage.error('仅支持 JPG/JPEG 格式')
    return
  }
  file.value = f
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = URL.createObjectURL(f)
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  pickFile(input.files?.[0])
  // 允许重复选择同一文件
  input.value = ''
}

function onDrop(e: DragEvent) {
  dragOver.value = false
  pickFile(e.dataTransfer?.files?.[0])
}

function openPicker() {
  fileInput.value?.click()
}

async function handleSubmit() {
  if (!file.value) {
    ElMessage.warning('请先选择 JPG 图片')
    return
  }
  const intent = customIntent.value.trim() || selectedStyleName.value
  if (!intent) {
    ElMessage.warning('请选择或输入风格意图')
    return
  }
  submitting.value = true
  try {
    const { task_id } = await createTask({ image: file.value, style: intent, use_vlm: useVlm.value })
    ElMessage.success('任务已创建')
    router.push({ name: 'task-detail', params: { id: task_id } })
  } catch (err: any) {
    console.error(err)
    ElMessage.error(`创建任务失败：${err?.response?.data?.detail ?? err.message}`)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="mx-auto max-w-5xl p-8">
    <header class="mb-6">
      <h1 class="text-xl font-semibold text-gray-900">新建修图任务</h1>
      <p class="mt-1 text-sm text-gray-500">上传 JPG，选择风格意图，AI 自动诊断 + 调色 + 出片。</p>
    </header>

    <div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <!-- 左侧：上传 + 表单 -->
      <el-card shadow="never" class="lg:col-span-2 rounded-lg">
        <div class="space-y-5">
          <!-- 上传区（原生 input + 自定义拖拽，避免 el-upload 与 Tailwind 的样式/事件冲突） -->
          <div>
            <div class="mb-2 text-sm font-medium text-gray-700">JPG 图片</div>
            <div
              role="button"
              tabindex="0"
              class="flex flex-col items-center justify-center cursor-pointer rounded-md border-2 border-dashed py-8 transition-colors"
              :class="dragOver ? 'border-blue-500 bg-blue-50' : 'border-gray-300 hover:border-blue-400 bg-white'"
              @click="openPicker"
              @keydown.enter.prevent="openPicker"
              @keydown.space.prevent="openPicker"
              @dragover.prevent="dragOver = true"
              @dragenter.prevent="dragOver = true"
              @dragleave.prevent="dragOver = false"
              @drop.prevent="onDrop"
            >
              <UploadCloud class="h-10 w-10 text-blue-500 mb-2" />
              <div class="text-sm text-gray-700">
                拖拽 JPG 到这里，或<em class="text-blue-600 not-italic">点击选择</em>
              </div>
              <div class="mt-1 text-xs text-gray-400">仅支持 .jpg / .jpeg</div>
            </div>
            <input
              ref="fileInput"
              type="file"
              accept=".jpg,.jpeg,image/jpeg"
              class="hidden"
              @change="onFileChange"
            />
            <div v-if="previewUrl" class="mt-3">
              <img :src="previewUrl" class="max-h-72 rounded border border-gray-200" />
              <div class="mt-1 text-xs text-gray-500">{{ file?.name }}</div>
            </div>
          </div>

          <!-- 风格 -->
          <div>
            <div class="mb-2 text-sm font-medium text-gray-700">风格意图</div>
            <div class="flex items-center gap-2">
              <el-select
                v-model="selectedStyleName"
                placeholder="选择内置风格"
                class="!w-56"
              >
                <el-option
                  v-for="s in styles"
                  :key="s.name"
                  :label="`${s.display_name} (${s.name})`"
                  :value="s.name"
                />
              </el-select>
              <span class="text-xs text-gray-400">或自定义：</span>
              <el-input
                v-model="customIntent"
                placeholder="例：日系胶片感"
                class="!flex-1"
                clearable
              />
            </div>
            <p class="mt-1 text-xs text-gray-500">
              自定义文本会优先；后端会做模糊匹配，再回退到默认风格。
            </p>
          </div>

          <!-- VLM -->
          <div class="flex items-center gap-3">
            <el-switch v-model="useVlm" />
            <span class="text-sm text-gray-700">启用 VLM 诊断</span>
            <span class="text-xs text-gray-400">关闭后仅用规则引擎，更快但缺主观判断</span>
          </div>

          <!-- 提交 -->
          <div class="pt-2">
            <el-button
              type="primary"
              size="large"
              :loading="submitting"
              :disabled="!file"
              @click="handleSubmit"
            >
              <Sparkles class="mr-1 h-4 w-4" />
              开始处理
            </el-button>
          </div>
        </div>
      </el-card>

      <!-- 右侧：风格预览 -->
      <el-card shadow="never" class="rounded-lg">
        <template #header>
          <span class="font-medium text-gray-900">可用风格</span>
        </template>
        <ul class="space-y-3">
          <li v-for="s in styles" :key="s.name" class="border-b border-gray-100 pb-2 last:border-b-0">
            <div class="flex items-center gap-2">
              <span class="font-medium text-gray-800">{{ s.display_name }}</span>
              <span class="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[11px] text-gray-600">
                {{ s.name }}
              </span>
            </div>
            <div v-if="s.description" class="mt-1 text-xs text-gray-500">{{ s.description }}</div>
            <div v-if="s.aliases.length" class="mt-1 text-[11px] text-gray-400">
              别名：{{ s.aliases.join(' / ') }}
            </div>
          </li>
          <li v-if="!styles.length" class="text-sm text-gray-400">暂无风格配置</li>
        </ul>
      </el-card>
    </div>
  </div>
</template>
