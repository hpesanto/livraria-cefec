@echo off
chcp 65001 > nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verificar-ambiente.ps1 -SomenteDocker
if errorlevel 1 ( pause & exit /b 1 )
if not exist .env copy .env.example .env
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
docker compose -f docker-compose.yml -f docker-compose.dev.yml ps
echo.
echo React (hot reload): http://localhost:5173
echo API / Swagger:      http://localhost:8000/api/docs
echo Postgres:           localhost:5432
echo Producao (nginx):   http://localhost:8080
echo.
echo Logs: docker compose -f docker-compose.yml -f docker-compose.dev.yml logs -f api frontend-dev
pause
