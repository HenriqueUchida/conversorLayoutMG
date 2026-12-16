"""Exportacao dos arquivos finais em CSV (layout ERP) e XLSX (via xlsxwriter)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from io import BytesIO
from pathlib import Path
import pandas as pd

from services.merge import ResultadoProcessamento

_OPCOES_XLSXWRITER = {
    "strings_to_numbers": False,
    "strings_to_urls": False,
    "strings_to_formulas": False,
}


def dataframe_para_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serializa DataFrame em CSV separado por ';' com decimal '.' e UTF-8 sem BOM."""
    return df.to_csv(sep=";", decimal=".", index=False).encode("utf-8")


def dataframe_para_xlsx_bytes(df: pd.DataFrame, nome_aba: str = "Dados") -> bytes:
    """Serializa DataFrame em XLSX usando xlsxwriter preservando zeros a esquerda."""
    buffer = BytesIO()
    with pd.ExcelWriter(
        buffer,
        engine="xlsxwriter",
        engine_kwargs={"options": _OPCOES_XLSXWRITER},
    ) as writer:
        df.to_excel(writer, sheet_name=nome_aba[:31], index=False)
    return buffer.getvalue()


def salvar_csv(df: pd.DataFrame, caminho: Path) -> Path:
    """Grava DataFrame em arquivo CSV no disco."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(dataframe_para_csv_bytes(df))
    return caminho


def salvar_xlsx(df: pd.DataFrame, caminho: Path, nome_aba: str = "Dados") -> Path:
    """Grava DataFrame em arquivo XLSX no disco usando xlsxwriter."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(
        caminho,
        engine="xlsxwriter",
        engine_kwargs={"options": _OPCOES_XLSXWRITER},
    ) as writer:
        df.to_excel(writer, sheet_name=nome_aba[:31], index=False)
    return caminho


def exportar_resultado_para_diretorio(
    resultado: ResultadoProcessamento,
    diretorio: Path,
    sufixo_data: str | None = None,
) -> dict[str, Path]:
    """Exporta os 5 arquivos de saida (CSV + 4 XLSX) em paralelo para o diretorio informado."""
    diretorio.mkdir(parents=True, exist_ok=True)
    data_str = sufixo_data if sufixo_data is not None else datetime.now().strftime("%d%m%Y")
    sufixo = f"_{data_str}" if data_str else ""

    tarefas = {
        "cadastro_atualizado_csv": (
            salvar_csv,
            (resultado.df_atualizados, diretorio / f"cadastro_atualizado{sufixo}.csv"),
        ),
        "cadastro_atualizado_xlsx": (
            salvar_xlsx,
            (
                resultado.df_atualizados,
                diretorio / f"cadastro_atualizado{sufixo}.xlsx",
                "Cadastro Atualizado",
            ),
        ),
        "serao_alterados_xlsx": (
            salvar_xlsx,
            (
                resultado.df_serao_alterados,
                diretorio / f"serao_alterados{sufixo}.xlsx",
                "Antes x Depois",
            ),
        ),
        "nao_alterados_xlsx": (
            salvar_xlsx,
            (
                resultado.df_nao_alterados,
                diretorio / f"nao_alterados{sufixo}.xlsx",
                "Nao Atualizados",
            ),
        ),
        "inconsistencias_xlsx": (
            salvar_xlsx,
            (
                resultado.df_inconsistencias,
                diretorio / f"inconsistencias{sufixo}.xlsx",
                "Inconsistencias",
            ),
        ),
    }

    caminhos: dict[str, Path] = {}
    with ThreadPoolExecutor(max_workers=5) as executor:
        futuros = {
            chave: executor.submit(func, *args)
            for chave, (func, args) in tarefas.items()
        }
        for chave, futuro in futuros.items():
            caminhos[chave] = futuro.result()

    return caminhos
