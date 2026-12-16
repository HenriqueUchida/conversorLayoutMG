"""Funcoes auxiliares de normalizacao e validacao de cabecalhos."""

from collections.abc import Iterable
import re
import unicodedata


def normalizar_texto_cabecalho(valor: object) -> str:
    """Remove acentos, quebras de linha e espacos extras, retornando em maiusculas."""
    if valor is None:
        return ""
    texto = str(valor)
    if texto.strip().lower() in {"nan", "none"}:
        return ""
    sem_acentos = "".join(
        ch for ch in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(ch)
    )
    compacto = re.sub(r"\s+", " ", sem_acentos).strip()
    return compacto.upper()


def validar_cabecalho(
    cabecalho: Iterable[object], campos_obrigatorios: Iterable[str]
) -> list[str]:
    """Retorna os campos obrigatorios ausentes no cabecalho informado."""
    colunas_reais = {normalizar_texto_cabecalho(col) for col in cabecalho}

    return [
        campo
        for campo in campos_obrigatorios
        if normalizar_texto_cabecalho(campo) not in colunas_reais
    ]
