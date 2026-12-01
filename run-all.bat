@echo off
echo Launching AI Interview Assistant Project...

echo Verifying and installing Backend Python requirements...
start cmd /k "cd Backend && .\venv\Scripts\python.exe -m pip install -r requirements.txt && .\venv\Scripts\uvicorn.exe main:app --reload --port 8000"

echo Starting React Frontend...
start cmd /k "cd Frontend && npm run dev -- --open"

echo Both servers are starting up in separate terminal windows!
pause
