"""Motor de validacao fiscal pre-merge para a planilha da contabilidade (MG)."""

from dataclasses import dataclass
import numpy as np
import pandas as pd

from services.transform import normalizar_planilha_mg

CSTS_ICMS_VALIDOS = {"00", "20", "40", "60"}
CSTS_PIS_COFINS_VALIDOS = {"01", "04", "06"}
ALIQUOTA_PIS_CST_01 = 1.65
ALIQUOTA_COFINS_CST_01 = 7.6
TOLERANCIA_FLOAT = 1e-6


@dataclass(frozen=True)
class ResultadoValidacaoMG:
    """Resultado da validacao preliminar da planilha da contabilidade."""

    df_validos: pd.DataFrame
    df_inconsistencias: pd.DataFrame


def _para_bool(serie: pd.Series) -> np.ndarray:
    """Converte serie booleana (inclusive nullable boolean) para array bool NumPy."""
    return serie.fillna(False).to_numpy(dtype=bool)


def validar_regras_mg(df_mg: pd.DataFrame) -> ResultadoValidacaoMG:
    """Normaliza e valida todas as regras fiscais pre-merge na planilha da contabilidade.

    Registros validos retornam normalizados em `df_validos` (ja com `EAN_MERGE`).
    Registros rejeitados retornam em `df_inconsistencias` preservando os dados originais
    e acrescentando a coluna `MOTIVO` com todos os motivos aplicaveis a linha.
    """
    if df_mg.empty:
        df_norm_vazio = normalizar_planilha_mg(df_mg).df
        df_inc_vazio = df_mg.copy()
        df_inc_vazio["MOTIVO"] = pd.Series(dtype="string")
        return ResultadoValidacaoMG(df_validos=df_norm_vazio, df_inconsistencias=df_inc_vazio)

    normalizado = normalizar_planilha_mg(df_mg)
    df = normalizado.df
    regras: list[tuple[np.ndarray, str]] = []

    def registrar(mascara: np.ndarray | pd.Series, motivo: str) -> None:
        arr = _para_bool(mascara) if isinstance(mascara, pd.Series) else np.asarray(mascara, dtype=bool)
        if arr.any():
            regras.append((arr, motivo))

    # 1. EAN (obrigatorio, numerico valido e sem duplicados)
    ean_nulo = _para_bool(df["EAN"].isna())
    ean_formato_invalido = ~ean_nulo & _para_bool(df["EAN_MERGE"].isna())
    ean_duplicado = _para_bool(df["EAN_MERGE"].notna() & df["EAN_MERGE"].duplicated(keep=False))

    registrar(ean_nulo, "EAN vazio")
    registrar(ean_formato_invalido, "EAN deve ser numérico válido")
    registrar(ean_duplicado, "EAN duplicado na planilha da contabilidade")

    # 2. NCM (obrigatorio, somente digitos e 8 posicoes apos completar 7 -> 8)
    ncm_nulo = _para_bool(df["NCM_VALIDADO"].isna())
    ncm_digitos = _para_bool(df["NCM_VALIDADO"].str.fullmatch(r"\d+"))
    ncm_nao_numerico = ~ncm_nulo & ~ncm_digitos
    ncm_tamanho_invalido = ncm_digitos & _para_bool(df["NCM_VALIDADO"].str.len() != 8)

    registrar(ncm_nulo, "NCM vazio")
    registrar(ncm_nao_numerico, "NCM deve conter apenas dígitos numericos")
    registrar(ncm_tamanho_invalido, "NCM deve possuir 8 posições")

    # 3. EX TIPI (normalizado para 2 digitos; nulo/'-' ja virou '00')
    ex_invalido = ~_para_bool(df["EX_TIPI"].str.fullmatch(r"\d{2}"))
    registrar(ex_invalido, "EX TIPI inválido")

    # 4. Campos numericos (IVA, ICMS, PIS, COFINS)
    iva_inv = _para_bool(normalizado.iva_invalido)
    icms_alq_inv = _para_bool(normalizado.icms_alq_invalida)
    icms_red_inv = _para_bool(normalizado.icms_red_invalida)
    pis_alq_inv = _para_bool(normalizado.pis_alq_invalida)
    cofins_alq_inv = _para_bool(normalizado.cofins_alq_invalida)

    registrar(iva_inv, "% do IVA inválido")
    registrar(icms_alq_inv, "Alíquota ICMS inválida")
    registrar(icms_red_inv, "Redução ICMS inválida")
    registrar(pis_alq_inv, "Alíquota PIS inválida")
    registrar(cofins_alq_inv, "Alíquota COFINS inválida")

    # 5. Regras de ICMS por CST
    cst_icms = df["CST_ICMS"]
    alq_icms = df["ALIQUOTA_ICMS"].to_numpy(dtype=float)
    red_icms = df["REDUCAO_ICMS"].to_numpy(dtype=float)
    cbenef_vazio = _para_bool(df["CBENEF"].isna())
    cest_vazio = _para_bool(df["CEST"].isna())
    icms_num_ok = ~(icms_alq_inv | icms_red_inv)

    cst_icms_nulo = _para_bool(cst_icms.isna())
    cst_icms_90 = _para_bool(cst_icms == "90")
    cst_icms_invalido = ~cst_icms_nulo & ~cst_icms_90 & ~_para_bool(cst_icms.isin(CSTS_ICMS_VALIDOS))

    registrar(cst_icms_nulo, "CST ICMS nulo")
    registrar(cst_icms_90, "CST ICMS 90 não permitido")
    registrar(cst_icms_invalido, "CST ICMS inválido")

    # CST 00: aliquota > 0 e reducao == 0
    eh_cst_00 = _para_bool(cst_icms == "00")
    registrar(eh_cst_00 & icms_num_ok & (alq_icms <= 0), "CST 00 exige alíquota de ICMS maior que zero")
    registrar(
        eh_cst_00 & icms_num_ok & ~np.isclose(red_icms, 0.0, atol=TOLERANCIA_FLOAT),
        "CST 00 exige redução de ICMS igual a zero",
    )

    # CST 20: aliquota > 0, reducao > 0 e CBENEF preenchido
    eh_cst_20 = _para_bool(cst_icms == "20")
    registrar(eh_cst_20 & icms_num_ok & (alq_icms <= 0), "CST 20 exige alíquota de ICMS maior que zero")
    registrar(eh_cst_20 & icms_num_ok & (red_icms <= 0), "CST 20 exige redução de ICMS maior que zero")
    registrar(eh_cst_20 & cbenef_vazio, "CST 20 exige cBenef preenchido")

    # CST 40: aliquota == 0, reducao == 0 e CBENEF preenchido
    eh_cst_40 = _para_bool(cst_icms == "40")
    registrar(
        eh_cst_40 & icms_num_ok & ~np.isclose(alq_icms, 0.0, atol=TOLERANCIA_FLOAT),
        "CST 40 exige alíquota de ICMS igual a zero",
    )
    registrar(
        eh_cst_40 & icms_num_ok & ~np.isclose(red_icms, 0.0, atol=TOLERANCIA_FLOAT),
        "CST 40 exige redução de ICMS igual a zero",
    )
    registrar(eh_cst_40 & cbenef_vazio, "CST 40 exige cBenef preenchido")

    # CST 60: aliquota e reducao opcionais; CEST obrigatorio
    eh_cst_60 = _para_bool(cst_icms == "60")
    registrar(eh_cst_60 & cest_vazio, "CST 60 exige CEST preenchido")

    # 6. Regras de PIS / COFINS
    cst_pis = df["CST_PIS"]
    cst_cofins = df["CST_COFINS"]
    alq_pis = df["ALIQUOTA_PIS"].to_numpy(dtype=float)
    alq_cofins = df["ALIQUOTA_COFINS"].to_numpy(dtype=float)
    pc_num_ok = ~(pis_alq_inv | cofins_alq_inv)

    cst_pis_nulo = _para_bool(cst_pis.isna())
    cst_cofins_nulo = _para_bool(cst_cofins.isna())
    csts_pc_presentes = ~cst_pis_nulo & ~cst_cofins_nulo
    csts_pc_diferentes = csts_pc_presentes & _para_bool(cst_pis != cst_cofins)
    csts_pc_iguais = csts_pc_presentes & ~csts_pc_diferentes

    registrar(cst_pis_nulo, "CST PIS nulo")
    registrar(cst_cofins_nulo, "CST COFINS nulo")
    registrar(csts_pc_diferentes, "CST PIS e CST COFINS devem ser iguais")

    cst_pc_invalido = csts_pc_iguais & ~_para_bool(cst_pis.isin(CSTS_PIS_COFINS_VALIDOS))
    registrar(cst_pc_invalido, "CST PIS/COFINS inválido (permitidos: 01, 04, 06)")

    eh_pc_01 = csts_pc_iguais & _para_bool(cst_pis == "01")
    pc_01_errado = eh_pc_01 & pc_num_ok & (
        ~np.isclose(alq_pis, ALIQUOTA_PIS_CST_01, atol=TOLERANCIA_FLOAT)
        | ~np.isclose(alq_cofins, ALIQUOTA_COFINS_CST_01, atol=TOLERANCIA_FLOAT)
    )
    registrar(pc_01_errado, "CST PIS/COFINS 01 exige PIS 1,65% e COFINS 7,6%")

    eh_pc_04_06 = csts_pc_iguais & _para_bool(cst_pis.isin({"04", "06"}))
    pc_04_06_errado = eh_pc_04_06 & pc_num_ok & (
        ~np.isclose(alq_pis, 0.0, atol=TOLERANCIA_FLOAT)
        | ~np.isclose(alq_cofins, 0.0, atol=TOLERANCIA_FLOAT)
    )
    registrar(pc_04_06_errado, "CST PIS/COFINS 04/06 exige alíquotas zeradas")

    # Consolidacao dos motivos apenas para linhas com erro
    tem_erro = np.zeros(len(df), dtype=bool)
    for mascara, _ in regras:
        tem_erro |= mascara

    indices_erro = np.flatnonzero(tem_erro)
    motivos_por_linha: list[str] = []
    for pos in indices_erro:
        motivos = [msg for mascara, msg in regras if mascara[pos]]
        motivos_por_linha.append("; ".join(motivos))

    df_validos = df.loc[~tem_erro].reset_index(drop=True)
    df_inconsistencias = df_mg.iloc[indices_erro].copy().reset_index(drop=True)
    for col_cst in ("CST_ICMS", "CST_PIS", "CST_COFINS"):
        if col_cst in df_inconsistencias.columns:
            df_inconsistencias[col_cst] = df.iloc[indices_erro][col_cst].reset_index(drop=True)
    df_inconsistencias["MOTIVO"] = pd.Series(motivos_por_linha, dtype="string")

    return ResultadoValidacaoMG(
        df_validos=df_validos,
        df_inconsistencias=df_inconsistencias,
    )
