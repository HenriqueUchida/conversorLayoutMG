"""Rota de validacao de cabecalho das planilhas MG e ERP."""

from fastapi import APIRouter, File, HTTPException, UploadFile

from schemas import ValidacaoLayoutResponse
from services.leitura import ErroLeituraPlanilha, validar_layout_erp, validar_layout_mg

router = APIRouter()


def _ler_bytes_upload(arquivo: UploadFile, rotulo: str) -> bytes:
    conteudo = arquivo.file.read()
    if not conteudo:
        raise HTTPException(
            status_code=400,
            detail=f"O arquivo enviado para a planilha {rotulo} está vazio.",
        )
    return conteudo


@router.post("/validar-layout", response_model=ValidacaoLayoutResponse)
def validar_layout(
    arquivo_mg: UploadFile = File(...),
    arquivo_erp: UploadFile = File(...),
) -> ValidacaoLayoutResponse:
    """Valida os cabecalhos das planilhas da contabilidade (MG) e do ERP."""
    bytes_mg = _ler_bytes_upload(arquivo_mg, "da contabilidade (MG)")
    bytes_erp = _ler_bytes_upload(arquivo_erp, "do ERP")

    try:
        faltantes_mg, possui_cest = validar_layout_mg(bytes_mg)
    except ErroLeituraPlanilha as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Planilha da contabilidade (MG) inválida: {exc}",
        ) from exc

    try:
        faltantes_erp = validar_layout_erp(bytes_erp)
    except ErroLeituraPlanilha as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Planilha do ERP inválida: {exc}",
        ) from exc

    if faltantes_mg or faltantes_erp:
        raise HTTPException(
            status_code=422,
            detail={
                "mensagem": "Cabeçalho inválido em uma ou mais planilhas.",
                "mg": faltantes_mg,
                "erp": faltantes_erp,
            },
        )

    mensagem = (
        "Layout das duas planilhas validado com sucesso."
        if possui_cest
        else "Layout validado com sucesso (planilha da contabilidade sem coluna CEST — itens CST 60 serão listados como inconsistências)."
    )

    return ValidacaoLayoutResponse(
        sucesso=True,
        mensagem=mensagem,
        possui_coluna_cest=possui_cest,
    )
