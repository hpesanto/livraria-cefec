"""Grava a autorização da nuvem no rclone do container (chamado pelo autorizar-backup.bat).

O token gerado pelo "rclone authorize" no Windows é deixado em /backups/.token-nuvem
(evita problemas de aspas do PowerShell). Este script lê, cria o remoto, apaga o arquivo
e testa o acesso.

    python configurar_nuvem.py gdrive drive      # Google Drive (só arquivos criados pelo backup)
"""
import sys
from pathlib import Path

from comum import BASE, Falha, rodar

ARQ_TOKEN = BASE / ".token-nuvem"
OPCOES = {"drive": ["scope=drive.file"]}


def main(remoto: str, tipo: str) -> None:
    try:
        token = ARQ_TOKEN.read_text(encoding="utf-8").strip()
    except OSError:
        raise Falha("Token não encontrado. Rode de novo o autorizar-backup.bat.")
    finally:
        Path(ARQ_TOKEN).unlink(missing_ok=True)
    rodar(["rclone", "config", "create", remoto, tipo, *OPCOES.get(tipo, []), f"token={token}",
           "--non-interactive"], erro="Gravar a autorização")
    rodar(["rclone", "lsd", f"{remoto}:"], erro="Teste de acesso à nuvem")
    print(f"OK: remoto '{remoto}' configurado e acessível.")


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2])
    except Falha as e:
        print(f"ERRO: {e}", file=sys.stderr)
        sys.exit(1)
