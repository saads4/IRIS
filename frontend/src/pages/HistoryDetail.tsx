import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { errorMessage, getTearsheet } from '../api/client'
import type { Tearsheet } from '../api/client'
import TearsheetLayout from '../components/Tearsheet'

export default function HistoryDetail() {
  const { runId = '' } = useParams<{ runId: string }>()
  const [result, setResult] = useState<{ runId: string; tearsheet?: Tearsheet; error?: string } | null>(null)

  useEffect(() => {
    let current = true
    getTearsheet(runId)
      .then((tearsheet) => current && setResult({ runId, tearsheet }))
      .catch((err) => current && setResult({ runId, error: errorMessage(err) }))
    return () => { current = false }
  }, [runId])

  const loaded = result?.runId === runId ? result : null
  return (
    <div className="stack">
      {!loaded && <p className="loading">LOADING…</p>}
      {loaded?.error && <div className="alert" role="alert">{loaded.error}</div>}
      {loaded?.tearsheet && <TearsheetLayout key={runId} tearsheet={loaded.tearsheet} />}
    </div>
  )
}
