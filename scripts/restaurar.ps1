<#
.SYNOPSIS
  Restaura um backup da Livraria CEFEC (banco de dados + fotos dos livros).

.DESCRIPTION
  Use em caso de perda do banco ou ao montar o sistema numa máquina nova:
    1. clone o repositório e crie o .env (com a MESMA BACKUP_SENHA usada nos backups);
    2. copie o arquivo de backup para .\backups\arquivos  (ou use -DaNuvem);
    3. rode restaurar.bat e escolha o backup.

  Antes de restaurar no banco principal, é feito um backup de segurança do estado atual
  (arquivo "-seguranca"), então a operação pode ser desfeita.

.EXAMPLE
  .\scripts\restaurar.ps1                         # lista os backups locais e pergunta qual
  .\scripts\restaurar.ps1 -DaNuvem                # lista os backups na nuvem (BACKUP_DESTINO) e baixa o escolhido
  .\scripts\restaurar.ps1 -Banco livraria_teste   # restaura num banco separado, só para conferir
#>
param(
    [string]$Arquivo,
    [switch]$DaNuvem,
    [string]$Banco,
    [switch]$SemConfirmar
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

function Read-DotEnv {
    $vars = @{}
    if (Test-Path .env) {
        foreach ($linha in [IO.File]::ReadAllLines((Resolve-Path .env), [Text.Encoding]::UTF8)) {
            if ($linha -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') { $vars[$Matches[1]] = $Matches[2].Trim() }
        }
    }
    $vars
}

function Stop-ComErro([string]$msg) {
    Write-Host ""
    Write-Host "ERRO: $msg" -ForegroundColor Red
    exit 1
}

function Invoke-Compose {
    # docker compose com saída visível; falha se o comando falhar
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $($args -join ' ') falhou (código $LASTEXITCODE)" }
}

Write-Host "=== Restauração de backup - Livraria CEFEC ===" -ForegroundColor Cyan
if (-not (Test-Path .env)) { Stop-ComErro "Arquivo .env não encontrado. Copie o .env.example para .env e preencha (inclusive BACKUP_SENHA)." }
docker info *> $null
if ($LASTEXITCODE -ne 0) { Stop-ComErro "Docker indisponível. Abra o Docker Desktop e tente novamente." }

$cfg = Read-DotEnv
$bancoPrincipal = if ($cfg['POSTGRES_DB']) { $cfg['POSTGRES_DB'] } else { 'livraria' }
if (-not $Banco) { $Banco = $bancoPrincipal }
$principal = ($Banco -eq $bancoPrincipal)
$padrao = '^livraria-\d{4}-\d{2}-\d{2}_\d{6}(-[a-z]+)?\.tar\.gz(\.gpg)?$'
New-Item -ItemType Directory -Force backups\arquivos | Out-Null

# ---------------------------------------------------------------- escolha do arquivo
if ($Arquivo) {
    if (Test-Path $Arquivo) {
        $nome = Split-Path $Arquivo -Leaf
        $destinoLocal = Join-Path 'backups\arquivos' $nome
        if ((Resolve-Path $Arquivo).Path -ne (Join-Path (Get-Location) $destinoLocal)) { Copy-Item $Arquivo $destinoLocal -Force }
        $Arquivo = $nome
    }
    if ($Arquivo -notmatch $padrao) { Stop-ComErro "Nome de arquivo inesperado: $Arquivo (esperado livraria-AAAA-MM-DD_HHMMSS.tar.gz[.gpg])" }
}
elseif ($DaNuvem) {
    $destino = $cfg['BACKUP_DESTINO']
    if (-not $destino) { Stop-ComErro "BACKUP_DESTINO não está definido no .env." }
    Write-Host "Consultando $destino ..."
    $lista = & docker compose run --rm --no-deps -T backup rclone lsf --files-only $destino
    if ($LASTEXITCODE -ne 0) { Stop-ComErro "Não foi possível listar a nuvem. Rode autorizar-backup.bat se esta máquina ainda não foi autorizada." }
    $nomes = @($lista | Where-Object { $_ -match $padrao } | Sort-Object -Descending)
    if (-not $nomes) { Stop-ComErro "Nenhum backup encontrado em $destino." }
    for ($i = 0; $i -lt $nomes.Count; $i++) { Write-Host ("  [{0,2}] {1}" -f ($i + 1), $nomes[$i]) }
    $n = Read-Host "Número do backup (Enter = 1, o mais recente)"
    if (-not $n) { $n = 1 }
    $Arquivo = $nomes[[int]$n - 1]
    Write-Host "Baixando $Arquivo ..."
    & docker compose run --rm --no-deps -T backup rclone copyto "$destino/$Arquivo" "/backups/arquivos/$Arquivo"
    if ($LASTEXITCODE -ne 0) { Stop-ComErro "Falha ao baixar $Arquivo." }
}
else {
    $locais = @(Get-ChildItem backups\arquivos -File | Where-Object { $_.Name -match $padrao } | Sort-Object Name -Descending)
    if (-not $locais) { Stop-ComErro "Nenhum backup em .\backups\arquivos. Copie um arquivo para lá ou use -DaNuvem." }
    Write-Host "Backups disponíveis (mais recente primeiro):"
    for ($i = 0; $i -lt $locais.Count; $i++) {
        Write-Host ("  [{0,2}] {1}  ({2:N1} MB)" -f ($i + 1), $locais[$i].Name, ($locais[$i].Length / 1MB))
    }
    $n = Read-Host "Número do backup (Enter = 1, o mais recente)"
    if (-not $n) { $n = 1 }
    $Arquivo = $locais[[int]$n - 1].Name
}
if (-not (Test-Path "backups\arquivos\$Arquivo")) { Stop-ComErro "Arquivo não encontrado: backups\arquivos\$Arquivo" }

# ---------------------------------------------------------------- restauração em outro banco (teste)
if (-not $principal) {
    Write-Host "Restaurando $Arquivo no banco de teste '$Banco' (o sistema continua no ar)..." -ForegroundColor Yellow
    try {
        Invoke-Compose up -d db
        Invoke-Compose run --rm -T backup python3 /app/restaurar.py "/backups/arquivos/$Arquivo" --banco $Banco
    }
    catch { Stop-ComErro "A restauração não foi concluída (veja a mensagem acima)." }
    Write-Host "OK: banco '$Banco' restaurado. Para apagá-lo depois:" -ForegroundColor Green
    Write-Host "  docker compose exec db dropdb -U $($cfg['POSTGRES_USER']) $Banco"
    exit 0
}

# ---------------------------------------------------------------- restauração no banco principal
Write-Host ""
Write-Host "ATENÇÃO: o banco '$Banco' e as fotos dos livros serão SUBSTITUÍDOS pelo conteúdo de:" -ForegroundColor Yellow
Write-Host "  $Arquivo" -ForegroundColor Yellow
Write-Host "O sistema ficará fora do ar por alguns instantes."
if (-not $SemConfirmar) {
    $ok = Read-Host "Digite RESTAURAR para continuar"
    if ($ok -cne 'RESTAURAR') { Write-Host "Cancelado."; exit 1 }
}

try {
    Invoke-Compose up -d db
    Write-Host "» Parando a aplicação e o serviço de backup..."
    Invoke-Compose stop api web backup

    Write-Host "» Backup de segurança do estado atual (para poder desfazer)..."
    & docker compose run --rm -T backup python3 /app/servico.py --uma-vez --motivo seguranca --sem-nuvem
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Não foi possível fazer o backup de segurança (banco vazio ou inexistente?)." -ForegroundColor Yellow
        if (-not $SemConfirmar) {
            $ok = Read-Host "Continuar mesmo assim? (s/N)"
            if ($ok -notmatch '^[sS]') { throw "Cancelado pelo usuário." }
        }
    }

    Write-Host "» Restaurando..."
    Invoke-Compose run --rm -T backup python3 /app/restaurar.py "/backups/arquivos/$Arquivo"
}
catch {
    Write-Host ""
    Write-Host "ERRO: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Subindo a aplicação de novo..."
    & docker compose up -d
    exit 1
}

Write-Host "» Subindo a aplicação (as atualizações do banco são aplicadas automaticamente)..."
Invoke-Compose up -d
$porta = if ($cfg['WEB_PORT']) { $cfg['WEB_PORT'] } else { '8080' }
$url = "http://localhost:$porta/api/health"
for ($i = 0; $i -lt 60; $i++) {
    try {
        if ((Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200) {
            Write-Host ""
            Write-Host "OK: restauração concluída e aplicação no ar em http://localhost:$porta" -ForegroundColor Green
            exit 0
        }
    }
    catch { }
    Start-Sleep -Seconds 3
}
Write-Host "A restauração terminou, mas a aplicação não respondeu em 3 minutos. Veja: docker compose logs api" -ForegroundColor Yellow
exit 1
