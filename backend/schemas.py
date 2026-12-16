"""Schemas Pydantic para contratos de entrada e saida da API FastAPI."""

from typing import Any
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    versao: str


class ValidacaoLayoutResponse(BaseModel):
    sucesso: bool
    mensagem: str
    possui_coluna_cest: bool


class ResumoProcessamentoResponse(BaseModel):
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


class MotivoContagem(BaseModel):
    motivo: str
    quantidade: int


class ArquivoDownloadInfo(BaseModel):
    tipo: str
    rotulo: str
    nome: str
    tamanho_bytes: int | None = None
    url: str


class ProcessamentoResponse(BaseModel):
    sucesso: bool
    job_id: str
    expira_em_minutos: int
    resumo: ResumoProcessamentoResponse
    resumo_motivos_inconsistencia: list[MotivoContagem]
    total_previa_inconsistencias: int
    previa_inconsistencias: list[dict[str, Any]]
    arquivos: list[ArquivoDownloadInfo]


class ConsultaInconsistenciasResponse(BaseModel):
    total_geral: int
    total_filtrado: int
    limite: int
    itens: list[dict[str, Any]]
