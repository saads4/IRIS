import { motion, AnimatePresence } from 'framer-motion'
import { Loader2, RotateCcw, CheckCircle2, XCircle, CircleDot, Clock4 } from 'lucide-react'
import { useIRISStore, AGENT_NAMES } from '../store/irisStore'

// Map each agent name to its step number and description in the 7-step flow
const STEP_META: Record<string, { step: string; description: string; role: string }> = {
  'Manager Agent': { step: '1 + 2 + 7', description: 'Parse • Allocate • Present', role: 'orchestrator' },
  'Trader Strategy': { step: '3', description: 'Runs your strategy simulation', role: 'trader' },
  'Expert Agent': { step: '4', description: 'Runs domain benchmark (parallel)', role: 'expert' },
  'Verifier': { step: '5', description: 'Cross-validates both outputs', role: 'verifier' },
  'Comparator': { step: '6', description: 'Builds performance tearsheet', role: 'comparator' },
}

const STATUS_ICON = {
  idle: <Clock4 size={14} style={{ color: 'var(--text2)', opacity: 0.5 }} />,
  running: <Loader2 size={14} style={{ color: 'var(--teal)', animation: 'spin 1s linear infinite' }} />,
  done: <CheckCircle2 size={14} style={{ color: '#22c55e' }} />,
  error: <XCircle size={14} style={{ color: 'var(--accent-red)' }} />,
}

const STATUS_COLOR = {
  idle: 'var(--text2)',
  running: 'var(--teal)',
  done: '#22c55e',
  error: 'var(--accent-red)',
}

export default function AgentPipeline({ compact = false }: { compact?: boolean }) {
  const agentStatuses = useIRISStore((s) => s.agentStatuses)
  const appPhase = useIRISStore((s) => s.appPhase)
  const runPipeline = useIRISStore((s) => s.runPipeline)
  const error = useIRISStore((s) => s.error)
  const expertType = useIRISStore((s) => s.expertType)

  if (appPhase === 'idle') return null

  const hasErrors = Object.values(agentStatuses).some((i) => i.status === 'error')
  const allDone = appPhase === 'complete'

  // Overall progress: count done agents
  const doneCount = Object.values(agentStatuses).filter((i) => i.status === 'done').length
  const totalAgents = AGENT_NAMES.length
  const progressPct = Math.round((doneCount / totalAgents) * 100)

  return (
    <div className={compact ? '' : 'iris-card'} style={{ padding: compact ? 0 : '1.25rem' }}>

      {!compact && (
        <div style={{ marginBottom: '1rem' }}>
          {/* Header row */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <h3 style={{
                fontFamily: 'var(--mono)',
                fontSize: '0.8125rem',
                color: 'var(--text2)',
                textTransform: 'uppercase',
                letterSpacing: '0.06em',
                margin: 0,
              }}>
                Agent Pipeline
              </h3>
              <span style={{
                fontFamily: 'var(--mono)',
                fontSize: '0.7rem',
                color: 'var(--text2)',
                background: 'var(--raised)',
                border: '1px solid var(--border2)',
                borderRadius: '999px',
                padding: '1px 8px',
              }}>
                7 steps
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              {/* Progress % */}
              <span style={{
                fontFamily: 'var(--mono)',
                fontSize: '0.75rem',
                color: allDone ? '#22c55e' : 'var(--teal)',
              }}>
                {allDone ? 'Complete' : `${progressPct}%`}
              </span>

              {hasErrors && (
                <button
                  className="iris-btn iris-btn-secondary font-mono"
                  style={{ padding: '0.4rem 0.75rem', fontSize: '0.75rem', gap: '0.4rem' }}
                  onClick={() => runPipeline()}
                >
                  <RotateCcw size={12} /> Retry
                </button>
              )}
            </div>
          </div>

          {/* Progress bar */}
          <div style={{
            height: 3,
            background: 'var(--raised)',
            borderRadius: 99,
            overflow: 'hidden',
          }}>
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${progressPct}%` }}
              transition={{ duration: 0.4, ease: 'easeOut' }}
              style={{
                height: '100%',
                background: hasErrors
                  ? 'var(--accent-red)'
                  : allDone
                    ? '#22c55e'
                    : 'linear-gradient(90deg, var(--teal), #00bfa5)',
                borderRadius: 99,
              }}
            />
          </div>
        </div>
      )}

      {/* 7-step flow label — only in full mode */}
      {!compact && (
        <div style={{
          fontFamily: 'var(--mono)',
          fontSize: '0.68rem',
          color: 'var(--text2)',
          marginBottom: '0.75rem',
          opacity: 0.7,
          letterSpacing: '0.04em',
        }}>
          1. Parse &nbsp;→&nbsp; 2. Allocate &nbsp;→&nbsp; 3. Simulate &nbsp;→&nbsp;
          4. Benchmark &nbsp;→&nbsp; 5. Verify &nbsp;→&nbsp; 6. Compare &nbsp;→&nbsp; 7. Present
        </div>
      )}

      {/* Agent rows */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        {AGENT_NAMES.map((name, i) => {
          const info = agentStatuses[name]
          if (!info) return null
          const meta = STEP_META[name]
          const isRunning = info.status === 'running'
          const isDone = info.status === 'done'
          const isError = info.status === 'error'
          const isIdle = info.status === 'idle'

          // Replace "Expert Agent" label with the actual expert type selected
          const displayName = name === 'Expert Agent'
            ? `Expert: ${expertType.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}`
            : name

          return (
            <motion.div
              key={name}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.04, duration: 0.25 }}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
                padding: '7px 10px',
                borderRadius: '6px',
                background: isRunning
                  ? 'rgba(0, 229, 195, 0.04)'
                  : isError
                    ? 'rgba(255, 77, 106, 0.05)'
                    : isDone
                      ? 'rgba(34, 197, 94, 0.03)'
                      : 'transparent',
                border: isRunning
                  ? '1px solid rgba(0, 229, 195, 0.12)'
                  : isError
                    ? '1px solid rgba(255, 77, 106, 0.2)'
                    : '1px solid transparent',
                transition: 'all 0.2s ease',
              }}
            >
              {/* Status icon */}
              <div style={{ flexShrink: 0, width: 16, display: 'flex', justifyContent: 'center' }}>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={info.status}
                    initial={{ scale: 0.5, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    exit={{ scale: 0.5, opacity: 0 }}
                    transition={{ duration: 0.15 }}
                  >
                    {STATUS_ICON[info.status]}
                  </motion.div>
                </AnimatePresence>
              </div>

              {/* Step badge */}
              {!compact && meta && (
                <span style={{
                  fontFamily: 'var(--mono)',
                  fontSize: '0.62rem',
                  color: isIdle ? 'var(--text2)' : STATUS_COLOR[info.status],
                  background: 'var(--raised)',
                  border: `1px solid ${isRunning ? 'rgba(0,229,195,0.25)' : 'var(--border2)'}`,
                  borderRadius: '4px',
                  padding: '1px 5px',
                  whiteSpace: 'nowrap',
                  flexShrink: 0,
                  opacity: isIdle ? 0.5 : 1,
                }}>
                  {meta.step}
                </span>
              )}

              {/* Agent name */}
              <span style={{
                fontFamily: 'var(--mono)',
                fontSize: '0.8125rem',
                color: isIdle ? 'var(--text2)' : STATUS_COLOR[info.status],
                minWidth: compact ? '120px' : '160px',
                flexShrink: 0,
                opacity: isIdle ? 0.6 : 1,
                transition: 'color 0.2s ease',
              }}>
                {displayName}
              </span>

              {/* Status message */}
              <span style={{
                fontFamily: 'var(--mono)',
                fontSize: '0.75rem',
                color: isError ? 'var(--accent-red)' : 'var(--text2)',
                flex: 1,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}>
                {info.message}
              </span>

              {/* Per-row retry button on error */}
              {isError && (
                <button
                  className="iris-btn iris-btn-secondary"
                  style={{ padding: '0.2rem 0.5rem', fontSize: '0.68rem', flexShrink: 0 }}
                  onClick={() => runPipeline()}
                >
                  <RotateCcw size={9} />
                </button>
              )}
            </motion.div>
          )
        })}
      </div>

      {/* Error banner */}
      {error && !compact && (
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          style={{
            marginTop: '0.875rem',
            padding: '0.75rem',
            background: 'rgba(255, 77, 106, 0.05)',
            border: '1px solid rgba(255, 77, 106, 0.2)',
            borderRadius: '6px',
            fontFamily: 'var(--mono)',
            fontSize: '0.75rem',
            color: 'var(--accent-red)',
            lineHeight: 1.5,
          }}
        >
          <strong>Error:</strong> {error}
        </motion.div>
      )}

      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
      `}</style>
    </div>
  )
}
