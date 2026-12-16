"""Armazenamento temporario de arquivos gerados por job_id com expiracao automatica (TTL)."""

from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from typing import Any
from uuid import uuid4
import zipfile
import pandas as pd

from services.exportacao import exportar_resultado_para_diretorio
from services.merge import ResultadoProcessamento

_RE_JOB_ID = re.compile(r"^[0-9a-f]{32}$")
_ARQUIVO_METADADOS = "metadata.json"
_ARQUIVO_INDICE_INCONSISTENCIAS = "inconsistencias_index.json"

_CAMPOS_BUSCA_INCONSISTENCIAS = (
    "EAN",
    "DESCRICAO",
    "PRODUTO",
    "NCM_VALIDADO",
    "CST_ICMS",
    "MOTIVO",
)

ROTULOS_ARQUIVOS: dict[str, str] = {
    "cadastro_atualizado_csv": "Cadastro Atualizado (.csv)",
    "cadastro_atualizado_xlsx": "Cadastro Atualizado (.xlsx)",
    "serao_alterados_xlsx": "Comparativo Antes x Depois (.xlsx)",
    "nao_alterados_xlsx": "Produtos Não Atualizados (.xlsx)",
    "inconsistencias_xlsx": "Inconsistências para Contabilidade (.xlsx)",
    "todos_zip": "Todos os Arquivos (.zip)",
}

MEDIA_TYPES: dict[str, str] = {
    "cadastro_atualizado_csv": "text/csv; charset=utf-8",
    "cadastro_atualizado_xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "serao_alterados_xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "nao_alterados_xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "inconsistencias_xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "todos_zip": "application/zip",
}

TIPOS_ARQUIVOS_INDIVIDUAIS = tuple(k for k in ROTULOS_ARQUIVOS if k != "todos_zip")


class JobNaoEncontradoError(Exception):
    """Job inexistente, invalido ou expirado."""


class TipoArquivoInvalidoError(Exception):
    """Tipo de arquivo solicitado fora da lista permitida."""


@dataclass(frozen=True)
class JobSalvo:
    """Metadados de um job gravado em disco."""

    job_id: str
    sufixo_data: str
    expira_em_minutos: int
    caminhos: dict[str, Path]


def sanitizar_valor_json(valor: object) -> Any:
    """Converte pd.NA, NaN, inf e escalares NumPy em valores estritamente validos em JSON."""
    if valor is None:
        return None
    try:
        if pd.isna(valor):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(valor, "item"):
        valor = valor.item()
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    return valor


def serializar_dataframe_registros(df: pd.DataFrame, limite: int | None = None) -> list[dict[str, Any]]:
    """Serializa linhas de um DataFrame para lista de dicts estritamente compativeis com JSON."""
    if df.empty:
        return []
    alvo = df.head(limite) if limite is not None else df
    registros = alvo.to_dict(orient="records")
    return [
        {str(col): sanitizar_valor_json(val) for col, val in linha.items()}
        for linha in registros
    ]


def obter_diretorio_jobs() -> Path:
    """Retorna o diretorio base para jobs temporarios (configuravel via TEMP_JOBS_DIR)."""
    env_dir = os.getenv("TEMP_JOBS_DIR")
    if env_dir:
        return Path(env_dir)
    return Path(tempfile.gettempdir()) / "conversor_layout_mg_jobs"


def obter_ttl_minutos() -> int:
    """Retorna o tempo de expiracao dos jobs em minutos (configuravel via JOB_TTL_MINUTES)."""
    valor = os.getenv("JOB_TTL_MINUTES", "60")
    try:
        minutos = int(valor)
        return max(1, minutos)
    except ValueError:
        return 60


def _validar_job_id(job_id: str) -> None:
    if not _RE_JOB_ID.fullmatch(job_id):
        raise JobNaoEncontradoError("Identificador de processamento inválido.")


def _ler_metadados_job(pasta_job: Path) -> dict | None:
    meta_path = pasta_job / _ARQUIVO_METADADOS
    if not meta_path.is_file():
        return None
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _job_expirado(pasta_job: Path, ttl_segundos: float, agora: float) -> bool:
    meta = _ler_metadados_job(pasta_job)
    criado_em = (
        float(meta["criado_em"])
        if meta and isinstance(meta.get("criado_em"), (int, float))
        else pasta_job.stat().st_mtime
    )
    return (agora - criado_em) > ttl_segundos


def limpar_jobs_expirados(
    diretorio_base: Path | None = None,
    ttl_minutos: int | None = None,
    agora: float | None = None,
) -> int:
    """Remove diretorios de jobs expirados e retorna quantos foram limpos."""
    base = diretorio_base or obter_diretorio_jobs()
    if not base.exists():
        return 0

    ttl_seg = (ttl_minutos if ttl_minutos is not None else obter_ttl_minutos()) * 60.0
    ts_agora = agora if agora is not None else time.time()

    removidos = 0
    for item in base.iterdir():
        if not item.is_dir():
            continue
        if _job_expirado(item, ttl_seg, ts_agora):
            shutil.rmtree(item, ignore_errors=True)
            removidos += 1
    return removidos


def salvar_job_processamento(
    resultado: ResultadoProcessamento,
    *,
    diretorio_base: Path | None = None,
    ttl_minutos: int | None = None,
    sufixo_data: str | None = None,
) -> JobSalvo:
    """Exporta os 5 arquivos e o indice leve de inconsistencias para uma pasta job_id."""
    base = diretorio_base or obter_diretorio_jobs()
    ttl = ttl_minutos if ttl_minutos is not None else obter_ttl_minutos()
    limpar_jobs_expirados(base, ttl_minutos=ttl)

    job_id = uuid4().hex
    data_str = sufixo_data if sufixo_data is not None else datetime.now().strftime("%d%m%Y")
    pasta_job = base / job_id

    caminhos = exportar_resultado_para_diretorio(resultado, pasta_job, sufixo_data=data_str)

    # Salva indice JSON leve de todas as inconsistencias para filtros rapidos na tela
    registros_inc = serializar_dataframe_registros(resultado.df_inconsistencias)
    (pasta_job / _ARQUIVO_INDICE_INCONSISTENCIAS).write_text(
        json.dumps(registros_inc, ensure_ascii=False),
        encoding="utf-8",
    )

    metadados = {
        "job_id": job_id,
        "criado_em": time.time(),
        "sufixo_data": data_str,
        "arquivos": {tipo: caminho.name for tipo, caminho in caminhos.items()},
    }
    (pasta_job / _ARQUIVO_METADADOS).write_text(
        json.dumps(metadados, ensure_ascii=False),
        encoding="utf-8",
    )

    return JobSalvo(
        job_id=job_id,
        sufixo_data=data_str,
        expira_em_minutos=ttl,
        caminhos=caminhos,
    )


def _carregar_pasta_job_valida(
    job_id: str,
    *,
    diretorio_base: Path | None = None,
    ttl_minutos: int | None = None,
) -> tuple[Path, dict]:
    _validar_job_id(job_id)
    base = diretorio_base or obter_diretorio_jobs()
    ttl = ttl_minutos if ttl_minutos is not None else obter_ttl_minutos()

    pasta_job = base / job_id
    if not pasta_job.is_dir():
        raise JobNaoEncontradoError("Processamento não encontrado ou já expirado.")

    if _job_expirado(pasta_job, ttl * 60.0, time.time()):
        shutil.rmtree(pasta_job, ignore_errors=True)
        raise JobNaoEncontradoError("Os arquivos deste processamento expiraram. Processe novamente.")

    meta = _ler_metadados_job(pasta_job)
    if not meta or "arquivos" not in meta:
        raise JobNaoEncontradoError("Metadados do processamento indisponíveis.")

    return pasta_job, meta


def consultar_inconsistencias_job(
    job_id: str,
    *,
    motivo: str | None = None,
    busca: str | None = None,
    limite: int = 200,
    diretorio_base: Path | None = None,
    ttl_minutos: int | None = None,
) -> tuple[int, int, list[dict[str, Any]]]:
    """Filtra todas as inconsistencias de um job valido por motivo exato e/ou termo de busca."""
    pasta_job, _ = _carregar_pasta_job_valida(
        job_id, diretorio_base=diretorio_base, ttl_minutos=ttl_minutos
    )

    indice_path = pasta_job / _ARQUIVO_INDICE_INCONSISTENCIAS
    if not indice_path.is_file():
        return 0, 0, []

    todos: list[dict[str, Any]] = json.loads(indice_path.read_text(encoding="utf-8"))
    total_geral = len(todos)

    motivo_limpo = motivo.strip() if motivo else ""
    termo = busca.strip().lower() if busca else ""

    filtrados = todos
    if motivo_limpo:
        filtrados = [linha for linha in filtrados if linha.get("MOTIVO") == motivo_limpo]

    if termo:
        filtrados = [
            linha
            for linha in filtrados
            if any(
                linha.get(campo) is not None and termo in str(linha.get(campo)).lower()
                for campo in _CAMPOS_BUSCA_INCONSISTENCIAS
            )
        ]

    return total_geral, len(filtrados), filtrados[:limite]


def obter_arquivo_job(
    job_id: str,
    tipo_arquivo: str,
    *,
    diretorio_base: Path | None = None,
    ttl_minutos: int | None = None,
) -> tuple[Path, str, str]:
    """Resolve um arquivo individual de um job valido. Retorna (caminho, nome, media_type)."""
    if tipo_arquivo not in TIPOS_ARQUIVOS_INDIVIDUAIS:
        raise TipoArquivoInvalidoError(f"Tipo de arquivo inválido: {tipo_arquivo}")

    pasta_job, meta = _carregar_pasta_job_valida(
        job_id, diretorio_base=diretorio_base, ttl_minutos=ttl_minutos
    )

    nome_arquivo = meta["arquivos"].get(tipo_arquivo)
    if not nome_arquivo:
        raise JobNaoEncontradoError("Arquivo não encontrado neste processamento.")

    caminho = (pasta_job / nome_arquivo).resolve()
    if caminho.parent != pasta_job.resolve() or not caminho.is_file():
        raise JobNaoEncontradoError("Arquivo não encontrado no servidor.")

    return caminho, nome_arquivo, MEDIA_TYPES[tipo_arquivo]


def gerar_zip_job(
    job_id: str,
    *,
    diretorio_base: Path | None = None,
    ttl_minutos: int | None = None,
) -> tuple[bytes, str]:
    """Empacota todos os 5 arquivos de um job valido em um ZIP em memoria."""
    pasta_job, meta = _carregar_pasta_job_valida(
        job_id, diretorio_base=diretorio_base, ttl_minutos=ttl_minutos
    )

    sufixo_data = meta.get("sufixo_data") or datetime.now().strftime("%d%m%Y")
    nome_zip = f"conversor_layout_mg_{sufixo_data}.zip"

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, mode="w") as zf:
        for tipo in TIPOS_ARQUIVOS_INDIVIDUAIS:
            nome_arquivo = meta["arquivos"].get(tipo)
            if not nome_arquivo:
                continue
            caminho = (pasta_job / nome_arquivo).resolve()
            if caminho.parent != pasta_job.resolve() or not caminho.is_file():
                continue
            # XLSX ja e compactado (ZIP), entao ZIP_STORED evita custo desnecessario de CPU
            compressao = zipfile.ZIP_DEFLATED if caminho.suffix.lower() == ".csv" else zipfile.ZIP_STORED
            zf.write(caminho, arcname=nome_arquivo, compress_type=compressao)

    return buffer.getvalue(), nome_zip
