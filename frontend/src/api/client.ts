import axios from 'axios'

// Empty in development: Vite proxies /api to the backend (see vite.config.ts).
// Set VITE_API_BASE only for builds that talk to a backend on another origin.
export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) || ''

const client = axios.create({ baseURL: `${API_BASE}/api`, timeout: 180_000 })

/** A message fit for the user, whatever went wrong. */
export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (err.code === 'ECONNABORTED') return 'The request timed out. Try a shorter period.'
    if (!err.response || err.response.status >= 500) return 'The backend is not responding. Check that it is running.'
    return `Request failed (${err.response.status})`
  }
  return err instanceof Error ? err.message : 'Unknown error'
}

/* ── Types matching the backend's Pydantic models ──────────────────────── */

export type DataProvider = 'angelone' | 'yfinance'

export type ExpertType =
  | 'risk_analysis' | 'derivatives' | 'portfolio' | 'alpha_signal' | 'fixed_income' | 'microstructure'

export interface RunRequest {
  prompt: string
  asset: string
  start_date: string
  end_date: string
  initial_capital: number
  commission_bps: number
  slippage_bps: number
  max_position_pct: number
  monte_carlo_paths: number
  expert_type: ExpertType
  data_provider: DataProvider
}

export interface TearsheetMetrics {
  sharpe: number
  sortino: number
  max_drawdown: number
  win_rate: number
  cagr: number
  calmar: number
  total_return: number
  volatility: number
  trade_count: number
}

export interface TradeLogEntry {
  date: string
  side: string
  price: number | null
  quantity: number
  pnl_pct: number | null
  reason?: string
  status?: string
}

export interface AgentResult {
  agent_name: string
  equity_curve: number[]
  dates: string[]
  trade_log: TradeLogEntry[]
  metrics: Record<string, number | string | boolean | null>
  paths?: number[][]
  elapsed_seconds: number
}

export interface StrategySpec {
  raw_prompt: string
  asset: string
  start_date: string
  end_date: string
  initial_capital: number
  commission_pct: number
  slippage_pct: number
  parsed_rules_text: string
  strategy_type: string
  /** Missing on runs saved by older versions */
  warnings?: string[]
  extracted_fields?: string[]
}

export interface Tearsheet {
  run_id: string
  strategy_spec: StrategySpec
  trader: AgentResult
  expert: AgentResult
  trader_metrics: TearsheetMetrics
  expert_metrics: TearsheetMetrics
  benchmark_equity: number[]
  benchmark_metrics: TearsheetMetrics
  narrative: string
  expert_type: string
  /** The rest is missing on runs saved by older versions */
  benchmark_name?: string
  currency?: string
  expert_automation_blocker?: string | null
}

export interface HistorySummary {
  run_id: string
  asset: string
  start_date: string
  end_date: string
  sharpe: number | null
  cagr: number | null
  max_drawdown: number | null
  created_at: string
}

export type DeploymentMode = 'simulation' | 'alpaca_paper'

export interface DeploymentSummary {
  id: string
  run_id: string | null
  mode: DeploymentMode
  strategy: 'trader' | 'expert'
  status: 'active' | 'stopped'
  asset: string
  rules: string
  expert_type: string
  initial_capital: number
  equity: number
  return_pct: number
  currency: string
  as_of: string | null
  cash: number | null
  position_qty: number | null
  last_price: number | null
  trade_count: number
  created_at: string
  last_synced_at: string | null
  last_error: string | null
}

export interface Deployment extends DeploymentSummary {
  dates: string[]
  equity_curve: number[]
  trades: TradeLogEntry[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

/* ── Endpoints ─────────────────────────────────────────────────────────── */

export const runStrategy = async (req: RunRequest) => (await client.post<Tearsheet>('/run', req)).data

/** Reads settings and rules from the prompt without running a backtest. */
export const parseStrategy = async (req: RunRequest) => (await client.post<StrategySpec>('/parse', req)).data

export const getTearsheet = async (runId: string) =>
  (await client.get<Tearsheet>(`/tearsheet/${encodeURIComponent(runId)}`)).data

export const listTearsheets = async () => (await client.get<HistorySummary[]>('/tearsheets')).data

export const getAutomationModes = async () =>
  (await client.get<Record<DeploymentMode, boolean>>('/automation/modes')).data

export const automateStrategy = async (runId: string, mode: DeploymentMode, useExpert: boolean) =>
  (await client.post<Deployment>(`/automate/${encodeURIComponent(runId)}`, { mode, use_expert: useExpert })).data

export const listDeployments = async () => (await client.get<DeploymentSummary[]>('/deployments')).data

export const getDeployment = async (id: string) => (await client.get<Deployment>(`/deployments/${id}`)).data

export const syncDeployment = async (id: string) => (await client.post<Deployment>(`/deployments/${id}/sync`)).data

export const stopDeployment = async (id: string) => (await client.post<Deployment>(`/deployments/${id}/stop`)).data

export const sendChat = async (messages: ChatMessage[], context: Record<string, unknown>) =>
  (await client.post<{ message: string }>('/chat', { messages, strategy_context: context })).data.message

export async function healthCheck(): Promise<void> {
  const { data } = await axios.get(`${API_BASE}/health`, { timeout: 5000 })
  // A proxy or static host may answer 200 with an HTML page.
  if (data?.status !== 'ok') throw new Error('Unexpected health response')
}
