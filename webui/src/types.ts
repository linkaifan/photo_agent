// 后端 schema 对齐的 TS 类型

export type StageName = 'analyzer' | 'planner' | 'executor' | 'reporter'
export type StageStatus = 'pending' | 'running' | 'done' | 'error'
export type TaskStatus = 'pending' | 'running' | 'done' | 'error'

export interface StyleBrief {
  name: string
  display_name: string
  aliases: string[]
  description: string
}

export interface CreateTaskResp {
  task_id: string
  output_dir: string
}

export interface StageState {
  stage: StageName
  status: StageStatus
  duration_ms: number | null
  message: string | null
}

export interface TaskBrief {
  task_id: string
  image_name: string
  style: string | null
  status: TaskStatus
  created_at: string
  output_dir: string
  has_edited: boolean
  has_compare: boolean
}

export interface TaskDetail {
  task_id: string
  image_name: string
  style: string | null
  status: TaskStatus
  created_at: string
  output_dir: string
  stages: StageState[]
  files: Record<string, string | null>
  error: string | null
  recipe: Record<string, any> | null
}

// SSE 事件
export interface SseProgress {
  stage: StageName
  status: 'start' | 'done' | 'error'
  duration_ms: number | null
  message: string | null
}

export interface SseLlm {
  ts: string
  stage: string
  model: string
  duration_ms: number | null
  request: any
  response: any
  error: string | null
}

export interface SseDone {
  task_id: string
  output_dir: string
}

export interface SseError {
  task_id: string
  error: string
}
