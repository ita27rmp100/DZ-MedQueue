# DZ-MedQueue — Frontend

Patient, reception (secretariat) and doctor interfaces for **DZ-MedQueue**, a smart medical queue management application. This repository contains the **frontend only** (React + Vite); all persistence, authentication and authoritative queue calculations belong to the future FastAPI backend.

## Quick start

```bash
npm install
cp .env.example .env   # optional; mock mode is enabled by default
npm run dev            # http://localhost:5173
```

### Demo accounts (mock mode)

| Role        | Email                     | Password         |
| ----------- | ------------------------- | ---------------- |
| Patient     | `patient@medqueue.dz`     | `patient123`     |
| Secrétariat | `secretariat@medqueue.dz` | `secretariat123` |
| Médecin     | `docteur@medqueue.dz`     | `docteur123`     |

The login page also has one-click role prefill buttons. New patient accounts can be created via **Créer un compte patient**.

Mock data lives in memory and is persisted in `sessionStorage` (`dz_medqueue_mock_state`) per browser tab so reloads keep the demo state. Use the **Simulation → Réinitialiser la démo** menu in the top bar to restore the seed data. **Simulation → Simuler un démarrage à froid** previews the Render free-tier cold-start waiting banner (~30 s) and `GET /health` polling.

## Environment variables

| Variable                       | Default | Purpose                                                               |
| ------------------------------ | ------- | --------------------------------------------------------------------- |
| `VITE_USE_MOCK_API`            | `true`  | `true` = isolated client mock; `false` = real HTTP requests via Axios |
| `VITE_API_BASE_URL`            | `/api`  | FastAPI base URL (e.g. `http://localhost:8000`)                       |
| `VITE_COLD_START_THRESHOLD_MS` | `3000`  | Delay before displaying the slow-backend waiting message              |
| `VITE_MOCK_LATENCY_MS`         | `220`   | Simulated latency so loading skeletons are visible                    |

## Scripts

```bash
npm run dev           # Vite dev server
npm run build         # Production bundle in dist/
npm run preview       # Serve the production bundle locally
npm run lint          # ESLint 9 flat config
npm run format        # Prettier write
npm run format:check  # Prettier check
npm test              # Node test runner: pure queue/state-machine unit tests
```

## Features

- Role-aware routes (`/login`, `/register`, `/patient/*`, `/secretary/*`, `/doctor/*`), 403 and 404 pages.
- Patient: dashboard with live ticket status, online ticket creation (specialty, doctor, reason), QR code carrying only an opaque ticket ID, ticket tracking timeline, history.
- Secrétariat: day creation/open/close, live queue table with search and status filter, call patient, mark absent, insert emergency at the head of the queue, +10 min delay simulation, ticket details dialog.
- Médecin: consultation dashboard, start/complete consultation controls, waiting queue overview.
- French primary UI and complete Arabic RTL translation (`document.documentElement.dir`), logical CSS utilities.
- Loading skeletons, empty states, error states, confirmation dialogs and toasts.
- Poll-based live queue refresh (~10 s) with pause when the tab is hidden.
- Strict ticket state machine in the UI (`EN_ATTENTE → APPELE → EN_CONSULTATION → TERMINE` or `ABSENT`); the FastAPI backend remains authoritative.
- Local queue estimates are explicitly labeled **indicative**; the backend will supply official times.

## Architecture

```
src/
  services/     Axios client, auth/clinic service boundary, token storage
  mocks/        Isolated mock backend + CSV/JS seed data (dev only)
  store/        Zustand stores (auth, clinic, UI)
  hooks/        Live polling, my tickets, async action wrapper, i18n, toast
  utils/        Constants, state machine, pure estimator, stats, formatting, errors
  i18n/         French + Arabic dictionaries
  routes/       Protected routes and role-based nav config
  components/   Common UI, layout shell, forms, dashboard, queue, ticket widgets
  pages/        Auth, patient, secretary, doctor, 404
  styles/       Tailwind entry and design tokens
```

Components and stores never call Axios or the mock backend directly: they go through `src/services/authService.js` and `src/services/clinicService.js`. Switching to FastAPI means setting `VITE_USE_MOCK_API=false` and pointing `VITE_API_BASE_URL` at the backend; the service layer already documents the expected endpoints (`/auth/login`, `/auth/register`, `/auth/me`, `/health`, `/bootstrap`, `/consultation-days`, `/tickets`, `/tickets/{id}/status`).

> **Mock vs backend boundary:** mock authentication, RBAC, state transitions, delays and estimates are demonstration-only. FastAPI must enforce authentication, role authorization, transition validity, uniqueness and official wait-time computation.
