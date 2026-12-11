import React, { useEffect, useRef, useState } from 'react'
import { MessageCircle, X, RotateCcw, Send, Loader2, Sparkles } from 'lucide-react'
import axios from 'axios'
import { sendAssistantChat, type AssistantMessage } from '../api/assistant'
import type { User } from '../api/auth'

interface AssistantWidgetProps {
  user: User | null
  onLoginClick: () => void
}

const QUICK_PROMPTS = [
  'Какой статус у моей последней заявки?',
  'Какие испытания вы проводите?',
  'Какие требования к образцам?',
]

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const parts: React.ReactNode[] = []
  const regex = /(\*\*[^*]+\*\*|`[^`]+`)/g
  let lastIndex = 0
  let match: RegExpExecArray | null
  let key = 0

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    if (token.startsWith('**') && token.endsWith('**')) {
      parts.push(
        <strong key={key++} className="font-semibold text-navy">
          {token.slice(2, -2)}
        </strong>,
      )
    } else if (token.startsWith('`') && token.endsWith('`')) {
      parts.push(
        <code
          key={key++}
          className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px] text-navy"
        >
          {token.slice(1, -1)}
        </code>,
      )
    }
    lastIndex = regex.lastIndex
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex))
  }
  return parts
}

function renderMarkdownMessage(content: string): React.ReactNode {
  const lines = content.split(/\r?\n/)
  const blocks: React.ReactNode[] = []
  let listItems: { ordered: boolean; text: string }[] = []
  let key = 0

  const flushList = () => {
    if (listItems.length === 0) return
    const isOrdered = listItems[0].ordered
    const Tag = isOrdered ? 'ol' : 'ul'
    blocks.push(
      <Tag
        key={key++}
        className={`my-1.5 space-y-1 pl-4 ${isOrdered ? 'list-decimal' : 'list-disc'}`}
      >
        {listItems.map((item, idx) => (
          <li key={idx}>{renderInlineMarkdown(item.text)}</li>
        ))}
      </Tag>,
    )
    listItems = []
  }

  for (const rawLine of lines) {
    const line = rawLine.trimEnd()
    const trimmed = line.trim()

    if (!trimmed) {
      flushList()
      continue
    }

    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/)
    if (headingMatch) {
      flushList()
      blocks.push(
        <p key={key++} className="mt-2 mb-1 font-bold text-navy first:mt-0">
          {renderInlineMarkdown(headingMatch[2])}
        </p>,
      )
      continue
    }

    const bulletMatch = trimmed.match(/^[-*•]\s+(.+)$/)
    if (bulletMatch) {
      if (listItems.length > 0 && listItems[0].ordered) flushList()
      listItems.push({ ordered: false, text: bulletMatch[1] })
      continue
    }

    const orderedMatch = trimmed.match(/^\d+[.)]\s+(.+)$/)
    if (orderedMatch) {
      if (listItems.length > 0 && !listItems[0].ordered) flushList()
      listItems.push({ ordered: true, text: orderedMatch[1] })
      continue
    }

    flushList()
    blocks.push(
      <p key={key++} className="my-1 first:mt-0 last:mb-0">
        {renderInlineMarkdown(trimmed)}
      </p>,
    )
  }

  flushList()
  return blocks
}

const AssistantWidget: React.FC<AssistantWidgetProps> = ({ user, onLoginClick }) => {
  const [isOpen, setIsOpen] = useState(false)
  const [messages, setMessages] = useState<AssistantMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const messagesEndRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [messages, loading, isOpen])

  const handleSend = async (rawText?: string) => {
    const text = (rawText ?? input).trim()
    if (!text || loading) return

    const nextMessages: AssistantMessage[] = [
      ...messages,
      { role: 'user', content: text },
    ]
    setMessages(nextMessages)
    if (!rawText) setInput('')
    setError('')
    setLoading(true)

    try {
      const reply = await sendAssistantChat(nextMessages)
      setMessages((prev) => [...prev, { role: 'assistant', content: reply }])
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail
        setError(
          typeof detail === 'string'
            ? detail
            : 'Не удалось получить ответ от AI-помощника.',
        )
      } else {
        setError('Ошибка сети. Попробуйте ещё раз.')
      }
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      void handleSend()
    }
  }

  const handleClear = () => {
    setMessages([])
    setError('')
  }

  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={() => setIsOpen(true)}
        aria-label="Открыть AI-помощника"
        title="AI-помощник"
        className="fixed bottom-6 right-6 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-primary text-white shadow-[0_10px_28px_rgba(0,120,173,0.4)] transition hover:scale-105 hover:bg-primary-dark focus:outline-none focus:ring-4 focus:ring-primary/30"
      >
        <MessageCircle size={26} />
      </button>
    )
  }

  return (
    <div className="fixed bottom-6 right-6 z-50 flex h-[500px] w-[360px] max-h-[calc(100vh-3rem)] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl">
      {/* Шапка */}
      <div className="flex items-center justify-between bg-navy px-4 py-3 text-white">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-primary/90">
            <Sparkles size={16} />
          </div>
          <div className="min-w-0">
            <h3 className="truncate text-sm font-bold leading-tight">
              AI-помощник лаборатории
            </h3>
            <p className="truncate text-[11px] text-slate-300">
              {user ? (
                <span>
                  {user.name} {user.role === 'admin' ? '• Администратор' : ''}
                </span>
              ) : (
                <span>
                  Гость •{' '}
                  <button
                    type="button"
                    onClick={onLoginClick}
                    className="underline hover:text-white"
                  >
                    Войти
                  </button>{' '}
                  для статусов заявок
                </span>
              )}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={handleClear}
            title="Очистить историю"
            aria-label="Очистить историю"
            className="rounded p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
          >
            <RotateCcw size={16} />
          </button>
          <button
            type="button"
            onClick={() => setIsOpen(false)}
            title="Закрыть"
            aria-label="Закрыть"
            className="rounded p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
          >
            <X size={18} />
          </button>
        </div>
      </div>

      {/* Область сообщений */}
      <div className="flex-1 space-y-3 overflow-y-auto bg-[#f5f8fa] p-3.5 text-sm">
        {messages.length === 0 && (
          <div className="rounded-lg border border-slate-200 bg-white p-3 text-slate-700 shadow-sm">
            <p className="font-semibold text-navy">Здравствуйте!</p>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Я помогу с ценами, сроками и правилами отбора образцов по ГОСТ
              {user
                ? ', а также подскажу актуальный статус ваших заявок и готовность протоколов.'
                : '. Войдите в аккаунт, чтобы проверять статусы ваших заявок.'}
            </p>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[85%] rounded-lg px-3.5 py-2 text-[13px] leading-relaxed shadow-sm ${
                msg.role === 'user'
                  ? 'whitespace-pre-wrap bg-primary text-white'
                  : 'border border-slate-200 bg-white text-slate-800'
              }`}
            >
              {msg.role === 'assistant'
                ? renderMarkdownMessage(msg.content)
                : msg.content}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs text-slate-500 shadow-sm">
              <Loader2 size={14} className="animate-spin text-primary" />
              Подбираю ответ...
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-md border-l-4 border-red-600 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Быстрые подсказки */}
      {messages.length === 0 && !loading && (
        <div className="flex flex-wrap gap-1.5 border-t border-slate-100 bg-white px-3 py-2">
          {QUICK_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => void handleSend(prompt)}
              className="rounded-full border border-primary/30 bg-primary-light/60 px-2.5 py-1 text-[11px] font-medium text-navy transition hover:border-primary hover:bg-primary-light"
            >
              {prompt}
            </button>
          ))}
        </div>
      )}

      {/* Поле ввода */}
      <div className="flex items-center gap-2 border-t border-slate-200 bg-white p-3">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={loading}
          placeholder="Задайте вопрос..."
          maxLength={2000}
          className="min-w-0 flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-primary focus:ring-2 focus:ring-primary/20 disabled:bg-slate-50"
        />
        <button
          type="button"
          onClick={() => void handleSend()}
          disabled={loading || !input.trim()}
          aria-label="Отправить"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-primary text-white transition hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Send size={16} />
        </button>
      </div>
    </div>
  )
}

export default AssistantWidget
