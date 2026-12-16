"""Testes unitarios do merge ERP x MG, regras pos-merge e exportacao dos 5 arquivos."""

from pathlib import Path
import pandas as pd
import pytest

from services.exportacao import exportar_resultado_para_diretorio
from services.merge import executar_merge_e_regras_pos_merge
from services.regras_tributarias import validar_regras_mg


def _linha_erp(**sobrescrever: object) -> dict[str, object]:
    base: dict[str, object] = {
        "PRODUTO_ATIVO": "S",
        "PRODUTO": "1001",
        "EAN": "07891024146606",
        "PR_NOME": "PRODUTO BASE",
        "EI_CST": "70",
        "EI_ALQ": "18",
        "EI_RBC": "33.33",
        "MVA_PAUTA": "0",
        "MVA": "45.5",
        "SNC_CST": "60",
        "SNC_ALQ": "18",
        "SNC_RBC": "0",
        "NCM": "34025000",
        "NCM_EX": "00",
        "PIS_CST_E": "50",
        "PIS_ALQ_E": "1.65",
        "COFINS_CST_E": "50",
        "COFINS_ALQ_E": "7.6",
        "PIS_CST_S": "01",
        "PIS_ALQ_S": "1.65",
        "COFINS_CST_S": "01",
        "COFINS_ALQ_S": "7.6",
        "COD_NATUREZA_CREDITO": None,
        "COD_NATUREZA_RECEITA": None,
        "IPI_VALOR": "0",
        "CODIGO_DESTINO": "00",
        "EAN2": "7891024146606",
        "UF_FCP": "SP",
        "ALQ_FCP": "2",
        "ALQ_FCPST": None,
        "E_CEST": "2806200",
        "EI_CBENEF": "SP020030",
        "S_CEST": "1705100",
        "SNC_CBENEF": "SP020030",
    }
    base.update(sobrescrever)
    return base


def _linha_mg(**sobrescrever: object) -> dict[str, object]:
    base: dict[str, object] = {
        "EAN": "7891024146606",
        "DESCRICAO": "PRODUTO BASE",
        "NCM_VALIDADO": "1012100",  # 7 digitos -> 01012100
        "EX_TIPI": "0",
        "IVA": "0",
        "ALIQUOTA_ICMS": "18",
        "REDUCAO_ICMS": "0",
        "CST_ICMS": "0",
        "CBENEF": "-",
        "CEST": None,
        "ALIQUOTA_PIS": "1.65",
        "CST_PIS": "1",
        "ALIQUOTA_COFINS": "7.6",
        "CST_COFINS": "1",
        "NATUREZA_RECEITA": "0",
    }
    base.update(sobrescrever)
    return base


def test_merge_sobrescreve_saidas_absolutamente_herda_entradas_e_remove_produto():
    df_erp = pd.DataFrame(
        [
            # Ativo: era CST 60 com S_CEST e SNC_CBENEF -> MG muda para CST 00 (limpa S_CEST e SNC_CBENEF)
            _linha_erp(
                PRODUTO_ATIVO="S",
                PRODUTO="1001",
                EAN="07891024146606",
                E_CEST="2806200",
                S_CEST="1705100",
                SNC_CBENEF="SP020030",
            ),
            # Inativo: MG atualiza para CST 60 com CEST -> entra no final, atualiza S_CEST e preserva E_CEST
            _linha_erp(
                PRODUTO_ATIVO="N",
                PRODUTO="1002",
                EAN="00000000009172",
                EAN2="9172",
                E_CEST="9900100",
                S_CEST="1100100",
                SNC_CST="00",
            ),
            # Ativo nao presente na MG -> vai para nao_alterados
            _linha_erp(
                PRODUTO_ATIVO="S",
                PRODUTO="1003",
                EAN="07899999999999",
                EAN2="7899999999999",
            ),
        ]
    )

    df_mg = pd.DataFrame(
        [
            _linha_mg(EAN="7891024146606", CST_ICMS="0", CBENEF="-", CEST=None),
            _linha_mg(
                EAN="9172",
                NCM_VALIDADO="22021000",
                CST_ICMS="60",
                IVA="Pauta",
                ALIQUOTA_ICMS="18",
                REDUCAO_ICMS="0",
                CBENEF="-",
                CEST="01.001.00",
                CST_PIS="6",
                ALIQUOTA_PIS="0",
                CST_COFINS="6",
                ALIQUOTA_COFINS="0",
                NATUREZA_RECEITA="2",
            ),
        ]
    )

    validacao = validar_regras_mg(df_mg)
    res = executar_merge_e_regras_pos_merge(
        df_erp,
        validacao.df_validos,
        validacao.df_inconsistencias,
        possui_coluna_cest=True,
    )

    # Contagens
    assert res.resumo.total_erp == 3
    assert res.resumo.ativos_erp == 2
    assert res.resumo.inativos_erp == 1
    assert res.resumo.total_atualizados == 2
    assert res.resumo.ativos_atualizados == 1
    assert res.resumo.inativos_atualizados == 1
    assert res.resumo.total_nao_alterados == 1
    assert res.resumo.ativos_nao_alterados == 1
    assert res.resumo.total_inconsistencias == 0

    # Colunas PRODUTO e EAN2 removidas do arquivo final; layout oficial preservado
    assert "PRODUTO" not in res.df_atualizados.columns
    assert "EAN2" not in res.df_atualizados.columns
    assert "EAN2" not in res.df_nao_alterados.columns
    assert {"PRODUTO_ATIVO", "CODIGO_DESTINO", "E_CEST", "S_CEST"}.issubset(
        res.df_atualizados.columns
    )

    # Linha 0 (CST 60 -> CST 00): entradas intactas, S_CEST e SNC_CBENEF limpos para nulo
    l0 = res.df_atualizados.iloc[0]
    assert l0["EAN"] == "07891024146606"
    assert l0["EI_CST"] == "70"
    assert l0["EI_ALQ"] == pytest.approx(18.0)
    assert l0["EI_RBC"] == pytest.approx(33.33)
    assert l0["E_CEST"] == "2806200"
    assert l0["EI_CBENEF"] == "SP020030"
    assert l0["UF_FCP"] == "SP"
    assert l0["ALQ_FCP"] == pytest.approx(2.0)
    assert l0["NCM"] == "01012100"
    assert l0["SNC_CST"] == "00"
    assert pd.isna(l0["S_CEST"])
    assert pd.isna(l0["SNC_CBENEF"])

    # Linha 1 (inativo CST 60): E_CEST herdado do ERP, S_CEST atualizado pela MG, MVA Pauta -> 0
    l1 = res.df_atualizados.iloc[1]
    assert l1["PRODUTO_ATIVO"] == "N"
    assert l1["EAN"] == "00000000009172"
    assert l1["E_CEST"] == "9900100"
    assert l1["S_CEST"] == "0100100"
    assert l1["MVA"] == pytest.approx(0.0)
    assert l1["COD_NATUREZA_RECEITA"] == "2"

    # Comparativo Antes x Depois
    assert len(res.df_serao_alterados) == 2
    assert res.df_serao_alterados.iloc[0]["SNC_CST"] == "60"
    assert res.df_serao_alterados.iloc[0]["SNC_CST_NOVO"] == "00"
    assert res.df_serao_alterados.iloc[0]["S_CEST"] == "1705100"
    assert pd.isna(res.df_serao_alterados.iloc[0]["S_CEST_NOVO"])

    # Nao alterados
    assert len(res.df_nao_alterados) == 1
    assert res.df_nao_alterados.iloc[0]["PRODUTO"] == "1003"


def test_ean_da_mg_ausente_no_erp_vai_para_inconsistencias():
    df_erp = pd.DataFrame([_linha_erp(PRODUTO="1001", EAN="07891024146606")])
    df_mg = pd.DataFrame(
        [
            _linha_mg(EAN="7891024146606"),
            _linha_mg(EAN="7890000000001", DESCRICAO="NAO EXISTE NO ERP"),
        ]
    )

    validacao = validar_regras_mg(df_mg)
    res = executar_merge_e_regras_pos_merge(df_erp, validacao.df_validos, validacao.df_inconsistencias)

    assert res.resumo.total_atualizados == 1
    assert res.resumo.nao_encontrados_erp == 1
    assert res.resumo.total_inconsistencias == 1
    assert res.df_inconsistencias.iloc[0]["EAN"] == "7890000000001"
    assert "EAN não encontrado na planilha do ERP" in res.df_inconsistencias.iloc[0]["MOTIVO"]


def test_conflito_multiplos_eans_mesmo_produto_vs_igualdade_vs_unico_ean():
    df_erp = pd.DataFrame(
        [
            # PRODUTO CONFLITO: 2 EANs com aliquotas diferentes na MG -> ambos rejeitados
            _linha_erp(PRODUTO="P_CONF", EAN="07890000000011"),
            _linha_erp(PRODUTO="P_CONF", EAN="07890000000012"),
            # PRODUTO IGUAL: 2 EANs com tributacao identica na MG -> ambos aprovados
            _linha_erp(PRODUTO="P_IGUAL", EAN="07890000000021"),
            _linha_erp(PRODUTO="P_IGUAL", EAN="07890000000022"),
            # PRODUTO PARCIAL: 2 EANs no ERP, mas so 1 veio na MG -> aprovado normalmente
            _linha_erp(PRODUTO="P_PARC", EAN="07890000000031"),
            _linha_erp(PRODUTO="P_PARC", EAN="07890000000032"),
        ]
    )

    df_mg = pd.DataFrame(
        [
            _linha_mg(EAN="7890000000011", ALIQUOTA_ICMS="18", NATUREZA_RECEITA="0"),
            _linha_mg(EAN="7890000000012", ALIQUOTA_ICMS="12", NATUREZA_RECEITA="0"),
            _linha_mg(EAN="7890000000021", ALIQUOTA_ICMS="18"),
            _linha_mg(EAN="7890000000022", ALIQUOTA_ICMS="18"),
            _linha_mg(EAN="7890000000031", ALIQUOTA_ICMS="18"),
        ]
    )

    validacao = validar_regras_mg(df_mg)
    res = executar_merge_e_regras_pos_merge(df_erp, validacao.df_validos, validacao.df_inconsistencias)

    # P_IGUAL (2) + P_PARC (1) = 3 atualizados
    assert res.resumo.total_atualizados == 3
    assert set(res.df_atualizados["EAN"]) == {
        "07890000000021",
        "07890000000022",
        "07890000000031",
    }

    # P_CONF (2) + EAN nao enviado de P_PARC (1) = 3 nao alterados
    assert res.resumo.total_nao_alterados == 3
    assert set(res.df_nao_alterados["EAN"]) == {
        "07890000000011",
        "07890000000012",
        "07890000000032",
    }

    # P_CONF vai inteiro para inconsistencias com PRODUTO preenchido e motivo padronizado
    assert res.resumo.conflitos_produto_codigos == 1
    assert res.resumo.conflitos_produto_linhas == 2
    assert len(res.df_inconsistencias) == 2
    assert set(res.df_inconsistencias["PRODUTO"]) == {"P_CONF"}
    assert all(
        m == "Mais de uma tributação para o mesmo produto"
        for m in res.df_inconsistencias["MOTIVO"]
    )


def test_todos_registros_mg_invalidos_no_pre_merge():
    df_erp = pd.DataFrame([_linha_erp(PRODUTO="1001", EAN="07891024146606")])
    df_mg = pd.DataFrame([_linha_mg(EAN="7891024146606", CST_ICMS="90")])

    validacao = validar_regras_mg(df_mg)
    res = executar_merge_e_regras_pos_merge(df_erp, validacao.df_validos, validacao.df_inconsistencias)

    assert res.df_atualizados.empty
    assert "PRODUTO" not in res.df_atualizados.columns
    assert res.df_serao_alterados.empty
    assert len(res.df_nao_alterados) == 1
    assert len(res.df_inconsistencias) == 1
    assert res.df_inconsistencias.iloc[0]["PRODUTO"] == "1001"
    assert "CST ICMS 90 não permitido" in res.df_inconsistencias.iloc[0]["MOTIVO"]


def test_exportacao_gera_5_arquivos_preservando_zeros_e_formato_csv(tmp_path: Path):
    df_erp = pd.DataFrame(
        [
            _linha_erp(PRODUTO="1001", EAN="07891024146606", E_CEST="0100200"),
            _linha_erp(PRODUTO="1002", EAN="00000000009172", EAN2="9172"),
        ]
    )
    df_mg = pd.DataFrame(
        [
            _linha_mg(
                EAN="7891024146606",
                NCM_VALIDADO="1012100",
                CST_ICMS="20",
                ALIQUOTA_ICMS="18",
                REDUCAO_ICMS="61,11",
                CBENEF="SP020030",
                CEST=None,
            ),
            _linha_mg(EAN="7890000000999", CST_ICMS="90"),  # inconsistente pre-merge
        ]
    )

    validacao = validar_regras_mg(df_mg)
    res = executar_merge_e_regras_pos_merge(df_erp, validacao.df_validos, validacao.df_inconsistencias)

    caminhos = exportar_resultado_para_diretorio(res, tmp_path, sufixo_data="15122026")
    assert set(caminhos.keys()) == {
        "cadastro_atualizado_csv",
        "cadastro_atualizado_xlsx",
        "serao_alterados_xlsx",
        "nao_alterados_xlsx",
        "inconsistencias_xlsx",
    }
    for caminho in caminhos.values():
        assert caminho.exists()
        assert caminho.stat().st_size > 0

    # Verifica CSV bruto: UTF-8 sem BOM, separador ';', decimal '.', zeros preservados, sem PRODUTO
    csv_bytes = caminhos["cadastro_atualizado_csv"].read_bytes()
    assert not csv_bytes.startswith(b"\xef\xbb\xbf")
    linhas_csv = csv_bytes.decode("utf-8").splitlines()
    cabecalho = linhas_csv[0].split(";")
    assert "PRODUTO" not in cabecalho
    assert "EAN2" not in cabecalho
    assert "PRODUTO_ATIVO" in cabecalho
    assert "07891024146606" in linhas_csv[1]
    assert "01012100" in linhas_csv[1]
    assert "0100200" in linhas_csv[1]
    assert "61.11" in linhas_csv[1]
    assert "1.65" in linhas_csv[1]

    # Releitura dos 4 XLSX via calamine garante zeros a esquerda preservados
    df_final_lido = pd.read_excel(caminhos["cadastro_atualizado_xlsx"], engine="calamine", dtype=str)
    assert len(df_final_lido) == 1
    assert df_final_lido.iloc[0]["EAN"] == "07891024146606"
    assert df_final_lido.iloc[0]["NCM"] == "01012100"
    assert df_final_lido.iloc[0]["E_CEST"] == "0100200"
    assert pd.isna(df_final_lido.iloc[0]["S_CEST"])

    df_nao_alt_lido = pd.read_excel(caminhos["nao_alterados_xlsx"], engine="calamine", dtype=str)
    assert len(df_nao_alt_lido) == 1
    assert df_nao_alt_lido.iloc[0]["EAN"] == "00000000009172"

    df_inc_lido = pd.read_excel(caminhos["inconsistencias_xlsx"], engine="calamine", dtype=str)
    assert len(df_inc_lido) == 1
    assert "CST ICMS 90 não permitido" in df_inc_lido.iloc[0]["MOTIVO"]
