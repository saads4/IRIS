import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { errorMessage, sendChat } from '../api/client'
import type { ChatMessage } from '../api/client'
import { useIRISStore } from '../store/irisStore'
import Panel from './Panel'

interface Message extends ChatMessage {
  failed?: boolean
}

/** What the user is looking at: the latest results, or the form if nothing has run. */
function strategyContext() {
  const { tearsheet: ts, ...s } = useIRISStore.getState()
  if (!ts) {
    return { prompt: s.prompt, asset: s.asset, start_date: s.startDate, end_date: s.endDate, capital: s.capital, expert_type: s.expertType }
  }
  const spec = ts.strategy_spec
  const hasBenchmark = ts.benchmark_equity.length > 0
  return {
    prompt: spec.raw_prompt, asset: spec.asset, start_date: spec.start_date, end_date: spec.end_date,
    capital: spec.initial_capital, currency: ts.currency, rules: spec.parsed_rules_text, expert_type: ts.expert_type,
    trader_sharpe: ts.trader_metrics.sharpe, trader_cagr: ts.trader_metrics.cagr,
    trader_max_dd: ts.trader_metrics.max_drawdown, trade_count: ts.trader_metrics.trade_count,
    expert_sharpe: ts.expert_metrics.sharpe, narrative: ts.narrative,
    ...(hasBenchmark && { benchmark_name: ts.benchmark_name, benchmark_sharpe: ts.benchmark_metrics.sharpe }),
  }
}

export default function ChatBot() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const listRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight })
  }, [messages, isLoading])

  const handleSend = async () => {
    const content = input.trim()
    if (!content || isLoading) return
    const history: Message[] = [...messages, { role: 'user', content }]
    setMessages(history)
    setInput('')
    setIsLoading(true)
    const reply = (text: string, failed = false) =>
      setMessages([...history, { role: 'assistant', content: text, failed }])
    try {
      const turns = history.filter((m) => !m.failed).slice(-10)
      reply(await sendChat(turns.map((m) => ({ role: m.role, content: m.content })), strategyContext()))
    } catch (err) {
      reply(errorMessage(err), true)
    } finally {
      setIsLoading(false)
    }
  }

  const handleKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <Panel title="Ask IRIS">
      <div className="form">
        <div ref={listRef} aria-live="polite" className="scroll">
          {messages.map((m, i) => (
            <div key={i} className={`pre ${m.role === 'user' ? 'amber' : m.failed ? 'down mb-2' : 'mb-2'}`}>
              {m.role === 'user' && '> '}{m.content}
            </div>
          ))}
          {isLoading && <span className="loading">…</span>}
        </div>
        <textarea className="input" rows={2} value={input} aria-label="Message to IRIS AI"
          placeholder="Ask about a metric or your results. Enter to send"
          onChange={(e) => setInput(e.target.value)} onKeyDown={handleKeyDown} />
      </div>
    </Panel>
  )
}
