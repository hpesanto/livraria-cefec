<#
.SYNOPSIS
  Verifica o ambiente de desenvolvimento (Docker, WSL, git, Python, Node) e
  garante que o Docker Desktop esteja rodando antes de subir os containers.

.DESCRIPTION
  Genérico: serve para qualquer projeto. Copie para outros repositórios ou
  use a versão global instalada em $HOME\.devtools (função Verificar-Ambiente).

.PARAMETER SomenteDocker
  Só garante o Docker (usado pelo subir.bat / dev.bat). Não checa as outras ferramentas.

.PARAMETER TimeoutSegundos
  Quanto tempo esperar o Docker Engine ficar pronto depois de iniciar o Docker Desktop.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\verificar-ambiente.ps1
#>
param(
    [switch]$SomenteDocker,
    [int]$TimeoutSegundos = 180
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false) } catch {}

# Programas instalados depois que o terminal/app abriu não aparecem no PATH antigo.
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
            [Environment]::GetEnvironmentVariable('Path', 'User')

$falhas = 0
function Write-Ok($msg)    { Write-Host "  [OK]    $msg" -ForegroundColor Green }
function Write-Aviso($msg) { Write-Host "  [AVISO] $msg" -ForegroundColor Yellow }
function Write-Falha($msg) { Write-Host "  [FALHA] $msg" -ForegroundColor Red; $script:falhas++ }

function Test-DockerEngine {
    docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

# ---------------------------------------------------------------- Docker
Write-Host "`nDocker" -ForegroundColor Cyan
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Falha "Docker CLI não encontrado. Instale: winget install -e --id Docker.DockerDesktop"
} elseif (Test-DockerEngine) {
    Write-Ok "Docker Engine $(docker info --format '{{.ServerVersion}}' 2>$null) respondendo"
} else {
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (-not (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue)) {
        if (Test-Path $exe) {
            Write-Aviso "Docker Desktop parado - iniciando..."
            Start-Process $exe
        } else {
            Write-Falha "Docker Desktop não encontrado em $exe"
        }
    } else {
        Write-Aviso "Docker Desktop abrindo - aguardando o engine..."
    }
    $limite = (Get-Date).AddSeconds($TimeoutSegundos)
    while (-not (Test-DockerEngine) -and (Get-Date) -lt $limite) { Start-Sleep -Seconds 3 }
    if (Test-DockerEngine) { Write-Ok "Docker Engine pronto" }
    else { Write-Falha "Docker Engine não respondeu em $TimeoutSegundos s (veja o Docker Desktop / wsl --status)" }
}
if (Get-Command docker -ErrorAction SilentlyContinue) {
    $compose = docker compose version --short 2>$null
    if ($compose) { Write-Ok "Docker Compose $compose" } else { Write-Falha "docker compose indisponível" }
}

if (-not $SomenteDocker) {
    # ------------------------------------------------------------ WSL
    Write-Host "`nWSL" -ForegroundColor Cyan
    $wsl = (wsl.exe -l -v 2>$null) -join "`n" -replace "`0", ''
    if ($wsl -match 'docker-desktop\s+Running') { Write-Ok "distro docker-desktop rodando (WSL 2)" }
    elseif ($wsl) { Write-Aviso "distro docker-desktop não está rodando" }
    else { Write-Falha "WSL indisponível (wsl --install)" }

    # ------------------------------------------------------------ Ferramentas
    Write-Host "`nFerramentas" -ForegroundColor Cyan
    $ferramentas = [ordered]@{
        'git'    = @{ Args = '--version'; Winget = 'Git.Git' }
        'gh'     = @{ Args = '--version'; Winget = 'GitHub.cli' }
        'python' = @{ Args = '--version'; Winget = 'Python.Python.3.12' }
        'node'   = @{ Args = '--version'; Winget = 'OpenJS.NodeJS.LTS' }
        'npm'    = @{ Args = '--version'; Winget = 'OpenJS.NodeJS.LTS' }
        'pwsh'   = @{ Args = '--version'; Winget = 'Microsoft.PowerShell' }
    }
    foreach ($nome in $ferramentas.Keys) {
        $cmd = Get-Command $nome -ErrorAction SilentlyContinue | Select-Object -First 1
        $f = $ferramentas[$nome]
        if (-not $cmd) { Write-Falha "$nome não encontrado -> winget install -e --id $($f.Winget)"; continue }
        if ($nome -eq 'python' -and $cmd.Source -like '*\WindowsApps\*') {
            Write-Falha "python aponta para o atalho da Microsoft Store -> winget install -e --id $($f.Winget)"; continue
        }
        $versao = (& $cmd.Source $f.Args 2>$null | Select-Object -First 1)
        Write-Ok "$nome $versao"
    }

    # ------------------------------------------------------------ git
    Write-Host "`nGit" -ForegroundColor Cyan
    if (Get-Command git -ErrorAction SilentlyContinue) {
        $nomeGit = git config --global user.name
        if ($nomeGit) { Write-Ok "user.name = $nomeGit" } else { Write-Falha 'git config --global user.name "Seu Nome"' }
        if (git config --global user.email) { Write-Ok "user.email configurado" } else { Write-Falha 'git config --global user.email "voce@exemplo.com"' }
        git rev-parse --is-inside-work-tree 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { Write-Ok "pasta atual é um repositório git" } else { Write-Aviso "pasta atual não é um repositório git (git init)" }
    }

    # ------------------------------------------------------------ Console
    Write-Host "`nConsole" -ForegroundColor Cyan
    if ([Console]::OutputEncoding.CodePage -eq 65001) { Write-Ok "saída em UTF-8" }
    else { Write-Aviso "saída do console em code page $([Console]::OutputEncoding.CodePage) (acentos podem sair errados)" }
}

Write-Host ""
if ($falhas -gt 0) {
    Write-Host "$falhas problema(s) encontrado(s)." -ForegroundColor Red
    exit 1
}
Write-Host "Ambiente OK." -ForegroundColor Green
exit 0
