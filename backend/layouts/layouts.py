"""Definicoes de layout e mapeamentos das planilhas da contabilidade (MG) e do ERP."""

from typing import Final

# Grupos de cabecalho da planilha da contabilidade que devem ser ignorados na v3
GRUPOS_IGNORADOS_MG: Final[tuple[str, ...]] = (
    "IBS / CBS",
    "IBS/CBS",
    "REFORMA TRIBUTARIA",
)

# Mapa (grupo_linha_2_normalizado, subcoluna_linha_3_normalizada) -> nome canonico interno.
# Aceita pequenas variacoes na posicao do titulo (ex.: linha 2 ou linha 3) para maior robustez.
MAPA_CABECALHO_MG: Final[dict[tuple[str, str], str]] = {
    # Identificacao do produto
    ("", "COD. EAN"): "EAN",
    ("", "COD EAN"): "EAN",
    ("", "EAN"): "EAN",
    ("", "DESCRICAO"): "DESCRICAO",
    ("", "NCM"): "NCM_ANTIGO",
    # Classificacao NCM / EX TIPI (normalmente na linha 2, linha 3 vazia)
    ("NCM VALIDADO", ""): "NCM_VALIDADO",
    ("", "NCM VALIDADO"): "NCM_VALIDADO",
    ("NCM VALIDADO", "NCM VALIDADO"): "NCM_VALIDADO",
    ("EX TIPI", ""): "EX_TIPI",
    ("", "EX TIPI"): "EX_TIPI",
    ("EX TIPI", "EX TIPI"): "EX_TIPI",
    # Bloco ICMS - SAIDA
    ("ICMS - SAIDA", "% DO IVA"): "IVA",
    ("ICMS - SAIDA", "ALIQUOTA"): "ALIQUOTA_ICMS",
    ("ICMS - SAIDA", "REDUCAO"): "REDUCAO_ICMS",
    ("ICMS - SAIDA", "CST"): "CST_ICMS",
    ("ICMS - SAIDA", "CBENEF"): "CBENEF",
    # CEST opcional (geralmente apos cBenef sob ICMS - SAIDA, mas aceitamos tambem isolado)
    ("ICMS - SAIDA", "CEST"): "CEST",
    ("CEST", ""): "CEST",
    ("", "CEST"): "CEST",
    ("CEST", "CEST"): "CEST",
    # Bloco PIS - SAIDA
    ("PIS - SAIDA", "ALIQUOTA"): "ALIQUOTA_PIS",
    ("PIS - SAIDA", "CST"): "CST_PIS",
    # Bloco COFINS - SAIDA
    ("COFINS - SAIDA", "ALIQUOTA"): "ALIQUOTA_COFINS",
    ("COFINS - SAIDA", "CST"): "CST_COFINS",
    # Bloco TAB-EFD CONTRIBUICOES
    ("TAB-EFD CONTRIBUICOES", "NATUREZA RECEITA"): "NATUREZA_RECEITA",
    ("", "NATUREZA RECEITA"): "NATUREZA_RECEITA",
}

# Campos canonicos obrigatorios na planilha da contabilidade.
# CEST e DESCRICAO/NCM_ANTIGO sao opcionais no cabecalho (CEST ausente gera inconsistencia apenas em CST 60).
CAMPOS_OBRIGATORIOS_MG: Final[list[str]] = [
    "EAN",
    "NCM_VALIDADO",
    "EX_TIPI",
    "IVA",
    "ALIQUOTA_ICMS",
    "REDUCAO_ICMS",
    "CST_ICMS",
    "CBENEF",
    "ALIQUOTA_PIS",
    "CST_PIS",
    "ALIQUOTA_COFINS",
    "CST_COFINS",
    "NATUREZA_RECEITA",
]

# Descricao amigavel de onde cada campo obrigatorio e esperado na planilha original da contabilidade
ROTULOS_ORIGINAIS_MG: Final[dict[str, str]] = {
    "EAN": "Cod. Ean",
    "NCM_VALIDADO": "NCM VALIDADO",
    "EX_TIPI": "EX TIPI",
    "IVA": "ICMS - SAIDA > % do IVA",
    "ALIQUOTA_ICMS": "ICMS - SAIDA > ALIQUOTA",
    "REDUCAO_ICMS": "ICMS - SAIDA > REDUCAO",
    "CST_ICMS": "ICMS - SAIDA > CST",
    "CBENEF": "ICMS - SAIDA > cBenef",
    "ALIQUOTA_PIS": "PIS - SAIDA > ALIQUOTA",
    "CST_PIS": "PIS - SAIDA > CST",
    "ALIQUOTA_COFINS": "COFINS - SAIDA > ALIQUOTA",
    "CST_COFINS": "COFINS - SAIDA > CST",
    "NATUREZA_RECEITA": "TAB-EFD CONTRIBUICOES > NATUREZA RECEITA",
}

CAMPOS_OPCIONAIS_MG: Final[list[str]] = [
    "DESCRICAO",
    "NCM_ANTIGO",
    "CEST",
]

# Campos obrigatorios na planilha exportada do ERP (mantendo E_CEST e S_CEST conforme layout real)
CAMPOS_OBRIGATORIOS_ERP: Final[list[str]] = [
    "PRODUTO_ATIVO",
    "PRODUTO",
    "EAN",
    "PR_NOME",
    "EI_CST",
    "EI_ALQ",
    "EI_RBC",
    "MVA_PAUTA",
    "MVA",
    "SNC_CST",
    "SNC_ALQ",
    "SNC_RBC",
    "NCM",
    "NCM_EX",
    "PIS_CST_E",
    "PIS_ALQ_E",
    "COFINS_CST_E",
    "COFINS_ALQ_E",
    "PIS_CST_S",
    "PIS_ALQ_S",
    "COFINS_CST_S",
    "COFINS_ALQ_S",
    "COD_NATUREZA_CREDITO",
    "COD_NATUREZA_RECEITA",
    "IPI_VALOR",
    "UF_FCP",
    "ALQ_FCP",
    "ALQ_FCPST",
    "E_CEST",
    "EI_CBENEF",
    "S_CEST",
    "SNC_CBENEF",
]

# Layout oficial de saida do arquivo final para importacao no ERP
# (exclui PRODUTO - codigo interno - e EAN2 - coluna excedente do select)
COLUNAS_LAYOUT_FINAL_ERP: Final[list[str]] = [
    "PRODUTO_ATIVO",
    "EAN",
    "PR_NOME",
    "EI_CST",
    "EI_ALQ",
    "EI_RBC",
    "MVA_PAUTA",
    "MVA",
    "SNC_CST",
    "SNC_ALQ",
    "SNC_RBC",
    "NCM",
    "NCM_EX",
    "PIS_CST_E",
    "PIS_ALQ_E",
    "COFINS_CST_E",
    "COFINS_ALQ_E",
    "PIS_CST_S",
    "PIS_ALQ_S",
    "COFINS_CST_S",
    "COFINS_ALQ_S",
    "COD_NATUREZA_CREDITO",
    "COD_NATUREZA_RECEITA",
    "IPI_VALOR",
    "CODIGO_DESTINO",
    "UF_FCP",
    "ALQ_FCP",
    "ALQ_FCPST",
    "E_CEST",
    "EI_CBENEF",
    "S_CEST",
    "SNC_CBENEF",
]

# Layout do relatorio de produtos nao alterados (mantem PRODUTO para referencia, exclui EAN2)
COLUNAS_NAO_ALTERADOS_ERP: Final[list[str]] = [
    "PRODUTO_ATIVO",
    "PRODUTO",
    *COLUNAS_LAYOUT_FINAL_ERP[1:],
]

# Colunas do ERP que devem ser preservadas como texto para nao perder zeros a esquerda
COLUNAS_TEXTO_ERP: Final[list[str]] = [
    "PRODUTO_ATIVO",
    "PRODUTO",
    "EAN",
    "PR_NOME",
    "EI_CST",
    "SNC_CST",
    "NCM",
    "NCM_EX",
    "PIS_CST_E",
    "COFINS_CST_E",
    "PIS_CST_S",
    "COFINS_CST_S",
    "COD_NATUREZA_CREDITO",
    "COD_NATUREZA_RECEITA",
    "CODIGO_DESTINO",
    "UF_FCP",
    "E_CEST",
    "EI_CBENEF",
    "S_CEST",
    "SNC_CBENEF",
]
