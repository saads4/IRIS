import { create } from 'zustand'
import {
  errorMessage, healthCheck, listTearsheets, parseStrategy, runStrategy,
} from '../api/client'
import type { DataProvider, ExpertType, HistorySummary, RunRequest, StrategySpec, Tearsheet } from '../api/client'

export type { DataProvider, ExpertType }
export type AppPhase = 'idle' | 'running' | 'complete' | 'error'
export type AgentStatus = 'idle' | 'running' | 'done' | 'error'

export interface AgentStatusInfo {
  status: AgentStatus
  message: string
}

export const AGENT_NAMES = ['Manager Agent', 'Trader Strategy', 'Expert Agent', 'Verifier', 'Comparator'] as const
export type AgentName = (typeof AGENT_NAMES)[number]

export const EXPERT_OPTIONS: { value: ExpertType; label: string }[] = [
  { value: 'risk_analysis', label: 'Risk Analysis' },
  { value: 'derivatives', label: 'Derivatives & Pricing' },
  { value: 'portfolio', label: 'Portfolio Construction' },
  { value: 'alpha_signal', label: 'Alpha & Signal Research' },
  { value: 'fixed_income', label: 'Fixed Income & Rates' },
  { value: 'microstructure', label: 'Market Microstructure' },
]

/* ── Saved defaults ────────────────────────────────────────────────────── */

const DEFAULTS_KEY = 'iris_defaults'
const PROVIDER_KEY = 'iris_data_provider'

const FACTORY = {
  asset: 'RELIANCE',
  capital: 100_000,
  commissionBps: 10,
  slippageBps: 5,
  maxPositionPct: 100,
  mcPaths: 1000,
  expertType: 'risk_analysis' as ExpertType,
}
type Defaults = typeof FACTORY
const DEFAULT_FIELDS = Object.keys(FACTORY) as (keyof Defaults)[]

function loadDefaults(): Defaults {
  try {
    const saved = JSON.parse(localStorage.getItem(DEFAULTS_KEY) ?? '{}') as Partial<Defaults>
    const valid = DEFAULT_FIELDS.filter((k) => typeof saved[k] === typeof FACTORY[k])
    return { ...FACTORY, ...Object.fromEntries(valid.map((k) => [k, saved[k]])) }
  } catch {
    return FACTORY
  }
}

/* ── Store ─────────────────────────────────────────────────────────────── */

interface Inputs extends Defaults {
  prompt: string
  startDate: string
  endDate: string
}

interface IRISStore extends Inputs {
  dataProvider: DataProvider
  appPhase: AppPhase
  error: string | null
  tearsheet: Tearsheet | null
  agentStatuses: Record<AgentName, AgentStatusInfo>
  historyItems: HistorySummary[]
  historyLoading: boolean
  historyError: string | null
  automateTarget: { tearsheet: Tearsheet; useExpert: boolean } | null
  backendAlive: boolean

  setInput: <K extends keyof Inputs>(key: K, value: Inputs[K]) => void
  setDataProvider: (p: DataProvider) => void
  saveDefaults: () => void
  /** Fill the form from the prompt. Throws if the prompt cannot be parsed. */
  autofill: () => Promise<void>
  runPipeline: () => Promise<void>
  loadHistory: () => Promise<void>
  openAutomateModal: (tearsheet: Tearsheet, useExpert: boolean) => void
  closeAutomateModal: () => void
  checkHealth: () => Promise<void>
}

const idleAgents = () =>
  Object.fromEntries(AGENT_NAMES.map((n) => [n, { status: 'idle', message: '' }])) as
    Record<AgentName, AgentStatusInfo>

const toRequest = (s: IRISStore): RunRequest => ({
  prompt: s.prompt,
  asset: s.asset,
  start_date: s.startDate,
  end_date: s.endDate,
  initial_capital: s.capital,
  commission_bps: s.commissionBps,
  slippage_bps: s.slippageBps,
  max_position_pct: s.maxPositionPct / 100,
  monte_carlo_paths: s.mcPaths,
  expert_type: s.expertType,
  data_provider: s.dataProvider,
})

/** Form values for the settings the backend found in the prompt. */
function extractedInputs(spec: StrategySpec): Partial<Inputs> {
  const bps = (fraction: number) => Number((fraction * 10_000).toFixed(2))
  const all: Record<string, Partial<Inputs>> = {
    asset: { asset: spec.asset },
    start_date: { startDate: spec.start_date },
    end_date: { endDate: spec.end_date },
    initial_capital: { capital: spec.initial_capital },
    commission_bps: { commissionBps: bps(spec.commission_pct) },
    slippage_bps: { slippageBps: bps(spec.slippage_pct) },
  }
  return Object.assign({}, ...(spec.extracted_fields ?? []).map((f) => all[f]))
}

// The prompt whose settings are already in the form. Running a prompt that was
// not auto-filled reads its settings first, so "Buy AAPL ..." runs on AAPL;
// after that, edits made in the form win.
let appliedPrompt = ''

export const useIRISStore = create<IRISStore>((set, get) => {
  const setAgent = (name: AgentName, status: AgentStatus, message: string) =>
    set((s) => ({ agentStatuses: { ...s.agentStatuses, [name]: { status, message } } }))

  return {
    ...loadDefaults(),
    prompt: '',
    startDate: '2022-01-01',
    endDate: '2024-12-31',
    dataProvider: localStorage.getItem(PROVIDER_KEY) === 'yfinance' ? 'yfinance' : 'angelone',

    appPhase: 'idle',
    error: null,
    tearsheet: null,
    agentStatuses: idleAgents(),
    historyItems: [],
    historyLoading: false,
    historyError: null,
    automateTarget: null,
    backendAlive: false,

    setInput: (key, value) => set({ [key]: value } as Partial<IRISStore>),

    setDataProvider: (p) => {
      localStorage.setItem(PROVIDER_KEY, p)
      set({ dataProvider: p })
    },

    saveDefaults: () => {
      const s = get()
      localStorage.setItem(DEFAULTS_KEY, JSON.stringify(Object.fromEntries(DEFAULT_FIELDS.map((k) => [k, s[k]]))))
    },

    autofill: async () => {
      const prompt = get().prompt
      const spec = await parseStrategy(toRequest(get()))
      const expert = EXPERT_OPTIONS.find((o) => o.value === spec.strategy_type)
      set({ ...extractedInputs(spec), ...(expert && { expertType: expert.value }) })
      appliedPrompt = prompt
    },

    runPipeline: async () => {
      if (get().appPhase === 'running') return
      set({ appPhase: 'running', tearsheet: null, error: null, agentStatuses: idleAgents() })
      setAgent('Manager Agent', 'running', 'parsing')
      try {
        const prompt = get().prompt
        if (prompt !== appliedPrompt) {
          set(extractedInputs(await parseStrategy(toRequest(get()))))
          appliedPrompt = prompt
        }
        setAgent('Manager Agent', 'done', '')
        setAgent('Trader Strategy', 'running', 'simulating')
        setAgent('Expert Agent', 'running', 'simulating')

        const ts = await runStrategy(toRequest(get()))
        setAgent('Trader Strategy', 'done', `${ts.trader.elapsed_seconds.toFixed(1)}s`)
        setAgent('Expert Agent', 'done', `${ts.expert.elapsed_seconds.toFixed(1)}s`)
        setAgent('Verifier', 'done', 'passed')
        setAgent('Comparator', 'done', ts.benchmark_equity.length
          ? `vs ${ts.benchmark_name}` : `${ts.benchmark_name} unavailable`)
        set({ tearsheet: ts, appPhase: 'complete' })
      } catch (err) {
        const message = errorMessage(err)
        for (const name of AGENT_NAMES) {
          if (get().agentStatuses[name].status === 'running') setAgent(name, 'error', 'failed')
        }
        set({ error: message, appPhase: 'error' })
      }
    },


    loadHistory: async () => {
      set({ historyLoading: true, historyError: null })
      try {
        set({ historyItems: await listTearsheets(), historyLoading: false })
      } catch (err) {
        set({ historyLoading: false, historyError: errorMessage(err) })
      }
    },

    openAutomateModal: (tearsheet, useExpert) => set({ automateTarget: { tearsheet, useExpert } }),
    closeAutomateModal: () => set({ automateTarget: null }),

    checkHealth: async () => {
      try {
        await healthCheck()
        set({ backendAlive: true })
      } catch {
        set({ backendAlive: false })
      }
    },
  }
})
