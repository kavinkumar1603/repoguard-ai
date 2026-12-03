# RepoGuard AI

Initial project structure for RepoGuard AI using **React + TypeScript + Vite + Tailwind CSS** for the frontend and **Python + FastAPI** for the backend.

## Project Structure

```text
REPOGUARD-AI/
  frontend/        # React + TypeScript + Vite + Tailwind CSS
  backend/         # Python + FastAPI application
  database/        # Database schemas and migrations (reserved)
  task_packages/   # Task package definitions (reserved)
  execution/       # Execution engine modules (reserved)
  README.md
```

## Prerequisites (Windows 11)

- [Node.js](https://nodejs.org/) (v20+ recommended)
- [Python](https://www.python.org/) (3.11+ recommended)
- [Git](https://git-scm.com/)

## Setup Instructions (Windows 11 PowerShell)

### 1. Environment Variables

Copy the environment variable templates:

```powershell
Copy-Item frontend\.env.example frontend\.env
Copy-Item backend\.env.example backend\.env
```

### 2. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Run the backend server:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 3. Frontend Setup

Open a new PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`
