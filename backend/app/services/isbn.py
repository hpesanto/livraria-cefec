"""Utilitários de ISBN / código de barras.

O código de barras de um livro é um EAN-13 que começa com 978 ou 979: ele É o ISBN-13.
Livros antigos podem trazer só o ISBN-10 impresso; convertemos para ISBN-13.
"""
import re


def apenas_digitos(codigo: str) -> str:
    return re.sub(r"[^0-9Xx]", "", codigo or "").upper()


def isbn10_valido(isbn: str) -> bool:
    if not re.fullmatch(r"\d{9}[\dX]", isbn):
        return False
    total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(isbn))
    return total % 11 == 0


def digito_isbn13(doze: str) -> str:
    soma = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(doze))
    return str((10 - soma % 10) % 10)


def isbn13_valido(isbn: str) -> bool:
    return bool(re.fullmatch(r"\d{13}", isbn)) and digito_isbn13(isbn[:12]) == isbn[12]


def isbn10_para_13(isbn10: str) -> str:
    doze = "978" + isbn10[:9]
    return doze + digito_isbn13(doze)


def normalizar_isbn(codigo: str) -> str | None:
    """Devolve ISBN-13 válido ou None.

    Aceita ISBN-10, ISBN-13, com hífens, ou leitura do leitor de código de barras
    com add-on de preço (EAN-13 + 5 dígitos)."""
    d = apenas_digitos(codigo)
    if len(d) == 18 and d[:3] in ("978", "979"):  # EAN-13 + add-on de 5 dígitos
        d = d[:13]
    if len(d) == 10 and isbn10_valido(d):
        return isbn10_para_13(d)
    if len(d) == 13 and d[:3] in ("978", "979") and isbn13_valido(d):
        return d
    return None
