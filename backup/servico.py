"""Serviço de backup da Livraria Leopoldo Machado (CEFEC).

Roda em um container próprio. Na hora agendada (BACKUP_AGENDA, formato cron) ou
quando o administrador pede pela tela:

  1. copia o banco (pg_dump) e as fotos dos livros;
  2. testa a cópia restaurando-a num banco temporário;
  3. empacota com um manifesto (versão do banco, contagens, checksums);
  4. criptografa com BACKUP_SENHA (obrigatório para enviar à nuvem);
  5. envia para BACKUP_DESTINO (rclone: Google Drive, OneDrive...);
  6. apaga as versões mais antigas (BACKUP_MANTER_LOCAL / BACKUP_MANTER_NUVEM).

O andamento fica em /backups/estado.json, lido pela API para a tela "Backup".

Uso avulso:  python servico.py --uma-vez [--motivo seguranca] [--sem-nuvem]
"""
import argparse
import json
import logging
import os
import shutil
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from croniter import croniter

from comum import (
    ARQUIVOS, BANCO, BASE, PADRAO, PEDIDO, UPLOADS, Falha, agora, backups_locais, config,
    contar_tabelas, criptografar, gravar_estado, ler_estado, rodar, sha256, versao_banco,
)

log = logging.getLogger("backup")
BANCO_TESTE = "livraria_verificacao_backup"
HISTORICO_MAX = 30


# ------------------------------------------------------------------ estado
def _config_publica(c: dict) -> dict:
    """O que a tela pode mostrar (nunca a senha)."""
    remoto = c["destino"].split(":", 1)[0] if c["destino"] else None
    return {"agenda": c["agenda"], "manter_local": c["manter_local"], "manter_nuvem": c["manter_nuvem"],
            "destino": c["destino"] or None, "provedor": remoto, "criptografado": bool(c["senha"]),
            "verificar": c["verificar"]}


def atualizar_estado(**campos) -> dict:
    estado = ler_estado()
    estado.update(campos, servico_atualizado_em=agora().isoformat())
    gravar_estado(estado)
    return estado


# ------------------------------------------------------------------ nuvem
def _nuvem_listar(destino: str) -> list[str]:
    saida = rodar(["rclone", "lsf", "--files-only", destino], erro="Listagem na nuvem")
    return sorted((n for n in saida.splitlines() if PADRAO.match(n)), reverse=True)


def enviar_nuvem(arquivo: Path, c: dict) -> int:
    """Envia e aplica a retenção remota. Devolve quantas versões ficaram na nuvem."""
    rodar(["rclone", "copyto", "--retries", "3", arquivo, f"{c['destino']}/{arquivo.name}"],
          erro="Envio para a nuvem")
    nomes = _nuvem_listar(c["destino"])
    for velho in nomes[c["manter_nuvem"]:]:
        rodar(["rclone", "deletefile", f"{c['destino']}/{velho}"], erro="Limpeza da nuvem")
        log.info("Nuvem: apagado backup antigo %s", velho)
    return min(len(nomes), c["manter_nuvem"])


# ------------------------------------------------------------------ backup
def verificar_restauracao(dump: Path) -> dict:
    """Restaura o dump num banco temporário: prova que o arquivo serve. Devolve as contagens."""
    try:
        rodar(["dropdb", "--if-exists", BANCO_TESTE], erro="Preparar teste")
        rodar(["createdb", BANCO_TESTE], erro="Preparar teste")
        rodar(["pg_restore", "--no-owner", "--exit-on-error", "-d", BANCO_TESTE, dump],
              erro="O teste de restauração falhou")
        contagens = contar_tabelas(BANCO_TESTE)
        if "alembic_version" not in contagens:
            raise Falha("O teste de restauração não encontrou a versão do banco (alembic_version)")
        return contagens
    finally:
        subprocess_silencioso(["dropdb", "--if-exists", BANCO_TESTE])


def subprocess_silencioso(cmd: list) -> None:
    try:
        rodar(cmd)
    except Falha:
        pass


def fazer_backup(motivo: str = "agendado", nuvem: bool = True, sufixo: str = "") -> dict:
    c = config()
    inicio = agora()
    reg = {"inicio": inicio.isoformat(), "motivo": motivo, "status": "andamento", "etapa": "Iniciando"}

    def etapa(texto: str) -> None:
        reg["etapa"] = texto
        log.info("%s", texto)
        atualizar_estado(em_andamento=reg)

    try:
        if nuvem and c["destino"] and not c["senha"]:
            raise Falha("Defina BACKUP_SENHA no .env: backups enviados para a nuvem precisam ser criptografados.")
        ARQUIVOS.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=BASE, prefix=".tmp-") as pasta:
            tmp = Path(pasta)
            etapa("Copiando o banco de dados")
            dump = tmp / "banco.dump"
            rodar(["pg_dump", "-Fc", "--no-owner", "-f", dump], erro="Cópia do banco")

            etapa("Copiando as fotos dos livros")
            fotos = tmp / "fotos.tar"
            qtd_fotos = 0
            with tarfile.open(fotos, "w") as t:
                if UPLOADS.exists():
                    for f in sorted(UPLOADS.rglob("*")):
                        if f.is_file():
                            t.add(f, arcname=f"uploads/{f.relative_to(UPLOADS).as_posix()}")
                            qtd_fotos += 1

            if c["verificar"]:
                etapa("Testando a restauração da cópia")
                contagens = verificar_restauracao(dump)
                reg["verificado"] = True
            else:
                contagens = contar_tabelas()
                reg["verificado"] = False

            manifesto = {
                "formato": 1,
                "aplicacao": "Livraria Leopoldo Machado",
                "criado_em": inicio.isoformat(),
                "motivo": motivo,
                "banco": BANCO,
                "versao_banco": versao_banco(),
                "contagens": contagens,
                "fotos": qtd_fotos,
                "sha256": {"banco.dump": sha256(dump), "fotos.tar": sha256(fotos)},
            }
            (tmp / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")

            etapa("Compactando")
            nome = f"livraria-{inicio:%Y-%m-%d_%H%M%S}{sufixo}.tar.gz"
            pacote = tmp / nome
            with tarfile.open(pacote, "w:gz") as t:
                for parte in ("manifesto.json", "banco.dump", "fotos.tar"):
                    t.add(tmp / parte, arcname=parte)
            if c["senha"]:
                etapa("Criptografando")
                cifrado = tmp / f"{nome}.gpg"
                criptografar(pacote, cifrado, c["senha"])
                pacote = cifrado
            final = ARQUIVOS / pacote.name
            shutil.move(pacote, final)
            os.chmod(final, 0o644)

        reg.update(arquivo=final.name, tamanho=final.stat().st_size, criptografado=bool(c["senha"]),
                   contagens={k: v for k, v in contagens.items() if k != "alembic_version"},
                   fotos=qtd_fotos, versao_banco=manifesto["versao_banco"])

        if nuvem and c["destino"]:
            etapa("Enviando para a nuvem")
            reg["versoes_nuvem"] = enviar_nuvem(final, c)
            reg["enviado_nuvem"] = True
        else:
            reg["enviado_nuvem"] = False

        for velho in backups_locais()[c["manter_local"]:]:
            velho.unlink(missing_ok=True)
            log.info("Local: apagado backup antigo %s", velho.name)

        reg.update(status="ok", etapa="Concluído")
        log.info("Backup concluído: %s (%.1f KB)", final.name, reg["tamanho"] / 1024)
    except Exception as e:  # noqa: BLE001 - qualquer erro vira mensagem na tela
        reg.update(status="falha", mensagem=str(e) if isinstance(e, Falha) else f"Erro inesperado: {e}")
        log.error("Backup falhou na etapa '%s': %s", reg.get("etapa"), reg["mensagem"])
    reg["fim"] = agora().isoformat()
    reg["duracao_s"] = round((agora() - inicio).total_seconds(), 1)

    estado = ler_estado()
    historico = [reg] + estado.get("historico", [])
    campos = {"em_andamento": None, "historico": historico[:HISTORICO_MAX], "ultimo": reg}
    if reg["status"] == "ok":
        campos["ultimo_sucesso"] = reg
    atualizar_estado(**campos)
    return reg


# ------------------------------------------------------------------ agendamento
def proximas(agenda: str, n: int = 3) -> list[str]:
    it = croniter(agenda, agora())
    return [it.get_next(type(agora())).isoformat() for _ in range(n)]


def servico() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    os.chmod(BASE, 0o777)  # a API (outro usuário) grava o pedido de "backup agora"
    c = config()
    if not croniter.is_valid(c["agenda"]):
        msg = f"BACKUP_AGENDA inválida: '{c['agenda']}'. Exemplo: 0 22 * * * (todo dia às 22h)"
        log.error(msg)
        atualizar_estado(config=_config_publica(c), erro_config=msg, proximas=[], em_andamento=None)
        while True:  # mantém o container de pé para o erro aparecer na tela
            time.sleep(60)
            atualizar_estado(erro_config=msg)

    log.info("Serviço de backup iniciado. Agenda: %s | manter local %s, nuvem %s | destino: %s | criptografado: %s",
             c["agenda"], c["manter_local"], c["manter_nuvem"], c["destino"] or "(só local)", bool(c["senha"]))
    atualizar_estado(config=_config_publica(c), erro_config=None, em_andamento=None,
                     proximas=proximas(c["agenda"]))
    proximo = croniter(c["agenda"], agora()).get_next(type(agora()))
    ultimo_pulso = 0.0
    while True:
        if PEDIDO.exists():
            motivo = PEDIDO.read_text(encoding="utf-8").strip() or "manual"
            PEDIDO.unlink(missing_ok=True)
            fazer_backup(motivo)
        elif agora() >= proximo:
            fazer_backup("agendado")
            proximo = croniter(c["agenda"], agora()).get_next(type(agora()))
        if time.monotonic() - ultimo_pulso > 30:
            atualizar_estado(proximas=proximas(c["agenda"]))
            ultimo_pulso = time.monotonic()
        time.sleep(3)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--uma-vez", action="store_true", help="faz um backup e sai")
    p.add_argument("--motivo", default="manual")
    p.add_argument("--sem-nuvem", action="store_true", help="não envia para a nuvem")
    a = p.parse_args()
    if a.uma_vez:
        r = fazer_backup(a.motivo, nuvem=not a.sem_nuvem, sufixo="-seguranca" if a.motivo == "seguranca" else "")
        print(json.dumps({k: r.get(k) for k in ("status", "arquivo", "mensagem")}, ensure_ascii=False))
        sys.exit(0 if r["status"] == "ok" else 1)
    servico()
