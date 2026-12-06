import unicodedata


def normalizar(texto: str | None) -> str:
    """Minúsculas e sem acentos: 'Espírito André' -> 'espirito andre'."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def texto_busca(livro) -> str:
    """Concatena os campos pesquisáveis do livro já normalizados."""
    partes = [
        livro.titulo, livro.subtitulo, livro.autor, livro.espirito, livro.editora,
        livro.colecao, livro.categoria, livro.isbn, livro.codigo_interno,
    ]
    return " | ".join(normalizar(p) for p in partes if p)
