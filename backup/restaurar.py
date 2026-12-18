"""Restaura um backup da Livraria Leopoldo Machado (banco + fotos).

Normalmente chamado pelo restaurar.bat (que para a API antes e sobe depois):
    python restaurar.py /backups/arquivos/livraria-AAAA-MM-DD_HHMMSS.tar.gz.gpg
    python restaurar.py ARQUIVO --banco livraria_teste   # restaura em outro banco (teste), sem mexer nas fotos

Passos: abre (descriptografa com BACKUP_SENHA), confere os checksums do manifesto,
recria o banco do zero, restaura, confere as contagens e repõe as fotos.
"""
import argparse
import json
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

from comum import BANCO, BASE, UPLOADS, Falha, config, contar_tabelas, descriptografar, rodar, sha256


def _extrair_seguro(tar: tarfile.TarFile, destino: Path) -> None:
    tar.extractall(destino, filter="data")  # bloqueia caminhos absolutos e "../"


def restaurar(arquivo: Path, banco: str, com_fotos: bool) -> dict:
    if not arquivo.exists():
        raise Falha(f"Arquivo não encontrado: {arquivo}")
    with tempfile.TemporaryDirectory(dir=BASE, prefix=".restauracao-") as pasta:
        tmp = Path(pasta)
        pacote = arquivo
        if arquivo.name.endswith(".gpg"):
            print("» Abrindo o backup criptografado…", flush=True)
            pacote = tmp / arquivo.name[:-4]
            descriptografar(arquivo, pacote, config()["senha"])

        print("» Extraindo…", flush=True)
        with tarfile.open(pacote, "r:gz") as t:
            _extrair_seguro(t, tmp)
        manifesto = json.loads((tmp / "manifesto.json").read_text(encoding="utf-8"))
        for parte, esperado in manifesto["sha256"].items():
            if sha256(tmp / parte) != esperado:
                raise Falha(f"O arquivo {parte} dentro do backup está corrompido (checksum não confere).")
        print(f"» Backup de {manifesto['criado_em']} · versão do banco {manifesto['versao_banco']} · "
              f"{manifesto['fotos']} foto(s)", flush=True)

        print(f"» Recriando o banco '{banco}'…", flush=True)
        rodar(["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", "postgres",
               "-c", f'DROP DATABASE IF EXISTS "{banco}" WITH (FORCE)',
               "-c", f'CREATE DATABASE "{banco}"'], erro="Recriar o banco")
        print("» Restaurando os dados…", flush=True)
        rodar(["pg_restore", "--no-owner", "--exit-on-error", "-d", banco, tmp / "banco.dump"],
              erro="Restauração do banco")

        contagens = contar_tabelas(banco)
        diferencas = {t: (n, contagens.get(t)) for t, n in manifesto["contagens"].items() if contagens.get(t) != n}
        if diferencas:
            raise Falha(f"Contagens diferentes do backup após restaurar: {diferencas}")

        if com_fotos:
            print("» Repondo as fotos dos livros…", flush=True)
            UPLOADS.mkdir(parents=True, exist_ok=True)
            dono = UPLOADS.stat()
            for item in UPLOADS.iterdir():
                shutil.rmtree(item) if item.is_dir() else item.unlink()
            with tarfile.open(tmp / "fotos.tar") as t:
                _extrair_seguro(t, tmp / "fotos")
            origem = tmp / "fotos" / "uploads"
            if origem.exists():
                for f in origem.iterdir():
                    shutil.move(str(f), UPLOADS / f.name)
            for raiz, dirs, arqs in os.walk(UPLOADS):  # devolve a posse ao usuário da API
                for n in dirs + arqs:
                    os.chown(os.path.join(raiz, n), dono.st_uid, dono.st_gid)

        tabelas = {k: v for k, v in contagens.items() if k != "alembic_version"}
        return {"status": "ok", "banco": banco, "criado_em": manifesto["criado_em"],
                "versao_banco": manifesto["versao_banco"], "contagens": tabelas,
                "fotos": manifesto["fotos"] if com_fotos else 0}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("arquivo", type=Path)
    p.add_argument("--banco", default=BANCO, help=f"banco de destino (padrão: {BANCO})")
    p.add_argument("--sem-fotos", action="store_true")
    a = p.parse_args()
    try:
        r = restaurar(a.arquivo, a.banco, com_fotos=not a.sem_fotos and a.banco == BANCO)
        print("» Restauração concluída: " + ", ".join(f"{k}={v}" for k, v in r["contagens"].items()), flush=True)
    except Falha as e:
        print(f"ERRO: {e}", file=sys.stderr)
        sys.exit(1)
