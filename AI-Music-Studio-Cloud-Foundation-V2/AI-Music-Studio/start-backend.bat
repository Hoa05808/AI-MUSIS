@echo off
rem Chay Backend AI Music Studio tren may nay (khong can Redis/Docker).
rem Bam dup file nay, hoac chay tu bat ky thu muc nao.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Chua co .venv - dang tao va cai thu vien, vui long doi...
    py -3.11 -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)
echo Backend dang chay tai http://127.0.0.1:8000  (dong cua so nay de tat)
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
exit /b

:error
echo Loi khi cai dat. Kiem tra Python 3.11 da duoc cai chua.
pause
exit /b 1
