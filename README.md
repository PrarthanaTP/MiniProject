# AI Codebase Onboarding Assistant

Paste a public GitHub repository (or upload a ZIP) and get a project overview, file explorer,
dependency graph, reading order, and a Q&A assistant whose answers cite exact file lines.

```
ai-onboarding/
├── README.md
├── .gitignore
├── .github/workflows/ci.yml          CI: backend tests + frontend tests/build
├── backend/
│   ├── requirements.txt              core deps (runs everything, no heavy ML downloads)
│   ├── requirements-vectors.txt      + ChromaDB / sentence-transformers (semantic search)
│   ├── requirements-dev.txt          + pytest, ruff
│   ├── .env.example
│   ├── Dockerfile
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py                   FastAPI app, CORS, startup
│   │   ├── config.py                 settings from environment / .env
│   │   ├── api/routes/repositories.py   all HTTP endpoints
│   │   ├── database/models.py        SQLAlchemy tables
│   │   ├── database/connection.py    engine, sessions, SQLite WAL
│   │   ├── analyzer/                 PURE analysis (no web/DB imports)
│   │   │   ├── scanner.py            walk files, skip junk/binaries/symlinks
│   │   │   ├── language_detector.py  languages, frameworks, libraries, tooling
│   │   │   ├── parser.py             symbols + imports (Tree-sitter, regex fallback)
│   │   │   ├── dependency_analyzer.py  resolve imports, build graph, find cycles
│   │   │   └── entrypoint_detector.py  heuristic entry points
│   │   ├── services/
│   │   │   ├── repository_loader.py  SAFE zip extraction + GitHub download
│   │   │   ├── reading_order.py      recommended reading order
│   │   │   ├── overview_generator.py facts -> markdown overview (LLM or template)
│   │   │   └── pipeline.py           the background job that ties it together
│   │   └── rag/
│   │       ├── chunker.py            chunks with path + line numbers
│   │       ├── keyword.py            dependency-free BM25
│   │       ├── embedder.py           optional ChromaDB + sentence-transformers
│   │       ├── retriever.py          hybrid retrieval + grounded answers
│   │       └── generator.py          optional LLM call
│   └── tests/                        loader, analyzer, retrieval, end-to-end API
└── frontend/
    ├── package.json  vite.config.js  index.html  .env.example
    └── src/
        ├── main.jsx  App.jsx  index.css
        ├── services/api.js           axios client + error messages
        ├── utils/                    tree.js (+test), colors.js
        ├── components/               Navbar, ProgressStepper, QueryState, FileExplorer,
        │                             CodeViewer, DependencyGraph, ChatBot
        └── pages/                    Home, Dashboard, Overview, Files, Architecture,
                                      ReadingPath, Ask, NotFound
```

## Run it locally

Requires Python 3.11+ and Node 20+.

```bash
# 1) Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                          # add requirements-vectors.txt for semantic search
cp .env.example .env                                     # add GEMINI_API_KEY for AI-powered answers
uvicorn app.main:app --reload --port 8000                # API docs: http://localhost:8000/docs

# 2) Frontend (new terminal)
cd frontend
npm install
npm run dev                                              # http://localhost:5173
```

Open http://localhost:5173, paste `https://github.com/pallets/click` (or upload a ZIP), and wait for analysis.

### What works without any keys
| Missing | Behaviour |
|---|---|
| `GEMINI_API_KEY` | AI-generated answers are unavailable; chat falls back to relevant code locations. |
| `chromadb` / `sentence-transformers` | Keyword (BM25) retrieval is used instead of semantic search. |
| `tree-sitter` grammars | A regex parser is used for Python and JS/TS. |

## Test

```bash
cd backend && pip install -r requirements-dev.txt && pytest -q
cd frontend && npm test
```

## API

| Method | Path |
|---|---|
| POST | `/api/repositories/github` `{ "url": "https://github.com/owner/name" }` |
| POST | `/api/repositories/upload` (multipart `file`) |
| GET | `/api/repositories/{id}/status` `/overview` `/technologies` `/files` `/symbols` `/dependencies` `/graph` `/reading-order` |
| GET | `/api/repositories/{id}/file?path=...` |
| GET / POST | `/api/repositories/{id}/chat` |
| DELETE | `/api/repositories/{id}` |

## Deploy

**Backend** needs a persistent disk (SQLite, extracted repos and the search index live in `DATA_DIR`).

```bash
cd backend
fly launch --no-deploy --name onboard-api
fly volumes create data --size 3
#  fly.toml:  [mounts] source="data" destination="/data"   and   internal_port = 8080
fly secrets set GEMINI_API_KEY=your_gemini_api_key CORS_ORIGINS=https://your-app.vercel.app
fly deploy
```

**Frontend**: set `VITE_API_URL=https://onboard-api.fly.dev/api`, then `vercel --prod` (or Netlify).
After your first `npm install`, commit `package-lock.json` and switch CI to `npm ci`.

## Security notes
- Uploaded and downloaded code is never executed, only read as text.
- ZIPs are rejected for path traversal, symlinks, too many entries, or too many *actual* extracted bytes.
- `GET /file` only serves files recorded by the scanner and re-checks the resolved path stays inside the repo.
- Only `https://github.com/<owner>/<name>` URLs are accepted. No other hosts are ever fetched.
- Before a public launch add rate limiting (e.g. `slowapi`) and a cleanup job for old repositories.

## Known limits
- Dependency analysis is static imports only: no dynamic imports or runtime wiring. The UI says so.
- Entry points and reading order are heuristics.
- Deep parsing covers Python, JavaScript, TypeScript. Other languages are listed and searchable but not parsed.
- Analysis runs in FastAPI background tasks on one process; move to a job queue (RQ/Arq + Redis) before scaling out.
