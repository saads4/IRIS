# IRIS — Running Locally

## Prerequisites

- **Python 3.10+**
- **Node.js 18+**
- Git

---

## 1. Clone the repo

```bash
git clone <your-repo-url> iris
cd iris
```

---

## 2. Backend setup

```bash
# Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# Install all dependencies (includes yfinance + pyarrow)
pip install -r requirements.txt
```

---

## 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Auth
JWT_SECRET=changeme
admin_email=admin@iris.local
admin_password=ChangeMe123!

# LLM (at least one required for narrative generation)
GROQ_API_KEY=<your-groq-key>
OPENROUTER_API_KEY=<your-openrouter-key>
OPENROUTER_MODEL=meta-llama/llama-3-8b-instruct:free

# Angel One SmartAPI (only required for Angel One mode)
# Get from: https://smartapi.angelbroking.com/
ANGELONE_API_KEY=
ANGELONE_CLIENT_ID=
ANGELONE_PASSWORD=
ANGELONE_TOTP_SECRET=
```

> **YFinance mode** works without any API keys.
> **Angel One mode** requires all four `ANGELONE_*` credentials.

---

## 4. Start the backend

```bash
# Windows — set UTF-8 to avoid log encoding errors
set PYTHONUTF8=1
uvicorn app.main:app --reload --port 8000

# macOS / Linux
PYTHONUTF8=1 uvicorn app.main:app --reload --port 8000
```

Verify at `http://localhost:8000/health` → `{"status": "ok", "version": "0.2.0"}`

---

## 5. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open the URL shown (usually `http://localhost:5173`).
Hard-refresh (`Ctrl+Shift+R`) if styles look stale.

---

## 6. Log in

Default admin credentials:

- **Email**: `admin@iris.local`
- **Password**: `ChangeMe123!`

---

## 7. Choose your data source

Click the **Angel One ↔ YFinance** toggle in the top navigation bar.

| Mode | Use when |
|---|---|
| 🟠 **Angel One** | Trading Indian NSE/BSE stocks (RELIANCE, INFY, NIFTY50) with Angel One credentials |
| 🟢 **YFinance** | Trading US/global stocks (AAPL, SPY, TSLA) — no credentials needed |

The selection persists across sessions in your browser localStorage.

---

## 8. Run a sample strategy

### YFinance mode (US stocks)

Switch to **YFinance** mode, then paste into the Strategy Input box:

```
Buy AAPL when the 20-day SMA crosses above the 50-day SMA and RSI(14) < 60.
Sell when price closes below the 20-day SMA or RSI > 70.
Capital $100,000. Commission 10 bps. Slippage 5 bps.
Date range: 2020-01-01 to 2024-12-31.
```

### Angel One mode (Indian markets)

Switch to **Angel One** mode (credentials required), then try:

```
Buy RELIANCE when MACD histogram turns positive, sell when it turns negative.
Capital ₹10,00,000. Commission 10 bps.
Date range: 2022-01-01 to 2024-12-31.
```

Click **RUN IRIS** — the equity curve and tearsheet should render within seconds.

---

## 9. Running tests

```bash
pytest tests/ -v
```

---

## Troubleshooting

| Issue | Fix |
|---|---|
| **Angel One: credentials error** | Add all four `ANGELONE_*` keys to `.env` and restart |
| **yfinance: no data** | US tickers: use bare symbol (`AAPL`). Indian: use bare (`RELIANCE` auto-adds `.NS`) |
| **Charts empty** | Hard-refresh (`Ctrl+Shift+R`). Check backend logs for errors |
| **Auth fails** | Ensure backend is on port 8000 and `VITE_API_BASE=http://localhost:8000` in `frontend/.env` |
| **UnicodeEncodeError in logs** | Set `PYTHONUTF8=1` before starting uvicorn |
| **Cache write errors (pyarrow)** | Run `pip install pyarrow` in your venv |
| **Port already in use** | Change `--port 8001` and update `VITE_API_BASE` in `frontend/.env` |

---

## Docker (optional)

```bash
docker compose up --build
```

Starts both backend (port 8000) and frontend (port 5173) together.

---

## Environment variable reference

| Variable | Required | Description |
|---|---|---|
| `JWT_SECRET` | ✅ | Secret key for JWT token signing |
| `admin_email` | ✅ | Default admin login email |
| `admin_password` | ✅ | Default admin login password |
| `GROQ_API_KEY` | ⚡ Recommended | Groq key for fast LLM narrative |
| `OPENROUTER_API_KEY` | Optional | OpenRouter key (alternative LLM) |
| `ANGELONE_API_KEY` | Angel One mode only | SmartAPI key |
| `ANGELONE_CLIENT_ID` | Angel One mode only | SmartAPI client ID |
| `ANGELONE_PASSWORD` | Angel One mode only | SmartAPI password |
| `ANGELONE_TOTP_SECRET` | Angel One mode only | TOTP secret for 2FA |
