# Intelligent Interview Assessment and Candidate Feedback System

A full-stack AI-powered career preparation, learning, assessment, and mock interview platform built with **FastAPI**, **MongoDB**, **local Ollama (`ai-interview-assistant`)**, and **React + TypeScript + Vite**.

- **GitHub Repository:** `https://github.com/bhargavreddy-star/Intelligent-Interview-Assessment-and-Candidate-Feedback-System.git`

---

## Architecture & Migration Status

- **Completed in Code:**
  - Replaced Groq API calls in `Backend/services/ai_service.py` and `Backend/services/gemini_service.py` with a shared HTTP client (`Backend/services/ollama_service.py`) calling Ollama's `/api/chat` endpoint.
  - Preserved all existing FastAPI routes, JWT authentication, Pydantic schemas, MongoDB collections, prompt templates, scoring logic, and React frontend contracts.
  - Removed `groq` from `Backend/requirements.txt` and added Ollama settings to `Backend/.env.example` (leaving your existing `Backend/.env` untouched).
  - Expanded `fine_tuning/dataset/train.jsonl` (129 records) and `fine_tuning/dataset/val.jsonl` (28 records) across all 7 AI tasks (still labeled `SYNTHETIC_NEEDS_HUMAN_REVIEW`).
  - Prepared a 15-step QLoRA + `Q4_K_M` GGUF export notebook (`fine_tuning/colab_qlora_mistral.ipynb`), `Backend/ollama/Modelfile`, and offline unit test suite (`Backend/tests/test_ollama_migration.py`).
- **Requires User Action:**
  - Run the dataset validator (`python fine_tuning\validate_dataset.py`).
  - Run `fine_tuning/colab_qlora_mistral.ipynb` on Google Colab T4 GPU to train Mistral 7B (`mistralai/Mistral-7B-Instruct-v0.3`) and export `ai-interview-assistant-mistral-q4_k_m.gguf`.
  - Copy the GGUF into `Backend/ollama/`, run `ollama create ai-interview-assistant -f Backend/ollama/Modelfile`, update `Backend/.env`, and run the backend tests.

---

## Project Structure

```text
Intelligent-Interview-Assessment-and-Candidate-Feedback-System/
├── Backend/
│   ├── database/          # MongoDB connection setup (db.py)
│   ├── dependencies/      # FastAPI JWT auth dependency
│   ├── models/            # MongoDB document helpers
│   ├── ollama/
│   │   └── Modelfile      # Ollama definition for ai-interview-assistant (GGUF excluded from Git)
│   ├── routers/           # API route handlers (auth, interview, assessment, course, ai, etc.)
│   ├── schemas/           # Pydantic request/response schemas
│   ├── services/
│   │   ├── ollama_service.py  # Shared local Ollama /api/chat client, priority gate & health check
│   │   ├── ai_service.py      # Preserved ask_gemini(prompt) interface
│   │   ├── gemini_service.py  # Preserved ask_gemini(prompt) interface for /ai/test
│   │   └── ...                # Interview, assessment, background course, topic assessment, email services
│   ├── tests/             # Offline mocked & optional live Ollama regression suites
│   ├── utils/             # JWT & password utilities
│   ├── main.py            # FastAPI application entrypoint
│   ├── requirements.txt   # Python dependencies
│   └── .env.example       # Environment variable template
├── fine_tuning/
│   ├── dataset/
│   │   ├── train.jsonl    # Synthetic training examples (SYNTHETIC_NEEDS_HUMAN_REVIEW)
│   │   └── val.jsonl      # Synthetic validation examples (SYNTHETIC_NEEDS_HUMAN_REVIEW)
│   ├── colab_qlora_mistral.ipynb
│   ├── validate_dataset.py
│   └── README.md
├── Frontend/              # React 19 + TypeScript + Vite + Tailwind CSS (Vercel-ready)
│   ├── vercel.json        # Vercel build & SPA rewrite configuration
│   └── .env.example       # Frontend environment variable template (VITE_API_BASE_URL)
├── run-all.bat            # Windows batch launcher
├── run-all.ps1            # PowerShell launcher
└── README.md
```

---

## Getting Started

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** & **npm**
- **MongoDB** (local or MongoDB Atlas)
- **Ollama** running at `http://localhost:11434`

### 1. Train & Install the Fine-Tuned Ollama Model

See [fine_tuning/README.md](fine_tuning/README.md) for the full Google Colab QLoRA workflow.

> **Important:** Do **not** run `ollama create` until `Backend\ollama\ai-interview-assistant-mistral-q4_k_m.gguf` exists on disk. If the local `.gguf` file is missing, Ollama falls back to parsing the path as a remote registry reference and fails with `400 Bad Request: invalid model name`.

Once you download `ai-interview-assistant-mistral-q4_k_m.gguf`:

```cmd
copy "%USERPROFILE%\Downloads\ai-interview-assistant-mistral-q4_k_m.gguf" "Backend\ollama\ai-interview-assistant-mistral-q4_k_m.gguf"
ollama create ai-interview-assistant -f Backend\ollama\Modelfile
ollama list
ollama run ai-interview-assistant "What is HTML?"
```

### 2. Configure Environment Variables (`Backend\.env`)

> **Do NOT type `KEY=VALUE` lines directly into Windows CMD.** Add these settings inside the `Backend\.env` file using Notepad or your editor, keeping your existing `MONGO_URL`, `DATABASE_NAME`, `JWT_SECRET`, `EMAIL_USER`, and `EMAIL_PASSWORD` values untouched:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=ai-interview-assistant
OLLAMA_TIMEOUT_SECONDS=120
```

> Never commit `Backend\.env` or expose backend configuration in frontend `VITE_*` variables.

### 3. Backend Setup & Startup

```cmd
cd Backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 4. Frontend Setup & Startup

```cmd
cd Frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`; backend API docs run on `http://localhost:8000/docs`.

---

## Vercel Frontend Deployment

1. Import `https://github.com/bhargavreddy-star/Intelligent-Interview-Assessment-and-Candidate-Feedback-System.git` into Vercel.
2. Set **Root Directory** to `Frontend` (uses [Frontend/vercel.json](Frontend/vercel.json) with `npm run build`, output directory `dist`, and SPA fallback rewrites to `/index.html`).
3. Add Environment Variable in Vercel:
   - `VITE_API_BASE_URL` = HTTPS URL of your running FastAPI backend (for example, your deployed server or HTTPS tunnel URL; defaults to `http://localhost:8000` locally).
4. In `Backend/.env`, set `FRONTEND_CORS_ORIGINS` (e.g. `https://your-app.vercel.app`) so FastAPI allows browser requests from your Vercel domain.
5. Keep `Backend/.env`, `Backend/venv/`, `Frontend/node_modules/`, and `Backend/ollama/*.gguf` out of Git (excluded by `.gitignore`).

---

## Testing

1. **Validate fine-tuning datasets:**
   ```cmd
   python fine_tuning\validate_dataset.py
   ```
2. **Run offline mocked backend tests (does not modify MongoDB):**
   ```cmd
   python -m unittest discover -s Backend\tests -v
   ```
3. **Run optional live Ollama integration check (after creating `ai-interview-assistant`):**
   ```cmd
   set RUN_LIVE_OLLAMA_TESTS=1
   Backend\venv\Scripts\python.exe -m unittest discover -s Backend\tests -v
   ```
4. **Seed & validate the Assessment Question Bank (recommended for sub-second assessment loading):**
   ```cmd
   Backend\venv\Scripts\python.exe Backend\scripts\validate_question_bank.py
   Backend\venv\Scripts\python.exe Backend\scripts\seed_question_bank.py
   Backend\venv\Scripts\python.exe Backend\scripts\benchmark_assessment_latency.py --runs 30
   ```
5. **Test the `/ai/test` endpoint with Ollama running:**
   ```cmd
   curl http://localhost:8000/ai/test
   ```

---

## Troubleshooting

- **`AI Error: Unable to connect to Ollama at http://localhost:11434`:** Start Ollama (`ollama serve` or launch the Ollama desktop app) and verify `curl http://localhost:11434/api/tags`.
- **`400 Bad Request: invalid model name` during `ollama create`:** Ensure `Backend\ollama\ai-interview-assistant-mistral-q4_k_m.gguf` actually exists before running `ollama create ai-interview-assistant -f Backend\ollama\Modelfile`.
- **`AI Error: Ollama HTTP 404 ... model 'ai-interview-assistant' not found`:** Ensure the exported GGUF is in `Backend\ollama\` and run `ollama create ai-interview-assistant -f Backend\ollama\Modelfile`.
- **`AI Error: Ollama request timed out`:** Long outputs such as 9-topic course generation may need a higher timeout on slower hardware; increase `OLLAMA_TIMEOUT_SECONDS=240` in `Backend\.env`.
- **Training OOM on RTX 3050 (4 GB VRAM):** 7B QLoRA training requires ~15–16 GB VRAM; run `fine_tuning/colab_qlora_mistral.ipynb` on Google Colab T4 instead of training locally.
