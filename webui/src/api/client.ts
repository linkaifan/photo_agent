// REST 客户端封装
import axios from 'axios'
import type { CreateTaskResp, StyleBrief, TaskBrief, TaskDetail } from '@/types'

const http = axios.create({
  baseURL: '/api',
  timeout: 30_000,
})

export async function listStyles(): Promise<StyleBrief[]> {
  const { data } = await http.get<StyleBrief[]>('/styles')
  return data
}

export async function listTasks(): Promise<TaskBrief[]> {
  const { data } = await http.get<TaskBrief[]>('/tasks')
  return data
}

export async function getTask(taskId: string): Promise<TaskDetail> {
  const { data } = await http.get<TaskDetail>(`/tasks/${taskId}`)
  return data
}

export async function createTask(params: {
  image: File
  style: string
  use_vlm: boolean
}): Promise<CreateTaskResp> {
  const fd = new FormData()
  fd.append('image', params.image)
  fd.append('style', params.style)
  fd.append('use_vlm', params.use_vlm ? 'true' : 'false')
  const { data } = await http.post<CreateTaskResp>('/tasks', fd, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120_000, // 上传可能慢
  })
  return data
}

export function fileUrl(taskId: string, filename: string): string {
  return `/api/files/${encodeURIComponent(taskId)}/${encodeURIComponent(filename)}`
}
