"""Leitura e validacao de layout das planilhas originais da contabilidade (MG) e do ERP."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import BinaryIO
import pandas as pd

from layouts.layouts import (
    CAMPOS_OBRIGATORIOS_ERP,
    CAMPOS_OBRIGATORIOS_MG,
    GRUPOS_IGNORADOS_MG,
    MAPA_CABECALHO_MG,
    ROTULOS_ORIGINAIS_MG,
)
from services.validador import normalizar_texto_cabecalho, validar_cabecalho

FonteExcel = str | Path | bytes | BinaryIO


class ErroLeituraPlanilha(Exception):
    """Erro quando o arquivo nao pode ser aberto ou interpretado como planilha Excel."""


class ErroLayoutPlanilha(Exception):
    """Erro quando o cabecalho da planilha nao possui todos os campos obrigatorios."""

    def __init__(self, origem: str, campos_faltantes: list[str]) -> None:
        self.origem = origem
        self.campos_faltantes = campos_faltantes
        lista = ", ".join(campos_faltantes)
        super().__init__(f"Cabecalho invalido na planilha {origem}. Campos faltantes: {lista}")


@dataclass(frozen=True)
class ResultadoLeituraMG:
    """Resultado da leitura da planilha da contabilidade com metadados do layout."""

    df: pd.DataFrame
    possui_coluna_cest: bool
    colunas_ignoradas: list[str]


def _preparar_fonte(fonte: FonteExcel) -> str | Path | BinaryIO:
    """Garante um buffer posicionado no inicio quando receber bytes ou stream."""
    if isinstance(fonte, bytes):
        return BytesIO(fonte)
    if hasattr(fonte, "seek"):
        fonte.seek(0)
    return fonte


def _grupo_ignorado(grupo: str, supergrupo: str) -> bool:
    """Indica se a coluna pertence ao bloco da Reforma Tributaria (IBS/CBS)."""
    for texto in (grupo, supergrupo):
        if any(alvo in texto for alvo in GRUPOS_IGNORADOS_MG):
            return True
    return False


def _extrair_mapeamento_colunas_mg(
    linha_supergrupo: list[object],
    linha_grupo: list[object],
    linha_subcoluna: list[object],
) -> tuple[dict[int, str], list[str]]:
    """Mapeia indices de colunas do cabecalho em 3 linhas da MG para nomes canonicos.

    A linha 2 traz grupos mesclados (ex.: ICMS - SAIDA, PIS - SAIDA, COFINS - SAIDA)
    que desambiguam colunas com o mesmo nome na linha 3 (ex.: ALIQUOTA, CST).
    Colunas sob IBS/CBS ou separadores vazios sao ignoradas.
    """
    n_cols = max(len(linha_supergrupo), len(linha_grupo), len(linha_subcoluna))
    mapa_indices: dict[int, str] = {}
    colunas_ignoradas: list[str] = []

    supergrupo_atual = ""
    grupo_atual = ""

    for idx in range(n_cols):
        raw_super = linha_supergrupo[idx] if idx < len(linha_supergrupo) else None
        raw_grupo = linha_grupo[idx] if idx < len(linha_grupo) else None
        raw_sub = linha_subcoluna[idx] if idx < len(linha_subcoluna) else None

        super_norm = normalizar_texto_cabecalho(raw_super)
        grupo_norm = normalizar_texto_cabecalho(raw_grupo)
        sub_norm = normalizar_texto_cabecalho(raw_sub)

        if super_norm:
            supergrupo_atual = super_norm

        # Coluna separadora completamente vazia encerra propagacao de grupos mesclados
        if not grupo_norm and not sub_norm:
            grupo_atual = ""
            if not super_norm:
                supergrupo_atual = ""
            continue

        if grupo_norm:
            grupo_atual = grupo_norm

        if _grupo_ignorado(grupo_atual, supergrupo_atual):
            rotulo = f"{grupo_atual} > {sub_norm}" if sub_norm else grupo_atual
            colunas_ignoradas.append(rotulo)
            continue

        # Se a celula tem grupo proprio e subcoluna vazia (ex.: NCM VALIDADO, EX TIPI),
        # usa (grupo_norm, ""); caso contrario usa (grupo_atual, sub_norm).
        chave = (grupo_norm, "") if (grupo_norm and not sub_norm) else (grupo_atual, sub_norm)
        canonico = MAPA_CABECALHO_MG.get(chave)

        # Fallback: se nao encontrou com o grupo propagado, tenta sem grupo
        # (ex.: coluna de CEST colocada fora do merge de ICMS - SAIDA).
        if canonico is None and sub_norm:
            canonico = MAPA_CABECALHO_MG.get(("", sub_norm))

        if canonico is not None and canonico not in mapa_indices.values():
            mapa_indices[idx] = canonico
        else:
            rotulo = f"{grupo_atual} > {sub_norm}" if grupo_atual and sub_norm else (grupo_atual or sub_norm)
            colunas_ignoradas.append(rotulo)

    return mapa_indices, colunas_ignoradas


def _ler_excel_bruto(fonte: FonteExcel, **kwargs) -> pd.DataFrame:
    """Le uma planilha Excel usando a engine calamine, encapsulando falhas de arquivo."""
    try:
        origem = _preparar_fonte(fonte)
        return pd.read_excel(origem, engine="calamine", **kwargs)
    except Exception as exc:
        raise ErroLeituraPlanilha(
            "Nao foi possivel ler a planilha Excel. Verifique se o arquivo esta no formato .xlsx valido."
        ) from exc


def validar_layout_mg(fonte: FonteExcel) -> tuple[list[str], bool]:
    """Valida o cabecalho original em 3 linhas da planilha da contabilidade.

    Retorna (campos_faltantes_amigaveis, possui_coluna_cest).
    """
    cabecalho = _ler_excel_bruto(fonte, header=None, nrows=3, dtype=object)
    if len(cabecalho) < 3:
        faltantes = [ROTULOS_ORIGINAIS_MG[c] for c in CAMPOS_OBRIGATORIOS_MG]
        return faltantes, False

    mapa_indices, _ = _extrair_mapeamento_colunas_mg(
        cabecalho.iloc[0].tolist(),
        cabecalho.iloc[1].tolist(),
        cabecalho.iloc[2].tolist(),
    )
    presentes = set(mapa_indices.values())
    faltantes = [
        ROTULOS_ORIGINAIS_MG[campo]
        for campo in CAMPOS_OBRIGATORIOS_MG
        if campo not in presentes
    ]
    return faltantes, "CEST" in presentes


def ler_planilha_mg(fonte: FonteExcel) -> ResultadoLeituraMG:
    """Le a planilha original da contabilidade (3 linhas de cabecalho), ignorando IBS/CBS."""
    df_bruto = _ler_excel_bruto(fonte, header=None, dtype=str)
    if len(df_bruto) < 3:
        faltantes = [ROTULOS_ORIGINAIS_MG[c] for c in CAMPOS_OBRIGATORIOS_MG]
        raise ErroLayoutPlanilha("contabilidade (MG)", faltantes)

    mapa_indices, colunas_ignoradas = _extrair_mapeamento_colunas_mg(
        df_bruto.iloc[0].tolist(),
        df_bruto.iloc[1].tolist(),
        df_bruto.iloc[2].tolist(),
    )
    presentes = set(mapa_indices.values())
    faltantes = [
        ROTULOS_ORIGINAIS_MG[campo]
        for campo in CAMPOS_OBRIGATORIOS_MG
        if campo not in presentes
    ]
    if faltantes:
        raise ErroLayoutPlanilha("contabilidade (MG)", faltantes)

    possui_cest = "CEST" in presentes
    indices_ordenados = sorted(mapa_indices.keys())
    df_dados = df_bruto.iloc[3:, indices_ordenados].copy()
    df_dados.columns = [mapa_indices[idx] for idx in indices_ordenados]

    # Remove linhas totalmente vazias ao final da planilha, se houver
    df_dados = df_dados.dropna(how="all").reset_index(drop=True)

    if not possui_cest:
        df_dados["CEST"] = pd.NA

    return ResultadoLeituraMG(
        df=df_dados,
        possui_coluna_cest=possui_cest,
        colunas_ignoradas=colunas_ignoradas,
    )


def validar_layout_erp(fonte: FonteExcel) -> list[str]:
    """Valida o cabecalho (linha 1) da planilha exportada do ERP."""
    df_cabecalho = _ler_excel_bruto(fonte, nrows=0)
    return validar_cabecalho(df_cabecalho.columns, CAMPOS_OBRIGATORIOS_ERP)


def ler_planilha_erp(fonte: FonteExcel) -> pd.DataFrame:
    """Le a planilha exportada do ERP validando o cabecalho e preservando colunas como texto."""
    df_erp = _ler_excel_bruto(fonte, dtype=str)

    # Normaliza espacos nos nomes das colunas mantendo o padrao maiusculo do ERP
    df_erp.columns = [normalizar_texto_cabecalho(col) for col in df_erp.columns]

    faltantes = validar_cabecalho(df_erp.columns, CAMPOS_OBRIGATORIOS_ERP)
    if faltantes:
        raise ErroLayoutPlanilha("ERP", faltantes)

    return df_erp.dropna(how="all").reset_index(drop=True)
