@echo off
cd /d C:\apps\kadel\BackEnd
C:\apps\kadel\BackEnd\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000