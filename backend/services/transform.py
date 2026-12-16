"""Funcoes de normalizacao de dados das planilhas da contabilidade (MG) e do ERP."""

from dataclasses import dataclass
import math
import re
import pandas as pd

_TEXTOS_VAZIOS = {"", "nan", "none", "<na>"}
_RE_DIGITOS = re.compile(r"^\d+$")
_RE_SEPARADORES_CEST = re.compile(r"[.\-\s]+")


@dataclass(frozen=True)
class DadosNormalizadosMG:
    """DataFrame da MG normalizado acompanhado de flags de falha de conversao numerica."""

    df: pd.DataFrame
    iva_invalido: pd.Series
    icms_alq_invalida: pd.Series
    icms_red_invalida: pd.Series
    pis_alq_invalida: pd.Series
    cofins_alq_invalida: pd.Series


def _limpar_celula_texto(valor: object) -> str | None:
    """Normaliza uma celula para string limpa ou None quando vazia/nula."""
    if valor is None or pd.isna(valor):
        return None
    texto = str(valor).strip()
    if texto.lower() in _TEXTOS_VAZIOS:
        return None
    return texto


def _remover_sufixo_decimal_zero(texto: str) -> str:
    """Remove sufixo '.0' residual de numeros inteiros convertidos via float."""
    if texto.endswith(".0") and _RE_DIGITOS.match(texto[:-2]):
        return texto[:-2]
    return texto


def limpar_serie_texto(serie: pd.Series) -> pd.Series:
    """Retorna serie string limpa convertendo vazios/nulos em pd.NA."""
    valores = [_limpar_celula_texto(v) for v in serie]
    return pd.Series(valores, index=serie.index, dtype="string")


def gerar_ean_merge(serie: pd.Series) -> pd.Series:
    """Converte EAN para inteiro canonico sem zeros a esquerda (dtype Int64).

    Valores nulos, nao numericos, zerados ou maiores que 18 digitos viram pd.NA.
    Pode ser reutilizado tanto na planilha da contabilidade quanto na do ERP.
    """
    resultado: list[int | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None:
            resultado.append(None)
            continue
        texto = _remover_sufixo_decimal_zero(texto)
        if not _RE_DIGITOS.match(texto):
            resultado.append(None)
            continue
        sem_zeros = texto.lstrip("0")
        if not sem_zeros or len(sem_zeros) > 18:
            resultado.append(None)
            continue
        resultado.append(int(sem_zeros))

    return pd.Series(resultado, index=serie.index, dtype="Int64")


def normalizar_ncm(serie: pd.Series) -> pd.Series:
    """Normaliza NCM: limpa espacos e completa 7 digitos com zero a esquerda para 8 posicoes."""
    resultado: list[str | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None:
            resultado.append(None)
            continue
        texto = _remover_sufixo_decimal_zero(texto)
        if _RE_DIGITOS.match(texto) and len(texto) == 7:
            texto = texto.zfill(8)
        resultado.append(texto)

    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_ex_tipi(serie: pd.Series) -> pd.Series:
    """Normaliza EX TIPI: nulo/vazio/'-' vira '00'; numerico de ate 2 digitos recebe zero a esquerda."""
    resultado: list[str | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None or texto == "-":
            resultado.append("00")
            continue
        texto = _remover_sufixo_decimal_zero(texto)
        if _RE_DIGITOS.match(texto) and len(texto) <= 2:
            resultado.append(texto.zfill(2))
        else:
            resultado.append(texto)

    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_codigo_2_digitos(serie: pd.Series) -> pd.Series:
    """Normaliza CSTs de 1 ou 2 digitos para texto com 2 posicoes (ex.: '0' -> '00', '1' -> '01')."""
    resultado: list[str | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None:
            resultado.append(None)
            continue
        texto = _remover_sufixo_decimal_zero(texto)
        if _RE_DIGITOS.match(texto) and len(texto) <= 2:
            resultado.append(texto.zfill(2))
        else:
            resultado.append(texto)

    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_numero_fiscal(
    serie: pd.Series, *, tratar_pauta_como_zero: bool = False
) -> tuple[pd.Series, pd.Series]:
    """Converte campo numerico fiscal para float64 e indica entradas invalidas.

    - Nulos/vazios sao considerados 0.0 (regra de aliquotas/reducao/IVA).
    - Quando tratar_pauta_como_zero=True, 'Pauta' (qualquer caixa) vira 0.0.
    - Aceita virgula ou ponto como separador decimal.
    - Valores textuais invalidos ou negativos sao marcados na mascara de erro.
    """
    valores: list[float] = []
    invalidos: list[bool] = []

    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None:
            valores.append(0.0)
            invalidos.append(False)
            continue
        if tratar_pauta_como_zero and texto.lower() == "pauta":
            valores.append(0.0)
            invalidos.append(False)
            continue
        try:
            numero = float(texto.replace(",", "."))
        except ValueError:
            valores.append(float("nan"))
            invalidos.append(True)
            continue

        if not math.isfinite(numero) or numero < 0:
            valores.append(float("nan"))
            invalidos.append(True)
        else:
            valores.append(numero)
            invalidos.append(False)

    return (
        pd.Series(valores, index=serie.index, dtype="float64"),
        pd.Series(invalidos, index=serie.index, dtype="bool"),
    )


def normalizar_cbenef(serie: pd.Series) -> pd.Series:
    """Normaliza cBenef: '-' ou vazio vira pd.NA; preenchido fica em maiusculas."""
    resultado: list[str | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None or texto == "-":
            resultado.append(None)
        else:
            resultado.append(texto.upper())

    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_cest(serie: pd.Series) -> pd.Series:
    """Normaliza CEST: '-' ou vazio vira pd.NA; remove pontos, hifens e espacos."""
    resultado: list[str | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None or texto == "-":
            resultado.append(None)
            continue
        texto = _remover_sufixo_decimal_zero(texto)
        limpo = _RE_SEPARADORES_CEST.sub("", texto)
        resultado.append(limpo if limpo else None)

    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_natureza_receita(serie: pd.Series) -> pd.Series:
    """Mantem natureza da receita como enviada pela contabilidade (sem zfill(3))."""
    resultado: list[str | None] = []
    for valor in serie:
        texto = _limpar_celula_texto(valor)
        if texto is None or texto == "-":
            resultado.append(None)
        else:
            resultado.append(_remover_sufixo_decimal_zero(texto))

    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_planilha_mg(df_mg: pd.DataFrame) -> DadosNormalizadosMG:
    """Aplica todas as normalizacoes padrao na planilha da contabilidade (MG)."""
    df = df_mg.copy()

    df["EAN"] = limpar_serie_texto(df["EAN"])
    df["EAN_MERGE"] = gerar_ean_merge(df["EAN"])
    df["NCM_VALIDADO"] = normalizar_ncm(df["NCM_VALIDADO"])
    df["EX_TIPI"] = normalizar_ex_tipi(df["EX_TIPI"])

    df["IVA"], iva_invalido = normalizar_numero_fiscal(
        df["IVA"], tratar_pauta_como_zero=True
    )
    df["ALIQUOTA_ICMS"], icms_alq_invalida = normalizar_numero_fiscal(
        df["ALIQUOTA_ICMS"]
    )
    df["REDUCAO_ICMS"], icms_red_invalida = normalizar_numero_fiscal(
        df["REDUCAO_ICMS"]
    )
    df["CST_ICMS"] = normalizar_codigo_2_digitos(df["CST_ICMS"])
    df["CBENEF"] = normalizar_cbenef(df["CBENEF"])

    if "CEST" in df.columns:
        df["CEST"] = normalizar_cest(df["CEST"])
    else:
        df["CEST"] = pd.Series(pd.NA, index=df.index, dtype="string")

    df["ALIQUOTA_PIS"], pis_alq_invalida = normalizar_numero_fiscal(
        df["ALIQUOTA_PIS"]
    )
    df["CST_PIS"] = normalizar_codigo_2_digitos(df["CST_PIS"])
    df["ALIQUOTA_COFINS"], cofins_alq_invalida = normalizar_numero_fiscal(
        df["ALIQUOTA_COFINS"]
    )
    df["CST_COFINS"] = normalizar_codigo_2_digitos(df["CST_COFINS"])
    df["NATUREZA_RECEITA"] = normalizar_natureza_receita(df["NATUREZA_RECEITA"])

    if "DESCRICAO" in df.columns:
        df["DESCRICAO"] = limpar_serie_texto(df["DESCRICAO"])

    return DadosNormalizadosMG(
        df=df,
        iva_invalido=iva_invalido,
        icms_alq_invalida=icms_alq_invalida,
        icms_red_invalida=icms_red_invalida,
        pis_alq_invalida=pis_alq_invalida,
        cofins_alq_invalida=cofins_alq_invalida,
    )


def main_transform(df_mg: pd.DataFrame) -> pd.DataFrame:
    """Mantem ponto de entrada simples retornando o DataFrame normalizado da MG."""
    return normalizar_planilha_mg(df_mg).df
