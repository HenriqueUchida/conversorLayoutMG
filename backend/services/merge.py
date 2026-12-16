"""Cruzamento (merge) entre ERP e contabilidade (MG) com validacoes pos-merge."""

from dataclasses import dataclass
import re
import numpy as np
import pandas as pd

from layouts.layouts import COLUNAS_LAYOUT_FINAL_ERP, COLUNAS_NAO_ALTERADOS_ERP
from services.transform import gerar_ean_merge, limpar_serie_texto

MOTIVO_CONFLITO_PRODUTO = "Mais de uma tributação para o mesmo produto"

# Mapeamento absoluto das colunas fiscais de saida da MG -> colunas do ERP.
# Todas as colunas de entrada do ERP (incluindo E_CEST) sao sempre herdadas intactas.
MAPA_SAIDA_MG_PARA_ERP: dict[str, str] = {
    "NCM_VALIDADO": "NCM",
    "EX_TIPI": "NCM_EX",
    "IVA": "MVA",
    "CST_ICMS": "SNC_CST",
    "ALIQUOTA_ICMS": "SNC_ALQ",
    "REDUCAO_ICMS": "SNC_RBC",
    "CBENEF": "SNC_CBENEF",
    "CEST": "S_CEST",
    "CST_PIS": "PIS_CST_S",
    "ALIQUOTA_PIS": "PIS_ALQ_S",
    "CST_COFINS": "COFINS_CST_S",
    "ALIQUOTA_COFINS": "COFINS_ALQ_S",
    "NATUREZA_RECEITA": "COD_NATUREZA_RECEITA",
}

COLUNAS_NUMERICAS_ERP: tuple[str, ...] = (
    "EI_ALQ",
    "EI_RBC",
    "MVA_PAUTA",
    "MVA",
    "SNC_ALQ",
    "SNC_RBC",
    "PIS_ALQ_E",
    "COFINS_ALQ_E",
    "PIS_ALQ_S",
    "COFINS_ALQ_S",
    "IPI_VALOR",
    "ALQ_FCP",
    "ALQ_FCPST",
)

COLUNAS_2_DIGITOS_ERP: tuple[str, ...] = (
    "EI_CST",
    "SNC_CST",
    "NCM_EX",
    "PIS_CST_E",
    "COFINS_CST_E",
    "PIS_CST_S",
    "COFINS_CST_S",
)

_RE_DIGITOS = re.compile(r"^\d+$")
_SENTINELA_NA = "__NA__"


@dataclass(frozen=True)
class ResumoProcessamento:
    """Metricas consolidadas do processamento para exibicao na API e no frontend."""

    total_erp: int
    ativos_erp: int
    inativos_erp: int
    total_mg: int
    total_mg_validos_pre_merge: int
    total_atualizados: int
    ativos_atualizados: int
    inativos_atualizados: int
    total_nao_alterados: int
    ativos_nao_alterados: int
    total_inconsistencias: int
    inconsistencias_pre_merge: int
    nao_encontrados_erp: int
    conflitos_produto_linhas: int
    conflitos_produto_codigos: int
    possui_coluna_cest: bool


@dataclass(frozen=True)
class ResultadoProcessamento:
    """Conjunto completo dos 4 DataFrames de saida e resumo do processamento."""

    df_atualizados: pd.DataFrame
    df_serao_alterados: pd.DataFrame
    df_nao_alterados: pd.DataFrame
    df_inconsistencias: pd.DataFrame
    resumo: ResumoProcessamento


def _formatar_digitos_fixos(serie: pd.Series, largura: int) -> pd.Series:
    """Preenche com zeros a esquerda strings numericas de tamanho <= largura."""
    resultado: list[str | None] = []
    for valor in serie:
        if valor is None or pd.isna(valor):
            resultado.append(None)
            continue
        texto = str(valor).strip()
        if texto.endswith(".0") and _RE_DIGITOS.match(texto[:-2]):
            texto = texto[:-2]
        if not texto or texto.lower() in {"nan", "none", "<na>"}:
            resultado.append(None)
            continue
        if _RE_DIGITOS.match(texto) and len(texto) <= largura:
            resultado.append(texto.zfill(largura))
        else:
            resultado.append(texto)
    return pd.Series(resultado, index=serie.index, dtype="string")


def _converter_colunas_numericas(df: pd.DataFrame, colunas: tuple[str, ...]) -> pd.DataFrame:
    """Converte colunas numericas do ERP para float64 (preservando NaN como vazio)."""
    for col in colunas:
        if col not in df.columns:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].astype("float64")
        else:
            limpa = df[col].astype("string").str.strip().str.replace(",", ".", regex=False)
            df[col] = pd.to_numeric(limpa, errors="coerce")
    return df


def _formatar_colunas_erp(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica a formatacao padrao de texto (zeros a esquerda) e numeros nas colunas do ERP."""
    df = df.copy()
    if "EAN" in df.columns:
        df["EAN"] = _formatar_digitos_fixos(df["EAN"], 14)
    if "NCM" in df.columns:
        df["NCM"] = _formatar_digitos_fixos(df["NCM"], 8)
    for col in COLUNAS_2_DIGITOS_ERP:
        if col in df.columns:
            df[col] = _formatar_digitos_fixos(df[col], 2)
    return _converter_colunas_numericas(df, COLUNAS_NUMERICAS_ERP)


def _detectar_produtos_conflitantes(
    df_matched: pd.DataFrame,
    colunas_checar: list[str],
) -> set[str]:
    """Identifica codigos internos (PRODUTO) com multiplos EANs e tributacao divergente."""
    if df_matched.empty or "PRODUTO" not in df_matched.columns:
        return set()

    contagem = df_matched["PRODUTO"].dropna().value_counts()
    produtos_multiplos = contagem[contagem > 1].index
    if len(produtos_multiplos) == 0:
        return set()

    sub = df_matched.loc[df_matched["PRODUTO"].isin(produtos_multiplos), ["PRODUTO", *colunas_checar]].copy()

    for col in colunas_checar:
        if pd.api.types.is_numeric_dtype(sub[col]):
            arred = sub[col].round(6)
            sub[col] = np.where(arred.isna(), _SENTINELA_NA, arred.astype(str))
        else:
            sub[col] = sub[col].astype("object").where(sub[col].notna(), _SENTINELA_NA).astype(str)

    nunique_por_prod = sub.groupby("PRODUTO", sort=False)[colunas_checar].nunique(dropna=False)
    produtos_com_erro = nunique_por_prod.gt(1).any(axis=1)
    return {str(prod) for prod in produtos_com_erro[produtos_com_erro].index}


def _montar_serao_alterados(df_ok: pd.DataFrame) -> pd.DataFrame:
    """Monta planilha comparativa Antes x Depois para conferencia humana."""
    colunas_base = [c for c in ("PRODUTO_ATIVO", "PRODUTO", "EAN", "PR_NOME") if c in df_ok.columns]
    colunas_comparativo: list[str] = list(colunas_base)

    for col_erp in MAPA_SAIDA_MG_PARA_ERP.values():
        col_novo = f"{col_erp}_NOVO"
        if col_erp in df_ok.columns and col_novo in df_ok.columns:
            colunas_comparativo.extend([col_erp, col_novo])

    df_comp = df_ok[colunas_comparativo].copy().reset_index(drop=True)
    if "EAN" in df_comp.columns:
        df_comp["EAN"] = _formatar_digitos_fixos(df_comp["EAN"], 14)
    if "NCM" in df_comp.columns:
        df_comp["NCM"] = _formatar_digitos_fixos(df_comp["NCM"], 8)
    if "NCM_NOVO" in df_comp.columns:
        df_comp["NCM_NOVO"] = _formatar_digitos_fixos(df_comp["NCM_NOVO"], 8)

    colunas_num_comp = tuple(
        c
        for col_erp in COLUNAS_NUMERICAS_ERP
        for c in (col_erp, f"{col_erp}_NOVO")
        if c in df_comp.columns
    )
    return _converter_colunas_numericas(df_comp, colunas_num_comp)


def _consolidar_inconsistencias(
    partes: list[pd.DataFrame],
    colunas_mg_base: list[str],
) -> pd.DataFrame:
    """Consolida todas as inconsistencias com ordem estavel de colunas e MOTIVO ao final."""
    colunas_limpas = [c for c in colunas_mg_base if c not in {"EAN_MERGE", "MOTIVO", "PRODUTO"}]
    ordem_final = []
    for col in ("EAN", "DESCRICAO", "PRODUTO"):
        if col == "PRODUTO" or col in colunas_limpas:
            ordem_final.append(col)
    for col in colunas_limpas:
        if col not in ordem_final:
            ordem_final.append(col)
    ordem_final.append("MOTIVO")

    nao_vazias = [p for p in partes if not p.empty]
    if not nao_vazias:
        return pd.DataFrame(columns=ordem_final)

    consolidado = pd.concat(nao_vazias, ignore_index=True, sort=False)
    for col in ordem_final:
        if col not in consolidado.columns:
            consolidado[col] = pd.NA

    return consolidado[ordem_final].reset_index(drop=True)


def executar_merge_e_regras_pos_merge(
    df_erp: pd.DataFrame,
    df_mg_validos: pd.DataFrame,
    df_inconsistencias_pre: pd.DataFrame,
    *,
    possui_coluna_cest: bool = False,
) -> ResultadoProcessamento:
    """Cruza ERP x MG validos (how='left' por EAN_MERGE) e aplica validacoes pos-merge."""
    erp = df_erp.copy().reset_index(drop=True)
    colunas_erp_originais = list(erp.columns)

    erp["PRODUTO"] = limpar_serie_texto(erp["PRODUTO"])
    erp["PRODUTO_ATIVO"] = limpar_serie_texto(erp["PRODUTO_ATIVO"]).str.upper()
    erp["EAN_MERGE"] = gerar_ean_merge(erp["EAN"])

    # Mapa completo EAN_MERGE -> PRODUTO do ERP para enriquecer todas as inconsistencias
    mapa_ean_para_produto_erp = (
        erp.loc[erp["EAN_MERGE"].notna() & erp["PRODUTO"].notna(), ["EAN_MERGE", "PRODUTO"]]
        .drop_duplicates(subset=["EAN_MERGE"])
        .set_index("EAN_MERGE")["PRODUTO"]
        .to_dict()
    )

    mg_validos = df_mg_validos.copy().reset_index(drop=True)
    if "EAN_MERGE" not in mg_validos.columns:
        mg_validos["EAN_MERGE"] = gerar_ean_merge(mg_validos["EAN"])

    colunas_mg_base = (
        list(df_inconsistencias_pre.columns)
        if len(df_inconsistencias_pre.columns) > 0
        else list(mg_validos.columns)
    )

    # Enriquece inconsistencias pre-merge com o codigo interno (PRODUTO) do ERP quando o EAN existir
    df_inc_pre_enriquecido = df_inconsistencias_pre.copy()
    if not df_inc_pre_enriquecido.empty and "EAN" in df_inc_pre_enriquecido.columns:
        eans_pre = gerar_ean_merge(df_inc_pre_enriquecido["EAN"])
        df_inc_pre_enriquecido["PRODUTO"] = eans_pre.map(mapa_ean_para_produto_erp)

    # 1. Separar registros validos da MG cujo EAN nao existe no ERP -> inconsistencias
    eans_erp = set(erp["EAN_MERGE"].dropna().tolist())
    mask_nao_encontrados = ~mg_validos["EAN_MERGE"].isin(eans_erp)

    df_nao_encontrados = (
        mg_validos.loc[mask_nao_encontrados]
        .drop(columns=["EAN_MERGE"], errors="ignore")
        .copy()
    )
    if not df_nao_encontrados.empty:
        df_nao_encontrados["MOTIVO"] = "EAN não encontrado na planilha do ERP"

    mg_encontrados = mg_validos.loc[~mask_nao_encontrados].copy()

    # 2. Preparar colunas de saida da MG com sufixo _NOVO e fazer merge how='left'
    renomear_mg: dict[str, str] = {}
    colunas_novo_checar: list[str] = []
    for col_mg, col_erp in MAPA_SAIDA_MG_PARA_ERP.items():
        if col_mg in mg_encontrados.columns:
            col_novo = f"{col_erp}_NOVO"
            renomear_mg[col_mg] = col_novo
            colunas_novo_checar.append(col_novo)

    mg_para_merge = mg_encontrados[["EAN_MERGE", *renomear_mg.keys()]].rename(columns=renomear_mg)

    df_merged = erp.merge(
        mg_para_merge,
        on="EAN_MERGE",
        how="left",
        indicator=True,
    )

    mask_matched = (df_merged["_merge"] == "both").to_numpy(dtype=bool)
    df_matched = df_merged.loc[mask_matched]

    # 3. Validar conflitos de tributacao entre multiplos EANs do mesmo codigo interno (PRODUTO)
    produtos_conflitantes = _detectar_produtos_conflitantes(df_matched, colunas_novo_checar)

    mask_conflito_erp = (
        mask_matched
        & df_merged["PRODUTO"].isin(produtos_conflitantes).fillna(False).to_numpy(dtype=bool)
    )
    mask_ok_erp = mask_matched & ~mask_conflito_erp

    # Monta linhas de conflito ordenadas por PRODUTO para facilitar comparacao lado a lado
    if produtos_conflitantes:
        eans_conflito = set(df_merged.loc[mask_conflito_erp, "EAN_MERGE"].dropna().tolist())
        df_conflitos_mg = mg_encontrados.loc[
            mg_encontrados["EAN_MERGE"].isin(eans_conflito)
        ].copy()
        df_conflitos_mg["PRODUTO"] = df_conflitos_mg["EAN_MERGE"].map(mapa_ean_para_produto_erp)
        df_conflitos_mg["MOTIVO"] = MOTIVO_CONFLITO_PRODUTO
        df_conflitos_mg = (
            df_conflitos_mg.sort_values(by=["PRODUTO", "EAN"], kind="mergesort")
            .drop(columns=["EAN_MERGE"], errors="ignore")
        )
    else:
        df_conflitos_mg = pd.DataFrame()

    # 4. Comparativo Antes x Depois (serao_alterados)
    df_ok_bruto = df_merged.loc[mask_ok_erp].copy()
    df_serao_alterados = _montar_serao_alterados(df_ok_bruto)

    # 5. Arquivo final atualizado (sobrescrita absoluta das saidas; usa layout oficial sem PRODUTO e EAN2)
    df_atualizados_full = df_ok_bruto.copy()
    for col_erp in MAPA_SAIDA_MG_PARA_ERP.values():
        col_novo = f"{col_erp}_NOVO"
        if col_novo in df_atualizados_full.columns:
            df_atualizados_full[col_erp] = df_atualizados_full[col_novo]

    colunas_finais = [c for c in COLUNAS_LAYOUT_FINAL_ERP if c in df_atualizados_full.columns]
    df_atualizados = _formatar_colunas_erp(df_atualizados_full[colunas_finais]).reset_index(drop=True)

    # 6. Nao alterados (mantem PRODUTO para referencia e descarta colunas excedentes como EAN2)
    colunas_nao_alt = [c for c in COLUNAS_NAO_ALTERADOS_ERP if c in colunas_erp_originais]
    df_nao_alterados = _formatar_colunas_erp(
        df_merged.loc[~mask_ok_erp, colunas_nao_alt]
    ).reset_index(drop=True)

    # 7. Consolidacao de todas as inconsistencias
    df_inconsistencias = _consolidar_inconsistencias(
        [df_inc_pre_enriquecido, df_nao_encontrados, df_conflitos_mg],
        colunas_mg_base=colunas_mg_base,
    )

    ativos_erp = int((erp["PRODUTO_ATIVO"] == "S").sum())
    inativos_erp = int((erp["PRODUTO_ATIVO"] == "N").sum())
    ativos_atualizados = int((df_ok_bruto["PRODUTO_ATIVO"] == "S").sum())
    inativos_atualizados = int((df_ok_bruto["PRODUTO_ATIVO"] == "N").sum())
    ativos_nao_alterados = int((df_nao_alterados["PRODUTO_ATIVO"] == "S").sum())

    resumo = ResumoProcessamento(
        total_erp=len(erp),
        ativos_erp=ativos_erp,
        inativos_erp=inativos_erp,
        total_mg=len(mg_validos) + len(df_inconsistencias_pre),
        total_mg_validos_pre_merge=len(mg_validos),
        total_atualizados=len(df_atualizados),
        ativos_atualizados=ativos_atualizados,
        inativos_atualizados=inativos_atualizados,
        total_nao_alterados=len(df_nao_alterados),
        ativos_nao_alterados=ativos_nao_alterados,
        total_inconsistencias=len(df_inconsistencias),
        inconsistencias_pre_merge=len(df_inconsistencias_pre),
        nao_encontrados_erp=len(df_nao_encontrados),
        conflitos_produto_linhas=len(df_conflitos_mg),
        conflitos_produto_codigos=len(produtos_conflitantes),
        possui_coluna_cest=possui_coluna_cest,
    )

    return ResultadoProcessamento(
        df_atualizados=df_atualizados,
        df_serao_alterados=df_serao_alterados,
        df_nao_alterados=df_nao_alterados,
        df_inconsistencias=df_inconsistencias,
        resumo=resumo,
    )
