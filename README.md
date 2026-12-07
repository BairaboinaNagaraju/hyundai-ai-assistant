# Hyundai AI Automotive Assistant

A full-stack Hyundai brochure-grounded automotive consultant using retrieval-augmented generation (RAG). The repository contains a React/TypeScript frontend, FastAPI backend, Supabase Auth integration, PostgreSQL + pgvector storage, PDF extraction, OpenAI-compatible embeddings, semantic retrieval and source-grounded answers.

## What is implemented

- Email/password sign-up and sign-in through Supabase Auth; API routes require a verified Supabase access token.
- Authenticated document listing, PDF upload and deletion.
- PDF text extraction with PyMuPDF, chunking, OpenAI-compatible embeddings and pgvector indexing.
- Per-user retrieval isolation: vector search is filtered by authenticated owner ID.
- Grounded chat responses with source document names and page numbers.
- Prompt rules prohibit unsupported specifications and instruct the assistant to say when brochures do not contain an answer.
- Responsive dark automotive UI, quick prompts, document processing states and mobile navigation.

## Architecture

```text
React + Vite
   | Supabase Auth access token
   v
FastAPI API ---- PyMuPDF PDF extraction
   |                         |
   | embeddings              | chunks + metadata
   v                         v
LLM provider            PostgreSQL + pgvector
(OpenAI / Gemini /           |
 Ollama-compatible)          |
   |                         |
   +---- semantic retrieval--+
               |
               v
       chat completion
       + answer + source pages
```

## Prerequisites

- Python 3.11+
- Node.js 20+
- A Supabase project with PostgreSQL and pgvector enabled
- An OpenAI-compatible API key with access to the configured chat and embedding models (OpenAI, Google Gemini, or a local Ollama server)

## 1. Configure Supabase

1. Create a Supabase project.
2. Open **SQL Editor** and run `supabase-schema.sql` from this repository.
3. In Project Settings → API, copy the project URL, anon key and JWT signing secret (for legacy HS256 projects).
4. Copy the PostgreSQL connection string from Project Settings → Database. Use the connection string format accepted by psycopg.
5. In Authentication → Providers, enable Email. Configure email confirmation according to your test/deployment needs.

> The backend verifies HS256 tokens with `SUPABASE_JWT_SECRET` and asymmetric tokens (for example ES256) against the project's published JWKS endpoint. Configure the secret for legacy projects; asymmetric projects work without it. Do not disable token verification.

## 2. Run the backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Fill every required value in .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API health check: `http://localhost:8000/health`  
Interactive API docs: `http://localhost:8000/docs`

The first PDF upload is processed synchronously by the API request. PDF bytes are mirrored in Postgres (`brochures.file_data`) so previews survive container restarts; for large-scale production, move ingestion into a background worker/queue and use private object storage rather than local disk.

### Optional: run fully locally with Ollama

The RAG pipeline works with any OpenAI-compatible endpoint. To run without an OpenAI key:

```bash
ollama pull nomic-embed-text
ollama pull llama3.2:3b
```

Set these values in `backend/.env`:

```env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_CHAT_MODEL=llama3.2:3b
OPENAI_EMBEDDING_MODEL=nomic-embed-text
EMBEDDING_DIM=1536
```

`nomic-embed-text` emits 768 dimensions; the backend zero-pads vectors to the `vector(1536)` column, which preserves cosine similarity.

### Google Gemini free tier

For a zero-cost hosted backend, point the same client at Gemini's OpenAI-compatible endpoint and create a free key at <https://aistudio.google.com/apikey>:

```env
OPENAI_API_KEY=<google-ai-studio-key>
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_CHAT_MODEL=gemini-3.5-flash
OPENAI_EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIM=1536
```

`gemini-embedding-001` emits 3072 dimensions; the backend truncates them to the `vector(1536)` column (Matryoshka truncation), and pgvector's cosine distance normalizes the result. Gemini's free tier has per-minute and per-day quotas, so it is intended for demos rather than sustained traffic. For paid production use, remove `OPENAI_BASE_URL` and use a real `OPENAI_API_KEY` with the default OpenAI models.

## 3. Run the frontend

```bash
cd frontend
npm install
cp .env.example .env
# Set VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY and VITE_API_URL
npm run dev
```

Open `http://localhost:5173`. Create an account, sign in, upload official Hyundai PDF brochures and ask questions in the AI Consultant tab.

## 4. Deploy

### Live deployment

| Component | URL |
| --- | --- |
| Frontend | <https://hyundai-ai-assistant-rho.vercel.app> |
| Backend API | <https://hyundai-ai-api.onrender.com> |
| API health check | <https://hyundai-ai-api.onrender.com/health> |
| API docs | <https://hyundai-ai-api.onrender.com/docs> |
| Demo video | <https://bairaboinanagaraju.github.io/hyundai-ai-assistant/> |
| Source | <https://github.com/BairaboinaNagaraju/hyundai-ai-assistant> |

The Render service is defined by `render.yaml` (Docker, free plan, health check `/health`). The live backend uses Google Gemini's free tier through its OpenAI-compatible endpoint (`gemini-3.5-flash` for chat, `gemini-embedding-001` for embeddings) so no card is required. To switch to OpenAI, replace the `OPENAI_API_KEY`, `OPENAI_BASE_URL` and model variables with OpenAI values and re-upload the brochures. The Vercel project uses root directory `frontend`, framework preset Vite, output directory `dist`, and the `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` and `VITE_API_URL` environment variables.

Free Render instances sleep after inactivity, so the first request after a pause can take around 50 seconds.

### Demo account

The deployed app includes a seeded demo account with the official Hyundai Alcazar and Creta brochures already indexed using Gemini embeddings:

- Email: `demo@hyundai-ai.app`
- Password: `HyundaiDemo2026!`

This account is intended for reviews and demos. Do not store private data in it.

> Embeddings are model-specific. Brochures indexed with Ollama (`nomic-embed-text`), Gemini (`gemini-embedding-001`) or OpenAI (`text-embedding-3-small`) live in different vector spaces. Switching providers requires re-uploading/re-indexing the brochures.

### Deploy from scratch

- Backend on Render: <https://render.com/deploy?repo=https://github.com/BairaboinaNagaraju/hyundai-ai-assistant>
- Frontend on Vercel: import <https://github.com/BairaboinaNagaraju/hyundai-ai-assistant> at <https://vercel.com/new>, set the root directory to `frontend`, and add the variables listed above.

Set the backend variables from `backend/.env.example`, then set `VITE_API_URL` on the frontend to the deployed Render URL and add the frontend origin to `CORS_ORIGINS` on the backend.

### Backend (Render, Railway or similar)

- Create a Web Service using `backend/Dockerfile` (or use Python runtime with `pip install -r requirements.txt`).
- Set the root directory to `backend` if the platform supports it; if building from repository root, adjust the Dockerfile path/build context accordingly.
- Add all variables from `backend/.env.example` in the host's secret environment settings.
- Set `CORS_ORIGINS` to the exact deployed frontend origin(s).
- Attach persistent disk/object storage for uploaded PDFs. The included local filesystem implementation is suitable for a single-instance demo, not horizontally scaled production.

### Frontend (Vercel or Netlify)

- Set the project root to `frontend`.
- Build command: `npm run build`.
- Output directory: `dist`.
- Add `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, and `VITE_API_URL`.
- Add the deployed frontend origin to backend `CORS_ORIGINS`.

### GitHub

Create an empty GitHub repository, then from this folder run:

```bash
git init
git add .
git commit -m "Build Hyundai AI automotive assistant"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```

## RAG behavior and guardrails

1. PDF upload validates file type and size.
2. PyMuPDF extracts page text. Pages are split into overlapping chunks.
3. The configured embedding model (`text-embedding-3-small` by default, `gemini-embedding-001` in the free-tier deployment) creates vectors in the `vector(1536)` column; longer Gemini vectors are truncated.
4. Chunks, owner IDs, document IDs and page numbers are stored in pgvector.
5. Each question is embedded and searched by cosine distance, restricted to the signed-in user's documents.
6. The retrieved passages are sent to the chat model with strict instructions to use only the excerpts, state missing information and cite source/page references.

Scanned/image-only PDFs currently fail with a clear processing error because OCR is not included. Add an OCR pipeline (for example Tesseract or a managed document OCR service) if scanned brochures must be supported.

## Important production hardening before public launch

- Use Supabase JWKS verification if the project uses asymmetric JWT signing.
- Store PDFs in a private Supabase Storage bucket or S3-compatible object store for large-scale use; the current build mirrors PDF bytes in Postgres so previews survive free-tier restarts.
- Move parsing and embedding to a background queue (Celery/RQ/managed queue), add retries and progress polling.
- Add rate limits, request timeouts, upload malware scanning, structured logs and monitoring.
- Replace the authenticated local-file preview endpoint with signed object-storage URLs when moving PDFs to Supabase Storage or S3.
- Add automated tests, CI, backup/retention policy and privacy notice.
- Restrict allowed CORS origins to the production frontend domain.

## Demo walkthrough (recording script)

A recorded 34-second walkthrough is available at <https://bairaboinanagaraju.github.io/hyundai-ai-assistant/> (playback sped up 1.67x; direct MP4: <https://bairaboinanagaraju.github.io/hyundai-ai-assistant/hyundai-ai-demo.mp4>). The full script is below if you want to re-record it:

1. Open the deployed app and sign in with the demo account.
2. Show Brochure Library: Alcazar (8 pages / 10 chunks) and Creta (17 pages / 19 chunks) are indexed and ready.
3. Open a PDF preview to show the source brochure is stored and served by the API.
4. Ask: “List the key features of the Hyundai Alcazar.” Show citations.
5. Ask: “Compare Alcazar and Creta across engine, safety, comfort and technology.” Show the comparison table and source pages.
6. Ask: “Compare the Alcazar Smart and Premium variants.” Show that the assistant refuses to invent variants and lists the variants the brochure actually contains.
7. Ask: “What is the on-road price of the Alcazar?” Show that unsupported pricing is explicitly flagged as missing.
8. Ask: “Should I buy the i20 or Aura?” Show that the assistant states those brochures are not uploaded.

## Notes

- The repository does not bundle Hyundai brochures. The live demo account has the Alcazar and Creta brochures pre-indexed so reviewers can test immediately; upload the exact brochures/model years you need in your own account.
- API keys and service-role credentials must never be committed to GitHub.
- The live deployment, GitHub repository and demo account are listed in the Deploy section above.
