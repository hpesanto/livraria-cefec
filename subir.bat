@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo Verificando Docker...
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verificar-ambiente.ps1 -SomenteDocker
if errorlevel 1 (
  echo.
  echo Docker indisponivel. Abra o Docker Desktop e tente novamente.
  pause
  exit /b 1
)
echo Subindo Livraria CEFEC... (log em subir.log)
if not exist .env copy .env.example .env
docker compose up -d --build > subir.log 2>&1
docker compose ps >> subir.log 2>&1
echo FIM >> subir.log
type subir.log
echo.
echo Aplicacao: http://localhost:8080
pause
