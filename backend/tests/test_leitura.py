"""Testes unitarios da leitura e validacao de cabecalhos das planilhas MG e ERP."""

from io import BytesIO
import openpyxl
import pandas as pd
import pytest

from layouts.layouts import CAMPOS_OBRIGATORIOS_ERP, CAMPOS_OBRIGATORIOS_MG
from services.leitura import (
    ErroLayoutPlanilha,
    ErroLeituraPlanilha,
    ler_planilha_erp,
    ler_planilha_mg,
    validar_layout_erp,
    validar_layout_mg,
)


def _criar_xlsx_mg(
    *,
    incluir_cest: bool = False,
    cest_isolado_linha2: bool = False,
    incluir_ibs_cbs: bool = True,
    remover_chaves: set[tuple[str, str]] | None = None,
    linhas_dados: list[list[object]] | None = None,
) -> bytes:
    """Monta em memoria uma planilha no cabecalho original de 3 linhas da contabilidade."""
    remover = remover_chaves or set()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Planilha1"

    # Definicao das colunas do cabecalho original (supergrupo, grupo, subcoluna, valor_padrao)
    colunas: list[tuple[str | None, str | None, str | None, object]] = [
        (None, None, "Cod. Ean", 7891024146606),
        (None, None, "Descrição", "PRODUTO TESTE 500ML"),
        (None, None, "NCM", "34025000"),
        ("CLASSIFICADO PELA MG", "NCM VALIDADO", None, 34025000),
        ("CLASSIFICADO PELA MG", "EX TIPI", None, 0),
        ("CLASSIFICADO PELA MG", "ICMS - SAÍDA", "% do IVA", 0),
        ("CLASSIFICADO PELA MG", "ICMS - SAÍDA", "ALIQUOTA", 18),
        ("CLASSIFICADO PELA MG", "ICMS - SAÍDA", "REDUÇÃO", 0),
        ("CLASSIFICADO PELA MG", "ICMS - SAÍDA", "CST", 0),
        ("CLASSIFICADO PELA MG", "ICMS - SAÍDA", "cBenef", "-"),
    ]

    if incluir_cest:
        if cest_isolado_linha2:
            colunas.append(("CLASSIFICADO PELA MG", "CEST", None, "0100100"))
        else:
            colunas.append(("CLASSIFICADO PELA MG", "ICMS - SAÍDA", "CEST", "0100100"))

    colunas.extend(
        [
            ("CLASSIFICADO PELA MG", "PIS - SAÍDA", "ALIQUOTA", 1.65),
            ("CLASSIFICADO PELA MG", "PIS - SAÍDA", "CST", 1),
            ("CLASSIFICADO PELA MG", "COFINS - SAÍDA", "ALIQUOTA", 7.6),
            ("CLASSIFICADO PELA MG", "COFINS - SAÍDA", "CST", 1),
            ("CLASSIFICADO PELA MG", "TAB-EFD CONTRIBUIÇÕES", "NATUREZA RECEITA", 0),
        ]
    )

    if incluir_ibs_cbs:
        colunas.extend(
            [
                (None, None, None, None),  # coluna separadora vazia
                ("REFORMA TRIBUTÁRIA - IBS/CBS ", "IBS / CBS", "CST", 0),
                ("REFORMA TRIBUTÁRIA - IBS/CBS ", "IBS / CBS", "Descrição CST ", "Tributação integral"),
                ("REFORMA TRIBUTÁRIA - IBS/CBS ", "IBS / CBS", "cClassTrib", 1),
                ("REFORMA TRIBUTÁRIA - IBS/CBS ", "IBS / CBS", "Descrição cClassTrib", "Integral"),
            ]
        )

    colunas_filtradas = [
        c for c in colunas if (c[1] or "", c[2] or "") not in remover
    ]

    # Escreve linhas 1, 2 e 3 simulando celulas mescladas (valor apenas na 1a celula do bloco)
    ultimo_super = None
    ultimo_grupo = None
    inicio_super = None
    inicio_grupo = None

    def _fechar_merge(linha: int, inicio: int | None, fim: int) -> None:
        if inicio is not None and fim > inicio:
            ws.merge_cells(start_row=linha, start_column=inicio, end_row=linha, end_column=fim)

    for col_idx, (sup, grp, sub, _) in enumerate(colunas_filtradas, start=1):
        if sup != ultimo_super:
            _fechar_merge(1, inicio_super, col_idx - 1)
            ultimo_super = sup
            inicio_super = col_idx if sup is not None else None
            if sup is not None:
                ws.cell(row=1, column=col_idx, value=sup)

        if grp != ultimo_grupo:
            _fechar_merge(2, inicio_grupo, col_idx - 1)
            ultimo_grupo = grp
            inicio_grupo = col_idx if grp is not None else None
            if grp is not None:
                ws.cell(row=2, column=col_idx, value=grp)

        if sub is not None:
            ws.cell(row=3, column=col_idx, value=sub)

    _fechar_merge(1, inicio_super, len(colunas_filtradas))
    _fechar_merge(2, inicio_grupo, len(colunas_filtradas))

    dados = linhas_dados if linhas_dados is not None else [[c[3] for c in colunas_filtradas]]
    for row_offset, linha in enumerate(dados, start=4):
        for col_idx, val in enumerate(linha, start=1):
            ws.cell(row=row_offset, column=col_idx, value=val)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _criar_xlsx_erp(
    *,
    incluir_extras: bool = True,
    remover_colunas: set[str] | None = None,
    linhas_dados: list[dict[str, object]] | None = None,
) -> bytes:
    """Monta em memoria uma planilha no formato real exportado do ERP."""
    remover = remover_colunas or set()
    colunas = list(CAMPOS_OBRIGATORIOS_ERP)
    if incluir_extras:
        colunas.extend(["CODIGO_DESTINO", "EAN2"])
    colunas = [c for c in colunas if c not in remover]

    linha_padrao = {
        "PRODUTO_ATIVO": "S",
        "PRODUTO": "78028",
        "EAN": "07891024146606",
        "PR_NOME": "PRODUTO TESTE 500ML",
        "EI_CST": "00",
        "EI_ALQ": 18,
        "EI_RBC": 0,
        "MVA_PAUTA": 0,
        "MVA": 0,
        "SNC_CST": "00",
        "SNC_ALQ": 18,
        "SNC_RBC": 0,
        "NCM": "34025000",
        "NCM_EX": "00",
        "PIS_CST_E": "50",
        "PIS_ALQ_E": 1.65,
        "COFINS_CST_E": "50",
        "COFINS_ALQ_E": 7.6,
        "PIS_CST_S": "01",
        "PIS_ALQ_S": 1.65,
        "COFINS_CST_S": "01",
        "COFINS_ALQ_S": 7.6,
        "COD_NATUREZA_CREDITO": None,
        "COD_NATUREZA_RECEITA": None,
        "IPI_VALOR": 0,
        "UF_FCP": None,
        "ALQ_FCP": None,
        "ALQ_FCPST": None,
        "E_CEST": "0100200",
        "EI_CBENEF": None,
        "S_CEST": "0100200",
        "SNC_CBENEF": None,
        "CODIGO_DESTINO": "00",
        "EAN2": "7891024146606",
    }

    registros = linhas_dados if linhas_dados is not None else [linha_padrao]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Select produt"
    ws.append(colunas)
    for reg in registros:
        ws.append([reg.get(col) for col in colunas])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_ler_planilha_mg_cabecalho_original_sem_cest_ignora_ibs_cbs():
    arquivo = _criar_xlsx_mg(incluir_cest=False, incluir_ibs_cbs=True)

    resultado = ler_planilha_mg(arquivo)

    assert resultado.possui_coluna_cest is False
    assert set(CAMPOS_OBRIGATORIOS_MG).issubset(resultado.df.columns)
    assert "CEST" in resultado.df.columns
    assert resultado.df["CEST"].isna().all()
    assert len(resultado.df) == 1

    # Confirma que os blocos ICMS, PIS e COFINS nao se misturaram e IBS/CBS foi ignorado
    linha = resultado.df.iloc[0]
    assert linha["EAN"] == "7891024146606"
    assert linha["NCM_VALIDADO"] == "34025000"
    assert linha["EX_TIPI"] == "0"
    assert linha["ALIQUOTA_ICMS"] == "18"
    assert linha["CST_ICMS"] == "0"
    assert linha["CBENEF"] == "-"
    assert linha["ALIQUOTA_PIS"] == "1.65"
    assert linha["CST_PIS"] == "1"
    assert linha["ALIQUOTA_COFINS"] == "7.6"
    assert linha["CST_COFINS"] == "1"
    assert linha["NATUREZA_RECEITA"] == "0"
    assert any("IBS" in col for col in resultado.colunas_ignoradas)
    assert all("IBS" not in col for col in resultado.df.columns)


def test_ler_planilha_mg_com_cest_apos_cbenef():
    arquivo = _criar_xlsx_mg(incluir_cest=True, cest_isolado_linha2=False)

    resultado = ler_planilha_mg(arquivo)

    assert resultado.possui_coluna_cest is True
    assert resultado.df.iloc[0]["CEST"] == "0100100"


def test_ler_planilha_mg_com_cest_isolado_na_linha2():
    arquivo = _criar_xlsx_mg(incluir_cest=True, cest_isolado_linha2=True)

    resultado = ler_planilha_mg(arquivo)

    assert resultado.possui_coluna_cest is True
    assert resultado.df.iloc[0]["CEST"] == "0100100"


def test_validar_layout_mg_valido_sem_e_com_cest():
    faltantes_sem, possui_cest_sem = validar_layout_mg(_criar_xlsx_mg(incluir_cest=False))
    assert faltantes_sem == []
    assert possui_cest_sem is False

    faltantes_com, possui_cest_com = validar_layout_mg(_criar_xlsx_mg(incluir_cest=True))
    assert faltantes_com == []
    assert possui_cest_com is True


def test_validar_e_ler_planilha_mg_com_colunas_faltantes():
    arquivo = _criar_xlsx_mg(
        remover_chaves={("ICMS - SAÍDA", "cBenef"), ("COFINS - SAÍDA", "CST")}
    )

    faltantes, _ = validar_layout_mg(arquivo)
    assert "ICMS - SAIDA > cBenef" in faltantes
    assert "COFINS - SAIDA > CST" in faltantes

    with pytest.raises(ErroLayoutPlanilha) as exc_info:
        ler_planilha_mg(arquivo)

    assert exc_info.value.campos_faltantes == faltantes


def test_ler_planilha_mg_com_menos_de_3_linhas_lanca_erro_layout():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Cod. Ean", "Descrição"])
    buf = BytesIO()
    wb.save(buf)

    with pytest.raises(ErroLayoutPlanilha):
        ler_planilha_mg(buf.getvalue())


def test_ler_planilha_erp_valida_preserva_zeros_e_colunas_extras():
    arquivo = _criar_xlsx_erp(incluir_extras=True)

    assert validar_layout_erp(arquivo) == []

    df_erp = ler_planilha_erp(arquivo)
    assert len(df_erp) == 1
    assert set(CAMPOS_OBRIGATORIOS_ERP).issubset(df_erp.columns)
    assert {"CODIGO_DESTINO", "EAN2"}.issubset(df_erp.columns)

    linha = df_erp.iloc[0]
    assert linha["EAN"] == "07891024146606"
    assert linha["E_CEST"] == "0100200"
    assert linha["S_CEST"] == "0100200"
    assert linha["EI_CST"] == "00"
    assert linha["NCM_EX"] == "00"


def test_validar_e_ler_planilha_erp_com_colunas_faltantes():
    arquivo = _criar_xlsx_erp(remover_colunas={"E_CEST", "PRODUTO"})

    faltantes = validar_layout_erp(arquivo)
    assert faltantes == ["PRODUTO", "E_CEST"]

    with pytest.raises(ErroLayoutPlanilha) as exc_info:
        ler_planilha_erp(arquivo)

    assert exc_info.value.campos_faltantes == ["PRODUTO", "E_CEST"]


def test_arquivo_invalido_lanca_erro_leitura():
    lixo = b"isto nao e uma planilha excel valida"

    with pytest.raises(ErroLeituraPlanilha):
        validar_layout_mg(lixo)

    with pytest.raises(ErroLeituraPlanilha):
        ler_planilha_mg(lixo)

    with pytest.raises(ErroLeituraPlanilha):
        validar_layout_erp(lixo)

    with pytest.raises(ErroLeituraPlanilha):
        ler_planilha_erp(lixo)


def test_app_importa_sem_erros():
    import app as app_module

    assert app_module.app is not None
