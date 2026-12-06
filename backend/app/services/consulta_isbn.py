"""Consulta de dados do livro na internet a partir do ISBN.

Fontes consultadas em paralelo (todas gratuitas):
  1. BrasilAPI  - agrega CBL (agência oficial do ISBN no Brasil), Mercado Editorial,
                  Open Library e Google Books. Melhor cobertura para editoras brasileiras.
  2. Google Books - boa descrição/sinopse e capa. Com chave de API a cota é maior.
  3. Open Library - fallback aberto.

Os resultados são mesclados campo a campo (primeira fonte que tiver o dado vence,
na ordem acima) e, em seguida, aplicamos heurísticas específicas de livros espíritas
para separar o médium (autor encarnado) do espírito que ditou a obra.
"""
import asyncio
import logging
import re

import httpx

from ..config import settings

log = logging.getLogger(__name__)

# Autores espirituais frequentes no catálogo espírita brasileiro. Usado para
# reconhecer, numa lista de autores, quem é o espírito e quem é o médium.
# A lista pode ser ampliada livremente.
ESPIRITOS_CONHECIDOS = [
    "Emmanuel", "André Luiz", "Joanna de Ângelis", "Manoel Philomeno de Miranda",
    "Humberto de Campos", "Irmão X", "Bezerra de Menezes", "Meimei", "Neio Lúcio",
    "Hilário Silva", "Amélia Rodrigues", "Vianna de Carvalho", "Camilo", "Ramatís",
    "Ermance Dufaux", "Hammed", "Áureo", "Victor Hugo", "Antônio Carlos", "Lucius",
    "J. W. Rochester", "Rochester", "Luiz Sérgio", "Inácio Ferreira", "Patrícia",
    "Marco Prisco", "Batuíra", "Cairbar Schutel", "Eurípedes Barsanulfo", "Scheilla",
    "Auta de Souza", "Casimiro Cunha", "Maria Dolores", "Tereza de Brito", "Zíbia",
    "Lucius", "Ângelo Inácio", "Eça de Queirós", "Bezerra", "Irmão Jacob", "Calderaro",
    "Pai João", "Ernesto Bozzano", "Alexandre", "Miramez", "Dias da Cruz",
]


def _norm(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower().strip()


_ESPIRITOS_NORM = {_norm(e): e for e in ESPIRITOS_CONHECIDOS}

_NOME = r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÀ-ÿ'.]*"
_CONECTOR = r"(?:\s+(?:de|da|do|dos|das|d')\s*|\s+)"
_RE_ESPIRITO = re.compile(
    rf"(?i:pelo|do|ditad[oa] pelo|psicografad[oa] pelo|autoria do)\s+(?i:esp[ií]rito)\s*:?\s+"
    rf"({_NOME}(?:{_CONECTOR}{_NOME}){{0,4}})"
)
_RE_AUTOR_ESPIRITO = re.compile(r"\(?\s*esp[ií]rito\s*\)?", re.IGNORECASE)


def separar_autor_espirito(autores: list[str], textos: list[str]) -> tuple[str | None, str | None]:
    """Retorna (autor/médium, espírito)."""
    espirito = None
    medium = []
    for a in autores:
        a = a.strip()
        if not a:
            continue
        if re.search(r"esp[ií]rito", a, re.IGNORECASE):
            espirito = espirito or _RE_AUTOR_ESPIRITO.sub(" ", a).strip(" ,-()")
        elif _norm(a) in _ESPIRITOS_NORM and len(autores) > 1:
            espirito = espirito or _ESPIRITOS_NORM[_norm(a)]
        else:
            medium.append(a)

    if not espirito:
        for t in textos:
            if not t:
                continue
            m = _RE_ESPIRITO.search(t)
            if m:
                espirito = m.group(1).strip(" .,;")
                break

    if espirito:
        espirito = re.sub(r"\s+", " ", espirito)
    autor = ", ".join(dict.fromkeys(medium)) or None
    return autor, espirito


def sugerir_categoria(titulo: str | None, autor: str | None, espirito: str | None, assuntos: list[str]) -> str | None:
    t = _norm(" ".join(filter(None, [titulo, autor, " ".join(assuntos)])))
    obras_basicas = ["livro dos espiritos", "livro dos mediuns", "evangelho segundo o espiritismo",
                     "o ceu e o inferno", "a genese"]
    if any(o in t for o in obras_basicas):
        return "Obras Básicas (Kardec)"
    if "kardec" in t:
        return "Codificação / Kardec"
    if any(k in t for k in ["romance", "fiction", "ficcao"]):
        return "Romance Espírita"
    if any(k in t for k in ["infant", "juvenil", "crianca", "children"]):
        return "Infantojuvenil"
    if espirito:
        return "Mediúnico"
    return None


def _ano(valor) -> int | None:
    if valor is None:
        return None
    m = re.search(r"(1[5-9]\d\d|20\d\d)", str(valor))
    return int(m.group(1)) if m else None


def _https(url: str | None) -> str | None:
    if url and url.startswith("http://"):
        return "https://" + url[len("http://"):]
    return url


async def _brasilapi(client: httpx.AsyncClient, isbn: str) -> dict | None:
    r = await client.get(f"https://brasilapi.com.br/api/isbn/v1/{isbn}")
    if r.status_code != 200:
        return None
    j = r.json()
    return {
        "fonte": f"BrasilAPI ({j.get('provider', '?')})",
        "titulo": j.get("title"),
        "subtitulo": j.get("subtitle"),
        "autores": j.get("authors") or [],
        "editora": j.get("publisher"),
        "ano_publicacao": _ano(j.get("year")),
        "paginas": j.get("page_count"),
        "descricao": j.get("synopsis"),
        "capa_url": _https(j.get("cover_url")),
        "assuntos": j.get("subjects") or [],
    }


async def _google_books(client: httpx.AsyncClient, isbn: str) -> dict | None:
    params = {"q": f"isbn:{isbn}"}
    if settings.google_books_api_key:
        params["key"] = settings.google_books_api_key
    r = await client.get("https://www.googleapis.com/books/v1/volumes", params=params)
    if r.status_code != 200:
        return None
    itens = r.json().get("items") or []
    if not itens:
        return None
    v = itens[0].get("volumeInfo", {})
    imgs = v.get("imageLinks") or {}
    return {
        "fonte": "Google Books",
        "titulo": v.get("title"),
        "subtitulo": v.get("subtitle"),
        "autores": v.get("authors") or [],
        "editora": v.get("publisher"),
        "ano_publicacao": _ano(v.get("publishedDate")),
        "paginas": v.get("pageCount"),
        "idioma": v.get("language"),
        "descricao": v.get("description"),
        "capa_url": _https(imgs.get("thumbnail") or imgs.get("smallThumbnail")),
        "assuntos": v.get("categories") or [],
    }


async def _open_library(client: httpx.AsyncClient, isbn: str) -> dict | None:
    r = await client.get(
        "https://openlibrary.org/api/books",
        params={"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"},
    )
    if r.status_code != 200:
        return None
    d = r.json().get(f"ISBN:{isbn}")
    if not d:
        return None
    return {
        "fonte": "Open Library",
        "titulo": d.get("title"),
        "subtitulo": d.get("subtitle"),
        "autores": [a.get("name", "") for a in d.get("authors", [])],
        "editora": (d.get("publishers") or [{}])[0].get("name"),
        "ano_publicacao": _ano(d.get("publish_date")),
        "paginas": d.get("number_of_pages"),
        "descricao": None,
        "capa_url": (d.get("cover") or {}).get("medium"),
        "assuntos": [s.get("name", "") for s in d.get("subjects", [])][:10],
    }


FONTES = [_brasilapi, _google_books, _open_library]


async def consultar(isbn: str) -> dict:
    """Consulta todas as fontes em paralelo e devolve a sugestão mesclada."""
    async with httpx.AsyncClient(timeout=settings.isbn_timeout, follow_redirects=True,
                                 headers={"User-Agent": "LivrariaCEFEC/0.1"}) as client:
        resultados = await asyncio.gather(*(f(client, isbn) for f in FONTES), return_exceptions=True)

    dados = []
    for fonte, res in zip(FONTES, resultados):
        if isinstance(res, Exception):
            log.warning("Falha consultando %s: %s", fonte.__name__, res)
        elif res:
            dados.append(res)
    return mesclar(isbn, dados)


def mesclar(isbn: str, dados: list[dict]) -> dict:
    def primeiro(campo):
        for d in dados:
            v = d.get(campo)
            if v:
                return v
        return None

    autores = primeiro("autores") or []
    # Junta autores de todas as fontes: às vezes só uma traz o espírito
    todos_autores = list(dict.fromkeys(a for d in dados for a in (d.get("autores") or [])))
    titulo, subtitulo, descricao = primeiro("titulo"), primeiro("subtitulo"), primeiro("descricao")
    autor, espirito = separar_autor_espirito(todos_autores or autores, [subtitulo, titulo, descricao])
    assuntos = [a for d in dados for a in (d.get("assuntos") or [])]

    return {
        "isbn": isbn,
        "encontrado": bool(dados),
        "fontes": [d["fonte"] for d in dados],
        "titulo": titulo,
        "subtitulo": subtitulo,
        "autor": autor,
        "espirito": espirito,
        "editora": primeiro("editora"),
        "ano_publicacao": primeiro("ano_publicacao"),
        "paginas": primeiro("paginas"),
        "idioma": primeiro("idioma") or ("pt" if isbn.startswith(("97885", "97865")) else None),
        "categoria": sugerir_categoria(titulo, autor, espirito, assuntos),
        "descricao": descricao,
        "capa_url": primeiro("capa_url"),
    }
