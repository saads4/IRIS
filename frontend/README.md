# IRIS frontend

React + TypeScript + Vite. Setup is in [RUN_LOCAL.md](../RUN_LOCAL.md).

| Command | What it does |
|---|---|
| `npm run dev` | Dev server on port 5173; forwards `/api` to the backend |
| `npm run lint` | ESLint |
| `npm run build` | Type-check and build to `dist/` |

| Variable (`frontend/.env`) | Default | Use |
|---|---|---|
| `VITE_BACKEND_PORT` | `8000` | Backend port on this machine |
| `VITE_BACKEND_URL` | | Full backend URL for the dev proxy (used by Docker) |
| `VITE_API_BASE` | | Backend origin for builds hosted separately from it |
