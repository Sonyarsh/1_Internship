import api, { getToken } from './auth'

export type AssistantRole = 'user' | 'assistant'

export interface AssistantMessage {
  role: AssistantRole
  content: string
}

export async function sendAssistantChat(
  messages: AssistantMessage[],
): Promise<string> {
  const token = getToken()
  const headers = token ? { Authorization: `Bearer ${token}` } : undefined
  const { data } = await api.post<{ reply: string }>(
    '/assistant/chat',
    { messages },
    { headers },
  )
  return data.reply
}
