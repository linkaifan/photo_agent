// SSE 封装：基于 EventSource，按事件类型分发
import type { SseDone, SseError, SseLlm, SseProgress } from '@/types'

export interface SseHandlers {
  onProgress?: (e: SseProgress) => void
  onLlm?: (e: SseLlm) => void
  onDone?: (e: SseDone) => void
  onError?: (e: SseError) => void
  onPing?: () => void
  onConnectionError?: (err: Event) => void
}

export interface SseHandle {
  close: () => void
}

export function subscribeTaskEvents(taskId: string, handlers: SseHandlers): SseHandle {
  const url = `/api/tasks/${encodeURIComponent(taskId)}/events`
  const es = new EventSource(url)

  const wrap = <T>(cb?: (e: T) => void) => (msg: MessageEvent) => {
    if (!cb) return
    try {
      const data = JSON.parse(msg.data) as T
      cb(data)
    } catch (err) {
      console.error('[SSE] JSON 解析失败', err, msg.data)
    }
  }

  es.addEventListener('progress', wrap<SseProgress>(handlers.onProgress))
  es.addEventListener('llm', wrap<SseLlm>(handlers.onLlm))
  es.addEventListener('done', (msg) => {
    wrap<SseDone>(handlers.onDone)(msg)
  })
  es.addEventListener('error', (msg) => {
    // SSE error 事件双重含义：服务端推送 / 连接异常
    if ((msg as MessageEvent).data) {
      wrap<SseError>(handlers.onError)(msg as MessageEvent)
    } else if (handlers.onConnectionError) {
      handlers.onConnectionError(msg)
    }
  })
  es.addEventListener('ping', () => handlers.onPing?.())

  return {
    close: () => es.close(),
  }
}
