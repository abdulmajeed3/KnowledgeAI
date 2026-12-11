# KnowledgeAI Frontend

React/TypeScript frontend for the KnowledgeAI knowledge management application.

## Tech stack

- **React 18** with TypeScript (strict mode)
- **Vite 5** for development and builds
- **React Router v6** for client-side routing
- **Tailwind CSS v3** for styling
- **Lucide React** for icons
- **Vitest + React Testing Library** for tests
- **MSW v2** for API mocking in tests

## Setup

```bash
cd frontend
npm install
cp ../.env.example .env.local   # Optional: override VITE_API_URL
npm run dev
```

The app runs at `http://localhost:5173`. It proxies `/api` to `http://localhost:8000`.

## Scripts

| Command | Description |
|---------|-------------|
| `npm run dev` | Start dev server |
| `npm run build` | TypeScript check + Vite build |
| `npm run preview` | Preview production build |
| `npm run typecheck` | TypeScript check only |
| `npm run lint` | ESLint check |
| `npm test` | Run tests once |
| `npm run test:watch` | Run tests in watch mode |
| `npm run test:coverage` | Run tests with coverage report |

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `VITE_API_URL` | `http://localhost:8000/api/v1` | Backend API base URL |

## Structure

```
src/
├── app/           # Router and App root
├── components/
│   ├── layout/    # AppShell, Sidebar, Header
│   └── ui/        # Button, Card, Badge, Dialog, Input, Toast, …
├── features/      # Page-level feature modules
│   ├── dashboard/
│   ├── documents/
│   ├── chat/
│   ├── search/
│   └── settings/
├── hooks/         # Custom React hooks
├── lib/           # Utilities (cn, formatBytes, …)
├── services/      # Typed API client
├── styles/        # Global CSS
├── test/          # Test utilities and MSW handlers
└── types/         # Shared TypeScript types
```
