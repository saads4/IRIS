# IRIS — Intelligent Reasoning & Inferential Simulator

> An agentic AI backtesting platform that lets traders describe strategies in plain English and instantly receive a full performance tearsheet — powered by a multi-agent pipeline, real algorithmic finance, and dual data-source modes.

---

## What is IRIS?

IRIS solves a core problem in quantitative trading: most backtesting tools demand either coding expertise or expensive platform subscriptions. IRIS removes both barriers.

A trader types a strategy in natural language:

> *"Buy RELIANCE when the 50-day MA crosses above the 200-day MA, sell when RSI exceeds 70."*

IRIS automatically:

1. **Parses** the intent using an LLM (Groq / Anthropic / OpenRouter)
2. **Simulates** a realistic historical backtest with friction modelling (commission, slippage)
3. **Benchmarks** against a domain-expert algorithm (GARCH, Kalman Filter, Black-Scholes, etc.)
4. **Returns** a clean tearsheet — equity curve, Sharpe ratio, max drawdown, win rate
5. **Optionally automates** the winning strategy for live deployment

---

## 🆕 Dual Data Source Modes

IRIS supports two data source modes, switchable instantly from the **top navigation bar**:

| | 🟠 Angel One Mode | 🟢 YFinance Mode |
|---|---|---|
| **Markets** | Indian NSE / BSE | Global — US, EU, Indian via .NS |
| **Examples** | `RELIANCE`, `INFY`, `NIFTY50` | `AAPL`, `SPY`, `TSLA`, `RELIANCE` |
| **Auth** | API key + TOTP required | Free, no credentials needed |
| **Data latency** | Real-time | 15-min delayed |
| **Best for** | Indian market strategies | US / global strategies |

### Switching modes

Click the **Angel One ↔ YFinance** toggle in the top navigation bar. The mode is remembered in your browser across sessions. All pipeline runs — including expert agents, benchmark fetches, and quote lookups — automatically use the selected provider.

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

M --> G[Automator Agent]
M --> |Tearsheet + Narrative| B

subgraph DataLayer [Data Layer]
  P1[Angel One SmartAPI\nNSE / BSE]
  P2[yfinance\nUS / Global]
  P3[Stooq Fallback]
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
- **Loop control** — accepts iteration requests (*"what if I lower the stop-loss to 3%?"*)
- **Automator trigger** — calls the Automator if the trader approves a strategy

### 2. Trader Strategy Agent

Executes the trader's strategy exactly as parsed:

- Translates structured trading rules into executable simulation logic
- Runs historical backtest with realistic friction (commissions, slippage)
- Returns equity curve, trade log, and performance metrics

### 3. Expert Agents

Six domain-specialist agents act as independent benchmarks. The Manager selects the right one based on strategy type:

| Agent | Domain | Algorithms |
|---|---|---|
| **Risk Analysis** | Risk modelling & stress testing | Monte Carlo GBM, GARCH(1,1), EGARCH |
| **Derivatives & Pricing** | Options & structured products | Black-Scholes-Merton, Binomial Tree (CRR) |
| **Portfolio Construction** | Asset allocation & weight optimisation | Mean-Variance Optimisation (SLSQP), Black-Litterman |
| **Alpha & Signal Research** | Excess return & signal generation | Kalman Filter, Statistical Arbitrage / Pairs Trading |
| **Fixed Income & Rates** | Bond pricing & rate risk | Duration & Convexity, Vasicek Short-Rate Model |
| **Market Microstructure** | Execution quality & order flow | HMM Regime Detection, VWAP/TWAP Scheduling |

### 4. Verifier Agent

Quality gate between simulation and comparison:

- Cross-checks both Trader and Expert outputs against original requirements
- Returns tasks to responsible agents for revision if output is incomplete or inconsistent

### 5. Comparator Agent

Side-by-side performance evaluation:

- Aligns equity curves to a common date index
- Fetches SPY / benchmark equity for three-way comparison
- Produces the unified **performance tearsheet**

### 6. Automator Agent

Live deployment handler — implements the approved strategy into the live trading pipeline.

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
| **Trade Count** | Total number of trades executed |

---

## Technology Stack

| Layer | Technology |
|---|---|
| **LLM / NLP** | Groq (LLaMA 3.3 70B) · Anthropic (Claude) · OpenRouter |
| **Agent Orchestration** | Custom multi-agent loop with parallel `ThreadPoolExecutor` |
| **Backtesting Engine** | Custom Python engine with friction modelling |
| **Data — Indian markets** | Angel One SmartAPI (real-time NSE/BSE) |
| **Data — Global markets** | yfinance (US, EU, Indian .NS/.BO) |
| **Data — Fallback** | Stooq via pandas-datareader |
| **Caching** | Parquet files (pyarrow, 24h TTL) |
| **Algorithms** | NumPy · SciPy · pandas · arch (GARCH) · hmmlearn · pykalman · statsmodels |
| **API Layer** | FastAPI + SQLModel + SQLite |
| **Frontend** | React 18 + TypeScript + Vite + Zustand + Recharts |
| **Auth** | JWT (python-jose) + bcrypt |
| **Deployment** | Docker Compose |

---

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- Git

### 1. Clone

```bash
git clone <your-repo-url> iris
cd iris
```

### 2. Backend setup

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your keys:

```env
# Required for LLM narrative (pick at least one)
GROQ_API_KEY=<your-groq-key>
OPENROUTER_API_KEY=<your-openrouter-key>

# Angel One SmartAPI (required for Angel One mode)
# Get from: https://smartapi.angelbroking.com/
ANGELONE_API_KEY=
ANGELONE_CLIENT_ID=
ANGELONE_PASSWORD=
ANGELONE_TOTP_SECRET=

# Auth
JWT_SECRET=changeme-in-production
admin_email=admin@iris.local
admin_password=ChangeMe123!
```

> **YFinance mode** requires **no API keys** — it works out of the box.
> **Angel One mode** requires all four `ANGELONE_*` credentials.

### 4. Start the backend

```bash
uvicorn app.main:app --reload --port 8000
```

Verify: `http://localhost:8000/health` → `{"status": "ok", "version": "0.2.0"}`

### 5. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` and log in with `admin@iris.local` / `ChangeMe123!`.

---

## Example Strategies

### YFinance mode (US stocks)

```
Buy AAPL when the 20-day SMA crosses above the 50-day SMA and RSI(14) < 60.
Sell when price closes below the 20-day SMA or RSI > 70.
Use 10 bps commission, 5 bps slippage, capital $100,000.
```

```
Pairs trade: go long MSFT, short GOOGL when the spread
exceeds 2 standard deviations from its 60-day mean.
Date range: 2020-01-01 to 2024-12-31.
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

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/run` | Full pipeline: parse → backtest → narrate |
| `POST` | `/api/parse` | Parse strategy to structured spec only |
| `POST` | `/api/backtest` | Alias for `/api/run` (auth-scoped) |
| `GET` | `/api/tearsheet/{run_id}` | Fetch a past tearsheet |
| `GET` | `/api/tearsheets` | List all past runs |
| `POST` | `/api/automate/{run_id}` | Deploy a strategy |
| `GET` | `/api/quote/{symbol}` | Real-time quote (`?provider=angelone\|yfinance`) |
| `GET` | `/api/symbols/search` | Search symbols (`?provider=angelone\|yfinance`) |
| `GET` | `/health` | Health check |
| `POST` | `/auth/login` | Authenticate, receive JWT |
| `GET` | `/auth/me` | Get current user |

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
  "data_provider": "yfinance",
  "groq_api_key": "<optional-override>"
}
```

`data_provider` accepts `"angelone"` (default) or `"yfinance"`.

---

## Project Structure

```
iris/
├── app/
│   ├── agents/              # All agent implementations
│   │   ├── manager.py       # Orchestrator
│   │   ├── trader_strategy.py
│   │   ├── verifier.py
│   │   ├── comparator.py
│   │   ├── automator.py
│   │   └── expert/          # 6 domain expert agents
│   ├── api/                 # FastAPI routers
│   │   ├── strategy.py      # /run, /parse
│   │   ├── backtest.py      # /backtest
│   │   ├── market.py        # /quote, /symbols/search
│   │   ├── tearsheet.py     # /tearsheet, /tearsheets
│   │   ├── automator.py     # /automate
│   │   ├── chat.py          # /chat (LLM proxy)
│   │   └── auth.py          # /auth/login, /auth/me
│   ├── data/
│   │   ├── loader.py        # Unified provider router
│   │   ├── cache.py         # Parquet TTL cache
│   │   └── providers/
│   │       ├── angelone.py  # Angel One SmartAPI
│   │       └── yfinance_provider.py  # Yahoo Finance
│   ├── algorithms/          # Quant algorithm library
│   ├── nlp/                 # LLM parser + prompts + schema
│   ├── engine/              # Backtest runner
│   ├── tearsheet/           # Tearsheet builder + metrics
│   ├── config.py
│   ├── db.py
│   ├── models.py
│   └── main.py
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── TopNavigation.tsx   # Mode toggle (Angel One / YFinance)
│       │   ├── StrategyInputPanel.tsx
│       │   ├── ChatBot.tsx
│       │   └── Tearsheet/
│       ├── pages/
│       ├── store/
│       │   └── irisStore.ts        # Zustand store (dataProvider state)
│       └── api/client.ts
├── requirements.txt
├── .env.example
├── docker-compose.yml
└── README.md
```

---

## Troubleshooting

| Issue | Fix |
|---|---|
| **Angel One: "credentials not configured"** | Add all four `ANGELONE_*` keys to `.env` and restart the backend |
| **yfinance: no data for symbol** | Use bare symbol for US (`AAPL`), bare for Indian (`RELIANCE` auto-adds `.NS`) |
| **Charts empty after run** | Hard-refresh (`Ctrl+Shift+R`). Check backend logs. |
| **Auth fails** | Ensure backend is on port 8000 and `VITE_API_BASE=http://localhost:8000` in `frontend/.env` |
| **Port already in use** | Change `--port 8001` and update `VITE_API_BASE` in `frontend/.env` |
| **Cache write errors** | Run `pip install pyarrow` in your venv |
| **Unicode log errors on Windows** | Set `PYTHONUTF8=1` in your shell or use `chcp 65001` |

---

## Roadmap

- [x] Dual data source modes (Angel One + yfinance) with UI toggle
- [x] 6 domain expert agents with real quant algorithms
- [x] LLM narrative generation (Groq / Anthropic / OpenRouter)
- [x] JWT authentication + user management
- [x] Strategy history with persistent tearsheets (SQLite)
- [x] AI chat assistant with market context
- [ ] Multi-asset portfolio backtesting
- [ ] Live paper trading integration
- [ ] Strategy versioning and A/B comparison
- [ ] Conversational iteration ("what if I tighten the stop-loss?")
- [ ] Sentiment signal ingestion (news, earnings)
- [ ] PDF tearsheet export
- [ ] WebSocket real-time progress streaming

---

## License

MIT License. See `LICENSE` for details.
