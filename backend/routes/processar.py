"""Rotas de processamento completo, consulta de inconsistencias e download por job_id."""

from dataclasses import asdict
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
import pandas as pd

from schemas import (
    ArquivoDownloadInfo,
    ConsultaInconsistenciasResponse,
    MotivoContagem,
    ProcessamentoResponse,
    ResumoProcessamentoResponse,
)
from services.armazenamento import (
    JobNaoEncontradoError,
    MEDIA_TYPES,
    ROTULOS_ARQUIVOS,
    TIPOS_ARQUIVOS_INDIVIDUAIS,
    TipoArquivoInvalidoError,
    consultar_inconsistencias_job,
    gerar_zip_job,
    obter_arquivo_job,
    salvar_job_processamento,
    serializar_dataframe_registros,
)
from services.leitura import (
    ErroLayoutPlanilha,
    ErroLeituraPlanilha,
    ler_planilha_erp,
    ler_planilha_mg,
)
from services.merge import executar_merge_e_regras_pos_merge
from services.regras_tributarias import validar_regras_mg

router = APIRouter()

LIMITE_PREVIA_INCONSISTENCIAS = 200
LIMITE_TOP_MOTIVOS = 25


def _ler_bytes_upload(arquivo: UploadFile, rotulo: str) -> bytes:
    conteudo = arquivo.file.read()
    if not conteudo:
        raise HTTPException(
            status_code=400,
            detail=f"O arquivo enviado para a planilha {rotulo} está vazio.",
        )
    return conteudo


def _agrupar_motivos(df_inconsistencias: pd.DataFrame, limite: int) -> list[MotivoContagem]:
    if df_inconsistencias.empty or "MOTIVO" not in df_inconsistencias.columns:
        return []
    contagens = df_inconsistencias["MOTIVO"].dropna().value_counts().head(limite)
    return [
        MotivoContagem(motivo=str(motivo), quantidade=int(qtd))
        for motivo, qtd in contagens.items()
    ]


@router.post("/processar", response_model=ProcessamentoResponse)
def processar_planilhas(
    arquivo_mg: UploadFile = File(...),
    arquivo_erp: UploadFile = File(...),
) -> ProcessamentoResponse:
    """Valida layout, aplica regras fiscais, realiza merge e gera os arquivos para download."""
    bytes_mg = _ler_bytes_upload(arquivo_mg, "da contabilidade (MG)")
    bytes_erp = _ler_bytes_upload(arquivo_erp, "do ERP")

    faltantes_mg: list[str] = []
    faltantes_erp: list[str] = []
    leitura_mg = None
    df_erp = None

    try:
        leitura_mg = ler_planilha_mg(bytes_mg)
    except ErroLayoutPlanilha as exc:
        faltantes_mg = exc.campos_faltantes
    except ErroLeituraPlanilha as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Planilha da contabilidade (MG) inválida: {exc}",
        ) from exc

    try:
        df_erp = ler_planilha_erp(bytes_erp)
    except ErroLayoutPlanilha as exc:
        faltantes_erp = exc.campos_faltantes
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

    assert leitura_mg is not None and df_erp is not None

    validacao_mg = validar_regras_mg(leitura_mg.df)
    resultado = executar_merge_e_regras_pos_merge(
        df_erp,
        validacao_mg.df_validos,
        validacao_mg.df_inconsistencias,
        possui_coluna_cest=leitura_mg.possui_coluna_cest,
    )

    job = salvar_job_processamento(resultado)

    arquivos_info: list[ArquivoDownloadInfo] = []
    for tipo in TIPOS_ARQUIVOS_INDIVIDUAIS:
        caminho = job.caminhos[tipo]
        arquivos_info.append(
            ArquivoDownloadInfo(
                tipo=tipo,
                rotulo=ROTULOS_ARQUIVOS[tipo],
                nome=caminho.name,
                tamanho_bytes=caminho.stat().st_size,
                url=f"/api/downloads/{job.job_id}/{tipo}",
            )
        )

    arquivos_info.append(
        ArquivoDownloadInfo(
            tipo="todos_zip",
            rotulo=ROTULOS_ARQUIVOS["todos_zip"],
            nome=f"conversor_layout_mg_{job.sufixo_data}.zip",
            tamanho_bytes=None,
            url=f"/api/downloads/{job.job_id}/todos_zip",
        )
    )

    previa = serializar_dataframe_registros(
        resultado.df_inconsistencias, limite=LIMITE_PREVIA_INCONSISTENCIAS
    )

    return ProcessamentoResponse(
        sucesso=True,
        job_id=job.job_id,
        expira_em_minutos=job.expira_em_minutos,
        resumo=ResumoProcessamentoResponse(**asdict(resultado.resumo)),
        resumo_motivos_inconsistencia=_agrupar_motivos(
            resultado.df_inconsistencias, LIMITE_TOP_MOTIVOS
        ),
        total_previa_inconsistencias=len(previa),
        previa_inconsistencias=previa,
        arquivos=arquivos_info,
    )


@router.get("/jobs/{job_id}/inconsistencias", response_model=ConsultaInconsistenciasResponse)
def listar_inconsistencias(
    job_id: str,
    motivo: str | None = Query(default=None),
    busca: str | None = Query(default=None),
    limite: int = Query(default=LIMITE_PREVIA_INCONSISTENCIAS, ge=1, le=500),
) -> ConsultaInconsistenciasResponse:
    """Consulta e filtra todas as inconsistencias de um job por motivo e/ou termo de busca."""
    try:
        total_geral, total_filtrado, itens = consultar_inconsistencias_job(
            job_id, motivo=motivo, busca=busca, limite=limite
        )
    except JobNaoEncontradoError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return ConsultaInconsistenciasResponse(
        total_geral=total_geral,
        total_filtrado=total_filtrado,
        limite=limite,
        itens=itens,
    )


@router.get("/downloads/{job_id}/{tipo}")
def baixar_arquivo(job_id: str, tipo: str) -> Response:
    """Faz download de um dos 5 arquivos gerados ou do pacote ZIP consolidado."""
    if tipo == "todos_zip":
        try:
            zip_bytes, nome_zip = gerar_zip_job(job_id)
        except JobNaoEncontradoError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        return Response(
            content=zip_bytes,
            media_type=MEDIA_TYPES["todos_zip"],
            headers={"Content-Disposition": f'attachment; filename="{nome_zip}"'},
        )

    try:
        caminho, nome, media_type = obter_arquivo_job(job_id, tipo)
    except TipoArquivoInvalidoError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JobNaoEncontradoError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return FileResponse(path=caminho, filename=nome, media_type=media_type)
