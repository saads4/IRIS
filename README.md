# IRIS — Intelligent Reasoning & Inferential Simulator

> An agentic AI backtesting platform that lets traders describe strategies in plain English and instantly receive a full performance tearsheet — powered by a multi-agent pipeline, real algorithmic finance, and dual data-source modes.

---

## What is IRIS?

IRIS solves a core problem in quantitative trading: most backtesting tools demand either coding expertise or expensive platform subscriptions. IRIS removes both barriers.

A trader types a strategy in natural language:

> *"Buy RELIANCE when the 50-day MA crosses above the 200-day MA, sell when RSI exceeds 70."*

IRIS automatically:

1. **Parses** the intent using an LLM (Groq / Anthropic / OpenRouter), or a built-in rule parser when no key is set
2. **Simulates** a realistic historical backtest with friction modelling (commission, slippage)
3. **Benchmarks** against a domain-expert algorithm (GARCH, Kalman Filter, Black-Scholes, etc.)
4. **Returns** a clean tearsheet — equity curve, Sharpe ratio, max drawdown, win rate
5. **Optionally automates** the strategy with paper trading: a local simulation or your Alpaca paper account

---

## 🆕 Dual Data Source Modes

IRIS supports two data source modes, switchable instantly from the **top navigation bar**:

| | 🟠 Angel One Mode | 🟢 YFinance Mode |
|---|---|---|
| **Markets** | Indian NSE / BSE | Global — US, EU, Indian via .NS |
| **Examples** | `RELIANCE`, `INFY`, `NIFTY50` | `AAPL`, `SPY`, `TSLA`, `RELIANCE` |
| **Auth** | API key + TOTP required | Free, no credentials needed |
| **Benchmark** | NIFTY 50 | SPY |
| **Best for** | Indian market strategies | US / global strategies |

### Switching modes

Click the **Angel One ↔ YFinance** toggle in the top navigation bar. The mode is remembered in your browser across sessions. Runs, expert agents, and benchmarks all use the selected provider.

### Symbol conventions

| Mode | Indian stocks | US stocks | Indices |
|---|---|---|---|
| Angel One | `RELIANCE`, `INFY` | ❌ (NSE/BSE only) | `NIFTY50`, `BANKNIFTY` |
| YFinance | `RELIANCE` (auto → .NS) | `AAPL`, `SPY`, `TSLA` | `NIFTY`, `SENSEX` |

---

## System Architecture

```mermaid
flowchart TD

A[Trader / User] --> B[React Frontend]
B --> C[FastAPI Backend]

C --> M[Manager / Orchestrator Agent]

M --> D1[Trader Strategy Agent]
M --> D2[Expert Agent\nRisk / Derivatives / Portfolio\nAlpha / Fixed Income / Microstructure]

D1 --> E[Verifier Agent]
D2 --> E

E --> F[Comparator Agent]
F --> M

M --> G[Automator\nSimulation / Alpaca paper]
M --> |Tearsheet + Narrative| B

subgraph DataLayer [Data Layer]
  P1[Angel One SmartAPI\nNSE / BSE]
  P2[yfinance\nUS / Global]
  Cache[(Parquet Cache\n24h TTL)]
end

D1 & D2 & F --> DataLayer
```

---

## Agent Pipeline

### 1. Manager / Orchestrator Agent

The central brain of IRIS. Responsible for:

- **NLP parsing** of the trader's plain-English strategy prompt via LLM
- **Task allocation** — dispatches jobs to the Trader Strategy Agent and selects the appropriate Expert Agent based on strategy type
- **Result synthesis** — translates the Comparator's tearsheet into plain English narrative
- **Automation** — hands an approved strategy to the Automator

### 2. Trader Strategy Agent

Executes the trader's strategy exactly as parsed:

- Translates structured trading rules into executable simulation logic
- Runs historical backtest with realistic friction (commissions, slippage)
- Returns equity curve, trade log, and performance metrics

### 3. Expert Agents

Six domain-specialist agents act as independent benchmarks. Pick one in the form, or let Auto-fill choose from your description. Each one trades the same period with the same costs as your strategy:

| Agent | Domain | Algorithms |
|---|---|---|
| **Risk Analysis** | Risk modelling & stress testing | Volatility targeting with GARCH(1,1), EGARCH, Monte Carlo range |
| **Derivatives & Pricing** | Options & structured products | Black-Scholes-Merton, Binomial Tree (CRR) |
| **Portfolio Construction** | Asset allocation & weight optimisation | Mean-Variance Optimisation (SLSQP), Black-Litterman |
| **Alpha & Signal Research** | Excess return & signal generation | Kalman Filter, Statistical Arbitrage / Pairs Trading |
| **Fixed Income & Rates** | Bond pricing & rate risk | Duration & Convexity, Vasicek Short-Rate Model (60% of its curve is a simulated rate path) |
| **Market Microstructure** | Execution quality & order flow | HMM Regime Detection, VWAP/TWAP Scheduling |

### 4. Verifier Agent

Quality gate between simulation and comparison:

- Cross-checks both Trader and Expert outputs against original requirements
- Has the responsible agent run again if its output is incomplete or inconsistent

### 5. Comparator Agent

Side-by-side performance evaluation:

- Aligns equity curves to a common date index
- Fetches the market benchmark (SPY or NIFTY 50) for three-way comparison
- Produces the unified **performance tearsheet**

### 6. Automator

Follows a strategy forward from the day you deploy it. Rules are checked once per completed daily bar.

| Mode | What it does |
|---|---|
| **Local simulation** | Simulated cash and fills at the next open. Works for your strategy and most experts. |
| **Alpaca paper account** | Sends orders to your Alpaca **paper** account. Needs `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`; US stocks and your own strategy only. |

IRIS never trades real money: the Alpaca host is fixed to the paper API. Active deployments update every `AUTOMATION_SYNC_MINUTES` while the backend is running, and catch up after downtime. View, sync and stop them on the **Paper Trading** page.

---

## Performance Tearsheet

| Metric | Description |
|---|---|
| **Equity Curve** | Portfolio value over time vs. expert vs. benchmark |
| **Sharpe Ratio** | Annualised risk-adjusted return |
| **Sortino Ratio** | Downside-deviation adjusted return |
| **Max Drawdown** | Largest peak-to-trough decline |
| **CAGR** | Compound annual growth rate |
| **Calmar Ratio** | CAGR / Max Drawdown |
| **Win Rate** | Percentage of profitable trades |
| **Volatility** | Annualised standard deviation of returns |
| **Closed Trades** | Number of trades closed |

---

## Technology Stack

| Layer | Technology |
|---|---|
| **LLM / NLP** | Groq (LLaMA 3.3 70B) · Anthropic (Claude) · OpenRouter |
| **Agent Orchestration** | Custom multi-agent loop with parallel `ThreadPoolExecutor` |
| **Backtesting Engine** | Custom Python engine with friction modelling |
| **Data — Indian markets** | Angel One SmartAPI (NSE/BSE) |
| **Data — Global markets** | yfinance (US, EU, Indian .NS/.BO) |
| **Caching** | Parquet files (pyarrow, 24h TTL) |
| **Algorithms** | NumPy · SciPy · pandas · arch (GARCH) · hmmlearn · statsmodels |
| **API Layer** | FastAPI + SQLModel + SQLite |
| **Frontend** | React 19 + TypeScript + Vite + Zustand + Recharts |
| **Deployment** | Docker Compose |

---

## Getting Started

Needs Python 3.10+ and Node.js 20.19+ or 22.12+.

```bash
python -m venv venv
venv\Scripts\activate            # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # optional: add keys
uvicorn app.main:app --port 8000

# in a second terminal
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` and choose **YFinance** in the top bar: it needs no keys.
See [RUN_LOCAL.md](RUN_LOCAL.md) for configuration, tests, Docker and troubleshooting.

> IRIS has no login. Keep it on your own machine or behind your own access control.

---

## Example Strategies

### YFinance mode (US stocks)

```
Buy AAPL when the 20-day SMA crosses above the 50-day SMA and RSI(14) < 60.
Sell when price closes below the 20-day SMA or RSI > 70.
Use 10 bps commission, 5 bps slippage, capital $100,000.
```

### Angel One mode (Indian markets)

```
Buy RELIANCE when MACD histogram turns positive, sell when it turns negative.
Capital ₹10,00,000. Commission 10 bps. Date range 2022-01-01 to 2024-12-31.
```

```
Go long INFY when Bollinger Band width contracts below 2%.
Exit on 3% trailing stop. Date range: 2021-01-01 to 2024-12-31.
```

---

## API Reference

Interactive docs: `http://localhost:8000/docs`.

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/run` | Full pipeline: parse → backtest → narrate (`/api/backtest` is an alias) |
| `POST` | `/api/parse` | Parse a strategy without running it |
| `GET` | `/api/tearsheets` | List past runs |
| `GET` | `/api/tearsheet/{run_id}` | Fetch a past tearsheet |
| `GET` | `/api/automation/modes` | Which automation modes are configured |
| `POST` | `/api/automate/{run_id}` | Deploy: `{"mode": "simulation" \| "alpaca_paper", "use_expert": false}` |
| `POST` | `/api/automate/strategy` | Deploy a strategy spec without a run |
| `GET` | `/api/deployments`, `/api/deployments/{id}` | List deployments, or fetch one with its trades |
| `POST` | `/api/deployments/{id}/sync`, `/stop` | Re-evaluate now, or stop |
| `POST` | `/api/chat` | Ask the IRIS assistant |
| `GET` | `/api/quote/{symbol}` | Latest quote (`?provider=angelone\|yfinance`) |
| `GET` | `/api/symbols/search` | Search symbols (`?provider=angelone\|yfinance`) |
| `GET` | `/health` | Health check |

### `/api/run` request body

```json
{
  "prompt": "Buy AAPL when 50-day MA crosses above 200-day MA...",
  "asset": "AAPL",
  "start_date": "2022-01-01",
  "end_date": "2024-12-31",
  "initial_capital": 100000,
  "commission_bps": 10,
  "slippage_bps": 5,
  "max_position_pct": 1.0,
  "monte_carlo_paths": 1000,
  "expert_type": "risk_analysis",
  "data_provider": "yfinance"
}
```

Only `prompt` is required. Fields you send win over settings found in the prompt; fields you leave out are read from it.
`data_provider` accepts `"angelone"` (default) or `"yfinance"`.

---

## Project Structure

```
app/
├── agents/        # Manager, trader, verifier, comparator, and expert/ (domain agents)
├── algorithms/    # Quant library: risk, pricing, portfolio, alpha, fixed income, microstructure
├── api/           # FastAPI routers
├── automation/    # Paper trading: local simulation and Alpaca paper account
├── data/          # Loader, parquet cache, Angel One and yfinance providers
├── engine/        # Indicators and the event-driven backtest
├── nlp/           # LLM parser, built-in rule parser, schemas, prompts
├── signals/       # Indicator functions
├── tearsheet/     # Metrics and tearsheet builder
└── main.py
frontend/src/
├── api/           # Typed API client
├── components/    # Lab form, pipeline, chat, automate dialog, Tearsheet/
├── pages/         # Strategy Lab, History, Paper Trading, Settings
└── store/         # Zustand store
scripts/           # seed_cache.py (pre-download data), benchmark.py (algorithm timings)
tests/
```

---

## Roadmap

- [x] Dual data source modes (Angel One + yfinance) with UI toggle
- [x] 6 domain expert agents with real quant algorithms
- [x] LLM narrative generation (Groq / Anthropic / OpenRouter)
- [x] Strategy history with persistent tearsheets (SQLite)
- [x] AI chat assistant with market context
- [ ] Multi-asset portfolio backtesting, including pairs trades
- [x] Paper trading (local simulation and Alpaca paper account)
- [ ] Strategy versioning and A/B comparison
- [ ] Conversational iteration ("what if I tighten the stop-loss?")
- [ ] Sentiment signal ingestion (news, earnings)
- [ ] PDF tearsheet export
- [ ] WebSocket real-time progress streaming

---

## License

MIT License.
