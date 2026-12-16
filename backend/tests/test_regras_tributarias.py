"""Testes unitarios de normalizacao e validacoes fiscais pre-merge da planilha MG."""

import pandas as pd
import pytest

from services.regras_tributarias import validar_regras_mg
from services.transform import gerar_ean_merge


def _linha_valida(**sobrescrever: object) -> dict[str, object]:
    """Cria uma linha base valida (CST 00, PIS/COFINS 01) para composicao nos testes."""
    base: dict[str, object] = {
        "EAN": "7891024146606",
        "DESCRICAO": "PRODUTO PADRAO",
        "NCM_VALIDADO": "34025000",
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


def test_csts_validos_e_normalizacoes_completas():
    df_mg = pd.DataFrame(
        [
            # CST 00 com NCM de 7 digitos, EX nulo, reducao nula, cBenef '-'
            _linha_valida(
                EAN="07891024146606",
                NCM_VALIDADO="1012100",
                EX_TIPI=None,
                REDUCAO_ICMS=None,
                CST_ICMS="0",
                CBENEF="-",
            ),
            # CST 20 com virgula decimal, cBenef minusculo, PIS/COFINS 04 e natureza 1 digito
            _linha_valida(
                EAN="7898075201407",
                CST_ICMS="20",
                ALIQUOTA_ICMS="18",
                REDUCAO_ICMS="61,11",
                CBENEF="sp020030",
                CST_PIS="4",
                ALIQUOTA_PIS="0",
                CST_COFINS="4",
                ALIQUOTA_COFINS="0",
                NATUREZA_RECEITA="2",
            ),
            # CST 40 com aliquota/reducao nulas -> 0 e PIS/COFINS 06
            _linha_valida(
                EAN="7898026320133",
                CST_ICMS="40",
                ALIQUOTA_ICMS=None,
                REDUCAO_ICMS=None,
                CBENEF="SP011690",
                CST_PIS="6",
                ALIQUOTA_PIS=None,
                CST_COFINS="6",
                ALIQUOTA_COFINS=None,
                NATUREZA_RECEITA="918",
            ),
            # CST 60 com IVA 'Pauta', CEST formatado com pontos e aliquota/reducao preenchidas
            _linha_valida(
                EAN="7898026320140",
                CST_ICMS="60",
                IVA="Pauta",
                ALIQUOTA_ICMS="18",
                REDUCAO_ICMS="61.11",
                CEST="17.012.00",
                CBENEF="-",
            ),
            # CST 60 com aliquota e reducao zeradas (opcionais) e IVA 'pauta'
            _linha_valida(
                EAN="7898026320393",
                CST_ICMS="60",
                IVA="pauta",
                ALIQUOTA_ICMS="0",
                REDUCAO_ICMS="0",
                CEST="0100100",
                CBENEF="-",
            ),
        ]
    )

    res = validar_regras_mg(df_mg)

    assert len(res.df_inconsistencias) == 0
    assert len(res.df_validos) == 5

    v = res.df_validos
    # CST 00
    assert v.loc[0, "EAN_MERGE"] == 7891024146606
    assert v.loc[0, "NCM_VALIDADO"] == "01012100"
    assert v.loc[0, "EX_TIPI"] == "00"
    assert v.loc[0, "CST_ICMS"] == "00"
    assert v.loc[0, "REDUCAO_ICMS"] == pytest.approx(0.0)
    assert pd.isna(v.loc[0, "CBENEF"])

    # CST 20
    assert v.loc[1, "REDUCAO_ICMS"] == pytest.approx(61.11)
    assert v.loc[1, "CBENEF"] == "SP020030"
    assert v.loc[1, "CST_PIS"] == "04"
    assert v.loc[1, "CST_COFINS"] == "04"
    assert v.loc[1, "NATUREZA_RECEITA"] == "2"

    # CST 40
    assert v.loc[2, "ALIQUOTA_ICMS"] == pytest.approx(0.0)
    assert v.loc[2, "REDUCAO_ICMS"] == pytest.approx(0.0)
    assert v.loc[2, "CST_PIS"] == "06"

    # CST 60
    assert v.loc[3, "IVA"] == pytest.approx(0.0)
    assert v.loc[3, "CEST"] == "1701200"
    assert pd.isna(v.loc[3, "CBENEF"])
    assert v.loc[4, "IVA"] == pytest.approx(0.0)
    assert v.loc[4, "CEST"] == "0100100"


def test_ean_vazio_invalido_e_duplicado():
    df_mg = pd.DataFrame(
        [
            _linha_valida(EAN=None),
            _linha_valida(EAN="ABC123"),
            _linha_valida(EAN="00000000000000"),
            _linha_valida(EAN="07891024146606"),  # duplicado com a linha abaixo apos normalizacao
            _linha_valida(EAN="7891024146606"),
            _linha_valida(EAN="7898075201407"),  # unica valida
        ]
    )

    res = validar_regras_mg(df_mg)

    assert len(res.df_validos) == 1
    assert res.df_validos.loc[0, "EAN_MERGE"] == 7898075201407

    assert len(res.df_inconsistencias) == 5
    motivos = res.df_inconsistencias["MOTIVO"].tolist()
    assert "EAN vazio" in motivos[0]
    assert "EAN deve ser numérico válido" in motivos[1]
    assert "EAN deve ser numérico válido" in motivos[2]
    assert "EAN duplicado" in motivos[3]
    assert "EAN duplicado" in motivos[4]


def test_ncm_e_ex_tipi_invalidos():
    df_mg = pd.DataFrame(
        [
            _linha_valida(EAN="1", NCM_VALIDADO=None),
            _linha_valida(EAN="2", NCM_VALIDADO="3402ABCD"),
            _linha_valida(EAN="3", NCM_VALIDADO="123456"),  # 6 digitos
            _linha_valida(EAN="4", NCM_VALIDADO="123456789"),  # 9 digitos
            _linha_valida(EAN="5", EX_TIPI="123"),
            _linha_valida(EAN="6", NCM_VALIDADO="1234567", EX_TIPI="-"),  # valido (7->8 e EX '00')
        ]
    )

    res = validar_regras_mg(df_mg)

    assert len(res.df_validos) == 1
    assert res.df_validos.loc[0, "NCM_VALIDADO"] == "01234567"
    assert res.df_validos.loc[0, "EX_TIPI"] == "00"

    motivos = res.df_inconsistencias["MOTIVO"].tolist()
    assert "NCM vazio" in motivos[0]
    assert "NCM deve conter apenas dígitos" in motivos[1]
    assert "NCM deve possuir 8 posições" in motivos[2]
    assert "NCM deve possuir 8 posições" in motivos[3]
    assert "EX TIPI inválido" in motivos[4]


def test_icms_regras_por_cst_inconsistentes():
    df_mg = pd.DataFrame(
        [
            # CST 00 com aliquota 0
            _linha_valida(EAN="1", CST_ICMS="00", ALIQUOTA_ICMS="0", REDUCAO_ICMS="0"),
            # CST 00 com reducao > 0
            _linha_valida(EAN="2", CST_ICMS="00", ALIQUOTA_ICMS="18", REDUCAO_ICMS="10"),
            # CST 20 com reducao 0 e cBenef '-'
            _linha_valida(EAN="3", CST_ICMS="20", ALIQUOTA_ICMS="18", REDUCAO_ICMS="0", CBENEF="-"),
            # CST 40 com aliquota > 0 e sem cBenef
            _linha_valida(EAN="4", CST_ICMS="40", ALIQUOTA_ICMS="12", REDUCAO_ICMS="0", CBENEF=None),
            # CST 60 sem CEST (PIS/COFINS 1 digito deve sair normalizado com 2 digitos nas inconsistencias)
            _linha_valida(
                EAN="5",
                CST_ICMS="60",
                ALIQUOTA_ICMS="18",
                REDUCAO_ICMS="0",
                CEST=None,
                CST_PIS="6",
                ALIQUOTA_PIS="0",
                CST_COFINS="6",
                ALIQUOTA_COFINS="0",
            ),
            # CST 60 com CEST '-'
            _linha_valida(EAN="6", CST_ICMS="60", CEST="-"),
            # CST 90 (sempre inconsistencia, mesmo com aliquota e cBenef)
            _linha_valida(EAN="7", CST_ICMS="90", ALIQUOTA_ICMS="4.5", REDUCAO_ICMS="0", CBENEF="SP040200"),
            # CST nulo
            _linha_valida(EAN="8", CST_ICMS=None),
            # CST nao reconhecido
            _linha_valida(EAN="9", CST_ICMS="70"),
            # IVA invalido (texto diferente de Pauta)
            _linha_valida(EAN="10", IVA="INVALIDO"),
        ]
    )

    res = validar_regras_mg(df_mg)

    assert len(res.df_validos) == 0
    assert len(res.df_inconsistencias) == 10

    motivos = res.df_inconsistencias["MOTIVO"].tolist()
    assert "CST 00 exige alíquota de ICMS maior que zero" in motivos[0]
    assert "CST 00 exige redução de ICMS igual a zero" in motivos[1]
    assert "CST 20 exige redução de ICMS maior que zero" in motivos[2]
    assert "CST 20 exige cBenef preenchido" in motivos[2]
    assert "CST 40 exige alíquota de ICMS igual a zero" in motivos[3]
    assert "CST 40 exige cBenef preenchido" in motivos[3]
    assert "CST 60 exige CEST preenchido" in motivos[4]
    assert res.df_inconsistencias.loc[4, "CST_PIS"] == "06"
    assert res.df_inconsistencias.loc[4, "CST_COFINS"] == "06"
    assert "CST 60 exige CEST preenchido" in motivos[5]
    assert "CST ICMS 90 não permitido" in motivos[6]
    assert "CST ICMS nulo" in motivos[7]
    assert "CST ICMS inválido" in motivos[8]
    assert "% do IVA inválido" in motivos[9]


def test_pis_cofins_regras_inconsistentes():
    df_mg = pd.DataFrame(
        [
            # CSTs diferentes
            _linha_valida(EAN="1", CST_PIS="01", CST_COFINS="04", ALIQUOTA_PIS="1.65", ALIQUOTA_COFINS="0"),
            # CST PIS nulo
            _linha_valida(EAN="2", CST_PIS=None, CST_COFINS="01"),
            # CST 01 com aliquotas zeradas
            _linha_valida(EAN="3", CST_PIS="01", CST_COFINS="01", ALIQUOTA_PIS="0", ALIQUOTA_COFINS="0"),
            # CST 01 com aliquota errada (regime cumulativo 0.65 / 3.0)
            _linha_valida(EAN="4", CST_PIS="01", CST_COFINS="01", ALIQUOTA_PIS="0.65", ALIQUOTA_COFINS="3.0"),
            # CST 04 com aliquota > 0
            _linha_valida(EAN="5", CST_PIS="04", CST_COFINS="04", ALIQUOTA_PIS="1.65", ALIQUOTA_COFINS="0"),
            # CST 06 com COFINS > 0
            _linha_valida(EAN="6", CST_PIS="06", CST_COFINS="06", ALIQUOTA_PIS="0", ALIQUOTA_COFINS="7.6"),
            # CST PIS/COFINS nao permitido
            _linha_valida(EAN="7", CST_PIS="49", CST_COFINS="49", ALIQUOTA_PIS="0", ALIQUOTA_COFINS="0"),
        ]
    )

    res = validar_regras_mg(df_mg)

    assert len(res.df_validos) == 0
    assert len(res.df_inconsistencias) == 7

    motivos = res.df_inconsistencias["MOTIVO"].tolist()
    assert "CST PIS e CST COFINS devem ser iguais" in motivos[0]
    assert "CST PIS nulo" in motivos[1]
    assert "CST PIS/COFINS 01 exige PIS 1,65% e COFINS 7,6%" in motivos[2]
    assert "CST PIS/COFINS 01 exige PIS 1,65% e COFINS 7,6%" in motivos[3]
    assert "CST PIS/COFINS 04/06 exige alíquotas zeradas" in motivos[4]
    assert "CST PIS/COFINS 04/06 exige alíquotas zeradas" in motivos[5]
    assert "CST PIS/COFINS inválido" in motivos[6]


def test_multiplos_erros_na_mesma_linha_preserva_valores_originais():
    df_mg = pd.DataFrame(
        [
            _linha_valida(
                EAN="7891024146606",
                NCM_VALIDADO="1234",
                CST_ICMS="90",
                CST_PIS="01",
                CST_COFINS="01",
                ALIQUOTA_PIS="0",
                ALIQUOTA_COFINS="0",
            )
        ]
    )

    res = validar_regras_mg(df_mg)

    assert len(res.df_validos) == 0
    assert len(res.df_inconsistencias) == 1
    linha = res.df_inconsistencias.iloc[0]
    assert linha["NCM_VALIDADO"] == "1234"
    assert linha["CST_ICMS"] == "90"
    assert linha["CST_PIS"] == "01"
    assert linha["CST_COFINS"] == "01"
    assert "NCM deve possuir 8 posições" in linha["MOTIVO"]
    assert "CST ICMS 90 não permitido" in linha["MOTIVO"]
    assert "CST PIS/COFINS 01 exige PIS 1,65% e COFINS 7,6%" in linha["MOTIVO"]


def test_dataframe_vazio_e_gerar_ean_merge_reutilizavel():
    df_vazio = pd.DataFrame(columns=list(_linha_valida().keys()))
    res = validar_regras_mg(df_vazio)
    assert res.df_validos.empty
    assert res.df_inconsistencias.empty
    assert "EAN_MERGE" in res.df_validos.columns
    assert "MOTIVO" in res.df_inconsistencias.columns

    eans = gerar_ean_merge(pd.Series(["00000000009172", "07891164026509", "7891164026509.0", "ABC"]))
    assert eans.iloc[0] == 9172
    assert eans.iloc[1] == 7891164026509
    assert eans.iloc[2] == 7891164026509
    assert pd.isna(eans.iloc[3])
