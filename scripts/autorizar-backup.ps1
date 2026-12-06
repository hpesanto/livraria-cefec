<#
.SYNOPSIS
  Autoriza o envio dos backups para o Google Drive (feito uma única vez por instalação).

.DESCRIPTION
  O Google não permite usuário e senha em programas: a autorização é feita no navegador.
    1. o navegador abre na página do Google; entre com a conta que vai guardar os backups e clique em "Permitir";
    2. o acesso é limitado aos arquivos criados pelo próprio backup (escopo drive.file);
    3. o script grava a autorização no serviço de backup, define BACKUP_DESTINO e,
       se ainda não houver, gera a BACKUP_SENHA que criptografa os backups.

  Para OneDrive ou outro provedor, veja a seção "Backup" do README.

.EXAMPLE
  .\scripts\autorizar-backup.ps1
  .\scripts\autorizar-backup.ps1 -Pasta "LivrariaCEFEC/Backups"
#>
param(
    [string]$Remoto = 'gdrive',
    [string]$Pasta = 'LivrariaCEFEC/Backups'
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
$utf8 = New-Object Text.UTF8Encoding $false

function Stop-ComErro([string]$msg) {
    Write-Host ""
    Write-Host "ERRO: $msg" -ForegroundColor Red
    exit 1
}

function Set-DotEnvValue([string]$chave, [string]$valor) {
    $caminho = (Resolve-Path .env).Path
    $texto = [IO.File]::ReadAllText($caminho, [Text.Encoding]::UTF8)
    $linha = "$chave=$valor"
    if ($texto -match "(?m)^\s*$chave\s*=.*$") {
        $texto = [regex]::Replace($texto, "(?m)^\s*$chave\s*=.*$", { param($m) $linha })
    }
    else {
        if ($texto -and -not $texto.EndsWith("`n")) { $texto += "`r`n" }
        $texto += "$linha`r`n"
    }
    [IO.File]::WriteAllText($caminho, $texto, $utf8)
}

function Get-DotEnvValue([string]$chave) {
    foreach ($l in [IO.File]::ReadAllLines((Resolve-Path .env).Path, [Text.Encoding]::UTF8)) {
        if ($l -match "^\s*$chave\s*=\s*(.*)$") { return $Matches[1].Trim() }
    }
    return ''
}

Write-Host "=== Autorizar backup no Google Drive - Livraria CEFEC ===" -ForegroundColor Cyan
if (-not (Test-Path .env)) { Stop-ComErro "Arquivo .env não encontrado. Copie o .env.example para .env primeiro." }
docker info *> $null
if ($LASTEXITCODE -ne 0) { Stop-ComErro "Docker indisponível. Abra o Docker Desktop e tente novamente." }

# ---------------------------------------------------------------- rclone no Windows (só para abrir o navegador)
if (-not (Get-Command rclone -ErrorAction SilentlyContinue)) {
    Write-Host "O rclone (programa que conversa com o Google Drive) não está instalado neste computador."
    $ok = Read-Host "Instalar agora pelo winget? (S/n)"
    if ($ok -match '^[nN]') { Stop-ComErro "Instale o rclone (https://rclone.org/downloads/) e rode de novo." }
    winget install --id Rclone.Rclone -e --accept-source-agreements --accept-package-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not (Get-Command rclone -ErrorAction SilentlyContinue)) {
        Stop-ComErro "rclone instalado, mas ainda não está no PATH. Feche esta janela e rode o autorizar-backup.bat de novo."
    }
}

# ---------------------------------------------------------------- autorização no navegador
Write-Host ""
Write-Host "O navegador vai abrir. Entre com a conta Google que vai guardar os backups e clique em 'Permitir'." -ForegroundColor Yellow
Write-Host "(o acesso fica restrito aos arquivos criados pelo backup)"
$opcoes = [Convert]::ToBase64String($utf8.GetBytes('{"scope":"drive.file"}'))
$saida = (& rclone authorize drive $opcoes) -join "`n"
if ($LASTEXITCODE -ne 0) { Stop-ComErro "A autorização não foi concluída." }
$m = [regex]::Match($saida, '\{.*"access_token".*\}')
if (-not $m.Success) { Stop-ComErro "Não encontrei o token na resposta do rclone." }

New-Item -ItemType Directory -Force backups | Out-Null
[IO.File]::WriteAllText((Join-Path (Get-Location) 'backups\.token-nuvem'), $m.Value, $utf8)
try {
    Write-Host "» Gravando a autorização no serviço de backup..."
    & docker compose run --rm --no-deps -T backup python3 /app/configurar_nuvem.py $Remoto drive
    if ($LASTEXITCODE -ne 0) { Stop-ComErro "Não foi possível gravar a autorização (veja a mensagem acima)." }
}
finally {
    Remove-Item backups\.token-nuvem -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------- .env
$destino = "${Remoto}:$Pasta"
$atual = Get-DotEnvValue 'BACKUP_DESTINO'
if ($atual -and $atual -ne $destino) {
    Write-Host "BACKUP_DESTINO já está definido como '$atual' (mantido)."
}
else {
    Set-DotEnvValue 'BACKUP_DESTINO' $destino
    Write-Host "BACKUP_DESTINO=$destino gravado no .env"
}

if (-not (Get-DotEnvValue 'BACKUP_SENHA')) {
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $senha = [Convert]::ToBase64String($bytes).Replace('+', 'x').Replace('/', 'y').TrimEnd('=')
    Set-DotEnvValue 'BACKUP_SENHA' $senha
    Write-Host ""
    Write-Host "Foi gerada a senha que criptografa os backups (gravada no .env como BACKUP_SENHA):" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "    $senha" -ForegroundColor White
    Write-Host ""
    Write-Host "GUARDE ESTA SENHA FORA DESTE COMPUTADOR (gerenciador de senhas, papel no cofre...)." -ForegroundColor Yellow
    Write-Host "Sem ela, os backups da nuvem NÃO podem ser abertos se este computador for perdido." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "» Reiniciando o serviço de backup com a nova configuração..."
& docker compose up -d backup
Write-Host ""
Write-Host "OK: backups serão enviados para $destino" -ForegroundColor Green
Write-Host "Teste agora pela tela Backup > 'Fazer backup agora'."
