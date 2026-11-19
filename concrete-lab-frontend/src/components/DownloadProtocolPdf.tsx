import React, { useState } from 'react'
import axios from 'axios'
import { FileDown } from 'lucide-react'
import { downloadProtocolPdf, ProtocolKind } from '../api/notify'

type Props = {
  kind: ProtocolKind
  protocolId: number
}

const DownloadProtocolPdf: React.FC<Props> = ({ kind, protocolId }) => {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleClick = async () => {
    setError('')
    setLoading(true)
    try {
      await downloadProtocolPdf(kind, protocolId)
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data
        if (detail instanceof Blob) {
          try {
            const text = await detail.text()
            const parsed = JSON.parse(text) as { detail?: string }
            setError(parsed.detail || 'Не удалось скачать PDF')
          } catch {
            setError('Не удалось скачать PDF')
          }
        } else if (typeof detail?.detail === 'string') {
          setError(detail.detail)
        } else {
          setError('Не удалось скачать PDF')
        }
      } else {
        setError('Не удалось скачать PDF')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-2">
      <button
        type="button"
        onClick={() => void handleClick()}
        disabled={loading}
        className="inline-flex items-center gap-2 rounded-md border border-primary bg-white px-5 py-3 font-bold text-primary transition hover:bg-primary-light disabled:opacity-60"
      >
        <FileDown size={18} />
        {loading ? 'Формирование…' : 'Скачать PDF'}
      </button>
      {error && <p className="text-sm font-semibold text-red-600">{error}</p>}
    </div>
  )
}

export default DownloadProtocolPdf
