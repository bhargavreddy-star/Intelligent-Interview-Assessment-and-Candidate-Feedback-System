# AI Interview Assistant

A full-stack AI-powered career preparation, learning, and mock interview platform built with **FastAPI**, **MongoDB**, **Groq (`llama-3.3-70b-versatile`)**, and **React + TypeScript + Vite**.

---

## Features

- **Authentication & Security**: User signup/login with bcrypt password hashing and JWT bearer authentication, plus Gmail SMTP OTP-based password reset (`/auth`, `/forgot-password`).
- **Career Path Selection**: Save and manage target career roles (`/career`).
- **Skill Assessments**: AI-generated assessment questions and evaluation (`/assessment`).
- **Personalized Courses & Progress**: AI-generated course roadmaps, topic content generation, progress tracking, and topic-level assessments (`/course`, `/progress`, `/topic-assessment`).
- **AI Mock Interviews**: Interactive AI-driven interview sessions and answer evaluation (`/interview`, `/ai`).
- **Dashboard & Analytics**: User dashboard summary, progress analytics charts, and profile management (`/dashboard`, `/analytics`, `/profile`).

---

## Tech Stack

### Backend
- **Framework**: FastAPI, Uvicorn
- **Database**: MongoDB (`pymongo`)
- **AI / LLM**: Groq Python SDK (`llama-3.3-70b-versatile`)
- **Auth & Validation**: `python-jose[cryptography]`, `passlib[bcrypt]`, `pydantic`, `email-validator`, `python-dotenv`

### Frontend
- **Framework**: React 19, TypeScript, Vite
- **Routing & UI**: `react-router-dom`, Tailwind CSS, `framer-motion`, `lucide-react`, `recharts`

---

## Project Structure

```text
AI Interview Assistant project/
├── Backend/
│   ├── database/          # MongoDB connection setup (db.py)
│   ├── dependencies/      # FastAPI JWT auth dependency
│   ├── models/            # Database models
│   ├── routers/           # API route handlers
│   ├── schemas/           # Pydantic request/response schemas
│   ├── services/          # Business logic & Groq/Email integrations
│   ├── utils/             # JWT & password utilities
│   ├── main.py            # FastAPI application entrypoint
│   ├── requirements.txt   # Python dependencies
│   └── .env.example       # Environment variable template
├── Frontend/
│   ├── src/
│   │   ├── components/    # Shared UI components & protected routes
│   │   ├── context/       # Application state context
│   │   ├── pages/         # Route pages (Login, Dashboard, Courses, Interviews, Analytics, Profile, etc.)
│   │   ├── services/      # Backend API client (api.ts)
│   │   ├── types/         # TypeScript interfaces
│   │   └── App.tsx        # Client router & gate logic
│   └── package.json       # Node dependencies & scripts
├── .gitignore
├── run-all.bat            # Windows batch launcher for Backend & Frontend
├── run-all.ps1            # PowerShell launcher for Backend & Frontend
└── README.md
```

---

## Getting Started

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** & **npm**
- **MongoDB** (local instance or MongoDB Atlas connection string)
- **Groq API Key** (for AI generation and interview features)
- **Gmail App Password** (optional, for forgot-password OTP emails)

### 1. Configure Environment Variables

Copy `Backend/.env.example` to `Backend/.env` and fill in your credentials:

```env
MONGO_URL=mongodb://localhost:27017
DATABASE_NAME=ai_interview_assistant
JWT_SECRET=replace_with_a_secure_random_secret
ACCESS_TOKEN_EXPIRE_MINUTES=60
GROQ_API_KEY=replace_with_your_groq_api_key
EMAIL_USER=your_gmail_address@gmail.com
EMAIL_PASSWORD=your_gmail_app_password
```

### 2. Backend Setup

```bash
cd Backend
python -m venv venv
# Windows:
.\venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Once running, the API and interactive docs are available at:
- API Base URL: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

### 3. Frontend Setup

```bash
cd Frontend
npm install
npm run dev
```

The frontend dev server runs on `http://localhost:5173` and connects to the backend at `http://localhost:8000`.

### Quick Launch (Windows)

After creating `Backend/.env`, setting up `Backend/venv`, and running `npm install` in `Frontend/`, you can start both servers together using either:

- **Command Prompt / Explorer**: `run-all.bat`
- **PowerShell**: `.\run-all.ps1`

---

## API Modules

| Prefix | Tag | Description |
| :--- | :--- | :--- |
| `/auth` | Authentication | Signup, login, and profile updates |
| `/forgot-password` | Forgot Password | Email OTP generation, verification, and password reset |
| `/career` | Career | Save selected career path |
| `/assessment` | Assessment | Generate and submit skill assessments |
| `/dashboard` | Dashboard | Aggregated user learning dashboard |
| `/course` | Course | Generate and fetch personalized courses & topic content |
| `/progress` | Progress | Start and complete learning topics |
| `/topic-assessment` | Topic Assessment | Submit topic-level assessments |
| `/interview` | Interview | Start AI mock interviews and submit answers |
| `/analytics` | Analytics | Performance analytics dashboard data |
| `/profile` | Profile | Fetch and update user profile |
| `/ai` | AI | AI connectivity test endpoint |
