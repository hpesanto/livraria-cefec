"""Testes da API. Rodam com SQLite para não depender do Postgres:
    cd backend && pip install -r requirements-dev.txt && pytest
"""
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import consulta_isbn  # noqa: E402
from app.services.isbn import normalizar_isbn  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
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


def test_fluxo_completo(client):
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
    assert client.get("/api/livros", params={"q": "kardec"}).json() == []

    # ISBN já cadastrado não vai à internet
    s = client.get("/api/isbn/8573280581").json()
    assert s["livro_existente_id"] == livro["id"]

    # entrada com custo diferente -> custo médio ponderado: (10*25 + 10*35)/20 = 30
    r = client.post(f"/api/estoque/{novo['id']}/entrada", json={"quantidade": 10, "custo_unitario": "35.00"})
    assert r.json()["quantidade"] == 20 and r.json()["custo_unitario"] == "30.00"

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
    estoque = {i["id"]: i for i in client.get("/api/estoque").json()}
    assert estoque[novo["id"]]["quantidade"] == 17
    assert estoque[usado["id"]]["quantidade"] == 1

    # estoque insuficiente
    r = client.post("/api/vendas", json={"forma_pagamento": "DINHEIRO",
                                         "itens": [{"item_estoque_id": usado["id"], "quantidade": 5}]})
    assert r.status_code == 409

    # relatório
    rel = client.get("/api/relatorios/vendas").json()
    assert rel["resumo"]["faturamento"] == 130.0
    assert rel["resumo"]["custo_mercadoria"] == 90.0  # 3 x 30 (usado sem custo)
    assert rel["resumo"]["livros_vendidos"] == 4
    assert rel["mais_vendidos"][0]["titulo"] == "Nosso Lar"
    csv = client.get("/api/relatorios/vendas", params={"formato": "csv"})
    assert csv.status_code == 200 and "Nosso Lar" in csv.text

    # cancelamento devolve ao estoque
    assert client.post(f"/api/vendas/{venda['id']}/cancelar").json()["status"] == "CANCELADA"
    estoque = {i["id"]: i for i in client.get("/api/estoque").json()}
    assert estoque[novo["id"]]["quantidade"] == 20
    assert client.get("/api/relatorios/vendas").json()["resumo"]["faturamento"] == 0

    # ajuste de inventário
    r = client.post(f"/api/estoque/{usado['id']}/ajuste", json={"quantidade_contada": 0, "observacao": "avariado"})
    assert r.json()["quantidade"] == 0
    tipos = [m["tipo"] for m in client.get(f"/api/estoque/{usado['id']}/movimentos").json()]
    assert tipos[0] == "AJUSTE" and "VENDA" in tipos and "CANCELAMENTO_VENDA" in tipos

    rel_est = client.get("/api/relatorios/estoque").json()
    assert rel_est["totais"]["exemplares"] == 20


def test_upload_capa(client):
    import io

    from PIL import Image
    livro = _novo_livro(client, isbn=None, codigo_interno="USADO-0001", titulo="Livro sem ISBN", estoque=[])
    buf = io.BytesIO()
    Image.new("RGB", (2000, 1500), "navy").save(buf, "JPEG")
    r = client.post(f"/api/livros/{livro['id']}/capa", files={"arquivo": ("foto.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200
    nome = r.json()["capa_arquivo"]
    assert client.get(f"/api/uploads/{nome}").status_code == 200
