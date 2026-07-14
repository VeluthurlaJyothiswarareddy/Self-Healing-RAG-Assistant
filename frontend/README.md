# Frontend (React + Vite) — SelfHealingRAG

This frontend is a React + Vite single-page app that communicates with the FastAPI backend to provide chat, documents, and source display features.

Prerequisites
- Node 16+ and npm (or yarn)

Quick start (development)
1. Install dependencies:

	npm install

2. Start the dev server:

	npm run dev

3. Open the app in your browser (default: `http://localhost:5173`).

Environment
- Configure the API base URL using environment variables (e.g. `VITE_API_URL`) before running or building. See `vite.config.js` or `src/services/api.js` for usage.

Build

  npm run build
  npm run preview

Docker

Use the repository root `frontend/Dockerfile` to build a production image.

Project structure
- `src/` — React source files
- `src/components/` — UI components (ChatInput, MessageList, Sidebar, etc.)
- `src/pages/` — Page views (ChatPage, LoginPage, RegisterPage)
- `src/services/api.js` — API client used to talk to the backend

Notes
- Start the backend first and ensure `VITE_API_URL` points to the backend base URL.
- The interactive frontend is intended for local development and demo; adjust CORS and auth settings in the backend for production.

