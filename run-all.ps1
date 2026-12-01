# Launch FastAPI Backend (with automatic pip requirements check)
Write-Host "Verifying requirements and launching FastAPI Backend..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd Backend; .\venv\Scripts\python.exe -m pip install -r requirements.txt; .\venv\Scripts\uvicorn.exe main:app --reload --port 8000"

# Launch React Frontend
Write-Host "Launching React Frontend..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd Frontend; npm run dev -- --open"
