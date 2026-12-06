"""Testes da API. Rodam com SQLite para não depender do Postgres:
    cd backend && pip install -r requirements-dev.txt && pytest
"""
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["ADMIN_LOGIN"] = "admin"
os.environ["ADMIN_SENHA"] = "provisoria1"
os.environ["SECRET_KEY"] = "chave-de-teste"
os.environ["VERIFICAR_INTERNET"] = "false"  # testes não dependem de internet

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import consulta_isbn  # noqa: E402
from app.services.isbn import normalizar_isbn  # noqa: E402

SENHA_ADMIN = "Livraria2026"
SENHA_OPERADOR = "Balcao2026"


def _entrar(c: TestClient, login: str, senha: str):
    return c.post("/api/auth/login", json={"login": login, "senha": senha})


@pytest.fixture(scope="module")
def admin():
    """Cliente logado como administrador (já com a senha provisória trocada)."""
    with TestClient(app) as c:
        r = _entrar(c, "admin", "provisoria1")
        assert r.status_code == 200, r.text
        assert r.json()["usuario"]["deve_trocar_senha"] is True
        # com senha provisória, o sistema fica bloqueado até trocar
        assert c.get("/api/livros").status_code == 403
        r = c.post("/api/auth/trocar-senha", json={"senha_atual": "provisoria1", "nova_senha": SENHA_ADMIN})
        assert r.status_code == 200, r.text
        assert c.get("/api/livros").status_code == 200
        yield c


@pytest.fixture(scope="module")
def operador(admin):
    """Cliente logado como operador (balcão), criado pelo administrador."""
    r = admin.post("/api/usuarios", json={"login": "Maria", "nome": "Maria", "perfil": "OPERADOR",
                                          "senha_provisoria": "temporaria9"})
    assert r.status_code == 201, r.text
    with TestClient(app) as c:
        assert _entrar(c, "maria", "temporaria9").status_code == 200
        r = c.post("/api/auth/trocar-senha", json={"senha_atual": "temporaria9", "nova_senha": SENHA_OPERADOR})
        assert r.status_code == 200, r.text
        yield c


def test_isbn_normalizacao():
    assert normalizar_isbn("978-85-7328-058-6") == "9788573280586"
    assert normalizar_isbn("8573280581") is not None  # ISBN-10 -> 13
    assert normalizar_isbn("9788573280586") == normalizar_isbn("8573280581")
    assert normalizar_isbn("1234567890123") is None
    assert normalizar_isbn("978857328058652390") == "9788573280586"  # com add-on de preço


def test_separar_autor_espirito():
    autor, esp = consulta_isbn.separar_autor_espirito(["Francisco Cândido Xavier", "Emmanuel (Espírito)"], [])
    assert (autor, esp) == ("Francisco Cândido Xavier", "Emmanuel")
    autor, esp = consulta_isbn.separar_autor_espirito(["Francisco Cândido Xavier", "André Luiz"], [])
    assert esp == "André Luiz"
    autor, esp = consulta_isbn.separar_autor_espirito(
        ["Divaldo Pereira Franco"], ["Romance ditado pelo Espírito Manoel Philomeno de Miranda."])
    assert (autor, esp) == ("Divaldo Pereira Franco", "Manoel Philomeno de Miranda")


def _novo_livro(client, **extra):
    corpo = {
        "isbn": "8573280581", "titulo": "Nosso Lar", "autor": "Francisco Cândido Xavier",
        "espirito": "André Luiz", "editora": "FEB", "categoria": "Mediúnico",
        "estoque": [
            {"condicao": "NOVO", "preco_venda": "40.00", "custo_unitario": "25.00", "quantidade_inicial": 10},
            {"condicao": "USADO", "preco_venda": "15.00", "quantidade_inicial": 2},
        ],
    }
    corpo.update(extra)
    r = client.post("/api/livros", json=corpo)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- login e permissões
def test_sem_login_nada_funciona():
    with TestClient(app) as c:
        for url in ("/api/livros", "/api/estoque", "/api/vendas", "/api/relatorios/vendas", "/api/usuarios"):
            assert c.get(url).status_code == 401, url
        assert c.get("/api/health").status_code == 200
        assert c.get("/api/auth/eu").status_code == 401


def test_health_check():
    with TestClient(app) as c:
        r = c.get("/api/health")  # público: aparece também na tela de login
        assert r.status_code == 200, r.text
        dados = r.json()
        assert dados["status"] == "ok"
        status = {comp["id"]: comp["status"] for comp in dados["componentes"]}
        assert status == {"servidor": "ok", "banco": "ok", "armazenamento": "ok", "internet": "ok"}
        banco = next(comp for comp in dados["componentes"] if comp["id"] == "banco")
        assert banco["detalhe"] == "Conectado" and banco["latencia_ms"] >= 0


def test_health_check_banco_fora(monkeypatch):
    from app.routers import saude

    def quebrado():
        raise RuntimeError("sem banco")
    with TestClient(app) as c:  # sobe normal; o banco "cai" depois
        monkeypatch.setattr(saude.engine, "connect", quebrado)
        r = c.get("/api/health")
        assert r.status_code == 503
        assert r.json()["status"] == "falha"


def test_login_errado_e_bloqueio(admin):
    with TestClient(app) as c:
        r = _entrar(c, "ninguem", "x")
        assert r.status_code == 401 and "não conferem" in r.json()["detail"]
        for _ in range(4):
            assert _entrar(c, "ninguem", "x").status_code == 401
        assert _entrar(c, "ninguem", "x").status_code == 429  # bloqueado após 5 erros
        # login é sem diferença de maiúsculas e a sessão funciona por cookie
        r = _entrar(c, "  ADMIN ", SENHA_ADMIN)
        assert r.status_code == 200 and r.json()["usuario"]["perfil"] == "ADMIN"
        assert c.get("/api/auth/eu").json()["login"] == "admin"
        assert c.post("/api/auth/logout").status_code == 204
        assert c.get("/api/auth/eu").status_code == 401


def test_token_bearer_para_app():
    with TestClient(app) as c:
        token = _entrar(c, "admin", SENHA_ADMIN).json()["token"]
    with TestClient(app) as c2:
        assert c2.get("/api/livros", headers={"Authorization": f"Bearer {token}"}).status_code == 200
        assert c2.get("/api/livros", headers={"Authorization": "Bearer invalido"}).status_code == 401


def test_senha_fraca_recusada(admin):
    r = admin.post("/api/usuarios", json={"login": "joao", "nome": "João", "senha_provisoria": "123"})
    assert r.status_code == 422 and "8 caracteres" in r.json()["detail"]
    r = admin.post("/api/usuarios", json={"login": "joao", "nome": "João", "senha_provisoria": "12345678"})
    assert r.status_code == 422 and "letras e números" in r.json()["detail"]


def test_operador_sem_relatorios_e_sem_usuarios(operador):
    assert operador.get("/api/auth/eu").json()["perfil"] == "OPERADOR"
    assert operador.get("/api/relatorios/vendas").status_code == 403
    assert operador.get("/api/relatorios/estoque").status_code == 403
    assert operador.get("/api/relatorios/vendas", params={"formato": "csv"}).status_code == 403
    assert operador.get("/api/usuarios").status_code == 403


def test_operador_cadastra_altera_preco_e_vende(admin, operador):
    livro = _novo_livro(operador, isbn=None, codigo_interno="OP-1", titulo="O Livro dos Espíritos",
                        autor="Allan Kardec", espirito=None, categoria="Obras Básicas")
    novo = next(i for i in livro["itens_estoque"] if i["condicao"] == "NOVO")
    r = operador.put(f"/api/estoque/{novo['id']}", json={"preco_venda": "45.00"})
    assert r.status_code == 200 and r.json()["preco_venda"] == "45.00"
    r = operador.put(f"/api/livros/{livro['id']}", json={"editora": "FEB"})
    assert r.status_code == 200
    assert operador.delete(f"/api/livros/{livro['id']}").status_code == 403  # inativar: só admin

    venda = operador.post("/api/vendas", json={"forma_pagamento": "DINHEIRO",
                                               "itens": [{"item_estoque_id": novo["id"], "quantidade": 1}]}).json()
    assert venda["vendedor"] == "Maria" and venda["pode_cancelar"] is True

    # venda do admin: operador não vê nem cancela
    venda_admin = admin.post("/api/vendas", json={"forma_pagamento": "PIX",
                                                  "itens": [{"item_estoque_id": novo["id"], "quantidade": 1}]}).json()
    assert [v["id"] for v in operador.get("/api/vendas").json()] == [venda["id"]]
    assert operador.post(f"/api/vendas/{venda_admin['id']}/cancelar").status_code == 404
    assert operador.post(f"/api/vendas/{venda['id']}/cancelar").json()["status"] == "CANCELADA"
    # admin vê todas e pode cancelar qualquer uma
    ids = {v["id"] for v in admin.get("/api/vendas").json()}
    assert {venda["id"], venda_admin["id"]} <= ids
    assert admin.post(f"/api/vendas/{venda_admin['id']}/cancelar").status_code == 200


def test_admin_gerencia_usuarios(admin, operador):
    usuarios = {u["login"]: u for u in admin.get("/api/usuarios").json()}
    maria, adm = usuarios["maria"], usuarios["admin"]
    assert "senha_hash" not in maria
    # não pode ficar sem administrador
    assert admin.put(f"/api/usuarios/{adm['id']}", json={"perfil": "OPERADOR"}).status_code == 409
    assert admin.put(f"/api/usuarios/{adm['id']}", json={"ativo": False}).status_code == 409
    assert admin.post("/api/usuarios", json={"login": "maria", "nome": "Outra",
                                             "senha_provisoria": "abc12345"}).status_code == 409

    # redefinir senha derruba a sessão aberta da operadora
    assert operador.get("/api/livros").status_code == 200
    r = admin.post(f"/api/usuarios/{maria['id']}/redefinir-senha", json={"senha_provisoria": "nova12345"})
    assert r.status_code == 200 and r.json()["deve_trocar_senha"] is True
    assert operador.get("/api/livros").status_code == 401
    assert _entrar(operador, "maria", SENHA_OPERADOR).status_code == 401
    assert _entrar(operador, "maria", "nova12345").status_code == 200
    assert operador.get("/api/livros").status_code == 403  # precisa trocar a provisória
    assert operador.post("/api/auth/trocar-senha", json={"senha_atual": "nova12345",
                                                         "nova_senha": SENHA_OPERADOR}).status_code == 200

    # desativar encerra o acesso
    assert admin.put(f"/api/usuarios/{maria['id']}", json={"ativo": False}).status_code == 200
    assert operador.get("/api/livros").status_code == 401
    assert _entrar(operador, "maria", SENHA_OPERADOR).status_code == 403
    assert admin.put(f"/api/usuarios/{maria['id']}", json={"ativo": True}).status_code == 200
    assert _entrar(operador, "maria", SENHA_OPERADOR).status_code == 200


# ---------------------------------------------------------------- mensagens do login
def test_mensagens_do_login(admin, operador):
    # pública: a tela de login sorteia sem estar logado; já vem com as máximas iniciais
    with TestClient(app) as anonimo:
        m = anonimo.get("/api/mensagens/aleatoria").json()
        assert m["texto"] and m["autor"] and "id" not in m
        assert anonimo.get("/api/mensagens").status_code == 401
        assert anonimo.post("/api/mensagens", json={"texto": "Oi"}).status_code == 401
    assert operador.get("/api/mensagens").status_code == 403

    iniciais = admin.get("/api/mensagens").json()
    assert len(iniciais) == 4
    nova = admin.post("/api/mensagens", json={"texto": "  Trabalho, solidariedade, tolerância.  ",
                                              "autor": "Allan Kardec", "fonte": ""}).json()
    assert nova["texto"] == "Trabalho, solidariedade, tolerância." and nova["fonte"] is None
    assert admin.post("/api/mensagens", json={"texto": "  "}).status_code == 422

    # desativando todas menos a nova, o sorteio só pode trazer a nova
    for m in iniciais:
        corpo = {k: m[k] for k in ("texto", "autor", "fonte")} | {"ativa": False}
        assert admin.put(f"/api/mensagens/{m['id']}", json=corpo).status_code == 200
    assert admin.get("/api/mensagens/aleatoria").json()["texto"] == nova["texto"]

    # excluir a última ativa: o login fica sem mensagem (o front usa as padrão)
    assert admin.delete(f"/api/mensagens/{nova['id']}").status_code == 204
    assert admin.get("/api/mensagens/aleatoria").json() is None
    for m in iniciais:  # restaura
        corpo = {k: m[k] for k in ("texto", "autor", "fonte")} | {"ativa": True}
        admin.put(f"/api/mensagens/{m['id']}", json=corpo)


# ---------------------------------------------------------------- fluxo do MVP (como administrador)
def test_fluxo_completo(admin):
    client = admin
    livro = _novo_livro(client)
    novo = next(i for i in livro["itens_estoque"] if i["condicao"] == "NOVO")
    usado = next(i for i in livro["itens_estoque"] if i["condicao"] == "USADO")
    assert novo["quantidade"] == 10 and novo["custo_unitario"] == "25.00"

    # duplicado
    assert client.post("/api/livros", json={"isbn": "8573280581", "titulo": "X"}).status_code == 409

    # pesquisa sem acento / por espírito / por ISBN
    assert len(client.get("/api/livros", params={"q": "andre luiz"}).json()) == 1
    assert len(client.get("/api/livros", params={"q": "NOSSO lar"}).json()) == 1
    assert len(client.get("/api/livros", params={"q": "9788573280586"}).json()) == 1
    assert client.get("/api/livros", params={"q": "inexistente xyz"}).json() == []

    # ISBN já cadastrado não vai à internet
    s = client.get("/api/isbn/8573280581").json()
    assert s["livro_existente_id"] == livro["id"]

    # entrada com custo diferente -> custo médio ponderado: (10*25 + 10*35)/20 = 30
    r = client.post(f"/api/estoque/{novo['id']}/entrada", json={"quantidade": 10, "custo_unitario": "35.00"})
    assert r.json()["quantidade"] == 20 and r.json()["custo_unitario"] == "30.00"

    rel_antes = client.get("/api/relatorios/vendas").json()["resumo"]
    # venda baixa estoque
    r = client.post("/api/vendas", json={
        "forma_pagamento": "PIX", "desconto": "5.00",
        "itens": [{"item_estoque_id": novo["id"], "quantidade": 3},
                  {"item_estoque_id": usado["id"], "quantidade": 1}],
    })
    assert r.status_code == 201, r.text
    venda = r.json()
    assert venda["subtotal"] == "135.00" and venda["total"] == "130.00"
    assert venda["itens"][0]["titulo"] == "Nosso Lar"
    assert venda["vendedor"] == "Administrador"
    estoque = {i["id"]: i for i in client.get("/api/estoque").json()}
    assert estoque[novo["id"]]["quantidade"] == 17
    assert estoque[usado["id"]]["quantidade"] == 1

    # estoque insuficiente
    r = client.post("/api/vendas", json={"forma_pagamento": "DINHEIRO",
                                         "itens": [{"item_estoque_id": usado["id"], "quantidade": 5}]})
    assert r.status_code == 409

    # relatório
    rel = client.get("/api/relatorios/vendas").json()
    assert rel["resumo"]["faturamento"] - rel_antes["faturamento"] == 130.0
    assert rel["resumo"]["custo_mercadoria"] - rel_antes["custo_mercadoria"] == 90.0  # 3 x 30
    assert rel["resumo"]["livros_vendidos"] - rel_antes["livros_vendidos"] == 4
    assert rel["mais_vendidos"][0]["titulo"] == "Nosso Lar"
    csv = client.get("/api/relatorios/vendas", params={"formato": "csv"})
    assert csv.status_code == 200 and "Nosso Lar" in csv.text

    # cancelamento devolve ao estoque
    assert client.post(f"/api/vendas/{venda['id']}/cancelar").json()["status"] == "CANCELADA"
    estoque = {i["id"]: i for i in client.get("/api/estoque").json()}
    assert estoque[novo["id"]]["quantidade"] == 20
    assert client.get("/api/relatorios/vendas").json()["resumo"]["faturamento"] == rel_antes["faturamento"]

    # ajuste de inventário
    r = client.post(f"/api/estoque/{usado['id']}/ajuste", json={"quantidade_contada": 0, "observacao": "avariado"})
    assert r.json()["quantidade"] == 0
    tipos = [m["tipo"] for m in client.get(f"/api/estoque/{usado['id']}/movimentos").json()]
    assert tipos[0] == "AJUSTE" and "VENDA" in tipos and "CANCELAMENTO_VENDA" in tipos

    assert client.get("/api/relatorios/estoque").status_code == 200


def test_upload_capa(admin):
    import io

    from PIL import Image
    livro = _novo_livro(admin, isbn=None, codigo_interno="USADO-0001", titulo="Livro sem ISBN", estoque=[])
    buf = io.BytesIO()
    Image.new("RGB", (2000, 1500), "navy").save(buf, "JPEG")
    r = admin.post(f"/api/livros/{livro['id']}/capa", files={"arquivo": ("foto.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200
    nome = r.json()["capa_arquivo"]
    assert admin.get(f"/api/uploads/{nome}").status_code == 200


# ---------------------------------------------------------------- backup
def _estado_backup(pasta, **extra):
    import json
    from datetime import datetime, timedelta, timezone
    agora = datetime.now(timezone.utc)
    estado = {
        "servico_atualizado_em": agora.isoformat(),
        "config": {"agenda": "0 22 * * *", "manter_local": 7, "manter_nuvem": 30,
                   "destino": "gdrive:Backups", "criptografado": True},
        "proximas": [(agora + timedelta(hours=h)).isoformat() for h in (5, 29, 53)],
        "ultimo_sucesso": {"status": "ok", "fim": (agora - timedelta(hours=3)).isoformat()},
        "ultimo": {"status": "ok"},
        "em_andamento": None,
    }
    estado.update(extra)
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")


def test_backup(admin, operador, tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from app.config import settings
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))

    def saude_backup():
        comp = {c["id"]: c for c in admin.get("/api/health").json()["componentes"]}
        return comp["backup"]["status"], comp["backup"]["detalhe"]

    assert saude_backup() == ("aviso", "Serviço de backup ainda não iniciou")
    _estado_backup(tmp_path)
    assert saude_backup()[0] == "ok" and "nuvem" in saude_backup()[1]
    velho = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    _estado_backup(tmp_path, ultimo_sucesso={"fim": velho})
    assert saude_backup()[0] == "aviso" and "atrasado" in saude_backup()[1]
    _estado_backup(tmp_path, ultimo={"status": "falha", "mensagem": "x"})
    assert saude_backup()[0] == "falha"
    _estado_backup(tmp_path, servico_atualizado_em=velho)
    assert saude_backup() == ("falha", "Serviço de backup parado")
    assert admin.get("/api/health").status_code == 200  # backup nunca derruba o health

    # tela: só administrador
    assert operador.get("/api/backups").status_code == 403
    assert operador.post("/api/backups/agora").status_code == 403
    assert admin.post("/api/backups/agora").status_code == 503  # serviço parado

    _estado_backup(tmp_path)
    (tmp_path / "arquivos").mkdir()
    (tmp_path / "arquivos" / "livraria-2026-12-06_220000.tar.gz.gpg").write_bytes(b"dados")
    (tmp_path / "arquivos" / "outro.txt").write_text("não listar")
    (tmp_path / "segredo.txt").write_text("não baixar")
    dados = admin.get("/api/backups").json()
    assert dados["servico_ativo"] is True
    assert [a["nome"] for a in dados["arquivos"]] == ["livraria-2026-12-06_220000.tar.gz.gpg"]
    assert dados["arquivos"][0]["criptografado"] is True

    r = admin.post("/api/backups/agora")
    assert r.status_code == 202
    assert (tmp_path / ".pedido-backup").read_text(encoding="utf-8") == "manual (admin)"
    assert admin.post("/api/backups/agora").status_code == 409  # já pedido

    r = admin.get("/api/backups/arquivos/livraria-2026-12-06_220000.tar.gz.gpg")
    assert r.status_code == 200 and r.content == b"dados"
    assert admin.get("/api/backups/arquivos/..%2Fsegredo.txt").status_code == 404
    assert admin.get("/api/backups/arquivos/outro.txt").status_code == 404
    assert operador.get("/api/backups/arquivos/livraria-2026-12-06_220000.tar.gz.gpg").status_code == 403