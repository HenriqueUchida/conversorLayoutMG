"""Testes de integracao da API FastAPI usando TestClient."""

from io import BytesIO
import json
from pathlib import Path
import time
import zipfile
from fastapi.testclient import TestClient
import pandas as pd
import pytest

from app import app
from tests.test_leitura import _criar_xlsx_erp, _criar_xlsx_mg

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("TEMP_JOBS_DIR", str(tmp_path))
    monkeypatch.setenv("JOB_TTL_MINUTES", "60")
    return TestClient(app)


def test_healthcheck(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "versao": "3.0.0"}


def test_validar_layout_valido_sem_e_com_cest(client: TestClient):
    erp_bytes = _criar_xlsx_erp()

    resp_sem = client.post(
        "/api/validar-layout",
        files={
            "arquivo_mg": ("mg.xlsx", _criar_xlsx_mg(incluir_cest=False), MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", erp_bytes, MIME_XLSX),
        },
    )
    assert resp_sem.status_code == 200
    body_sem = resp_sem.json()
    assert body_sem["sucesso"] is True
    assert body_sem["possui_coluna_cest"] is False

    resp_com = client.post(
        "/api/validar-layout",
        files={
            "arquivo_mg": ("mg_cest.xlsx", _criar_xlsx_mg(incluir_cest=True), MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", erp_bytes, MIME_XLSX),
        },
    )
    assert resp_com.status_code == 200
    assert resp_com.json()["possui_coluna_cest"] is True


def test_validar_layout_com_colunas_faltantes_retorna_422(client: TestClient):
    mg_invalida = _criar_xlsx_mg(remover_chaves={("ICMS - SAÍDA", "cBenef")})
    erp_invalida = _criar_xlsx_erp(remover_colunas={"E_CEST", "PRODUTO"})

    resp = client.post(
        "/api/validar-layout",
        files={
            "arquivo_mg": ("mg.xlsx", mg_invalida, MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", erp_invalida, MIME_XLSX),
        },
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert "ICMS - SAIDA > cBenef" in detail["mg"]
    assert "E_CEST" in detail["erp"]
    assert "PRODUTO" in detail["erp"]


def test_validar_layout_arquivo_corrompido_ou_vazio_retorna_400(client: TestClient):
    erp_bytes = _criar_xlsx_erp()

    resp_vazio = client.post(
        "/api/validar-layout",
        files={
            "arquivo_mg": ("vazio.xlsx", b"", MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", erp_bytes, MIME_XLSX),
        },
    )
    assert resp_vazio.status_code == 400

    resp_lixo = client.post(
        "/api/validar-layout",
        files={
            "arquivo_mg": ("lixo.xlsx", b"nao e excel", MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", erp_bytes, MIME_XLSX),
        },
    )
    assert resp_lixo.status_code == 400


def test_processar_fluxo_completo_e_downloads_incluindo_zip(client: TestClient):
    # 4 linhas no ERP: 1 valido, 2 do mesmo PRODUTO em conflito, 1 nao alterado
    linhas_erp = [
        {
            "PRODUTO_ATIVO": "S",
            "PRODUTO": "1001",
            "EAN": "07891024146606",
            "PR_NOME": "PRODUTO VALIDO",
            "EI_CST": "70",
            "EI_ALQ": 18,
            "EI_RBC": 33.33,
            "MVA_PAUTA": 0,
            "MVA": 0,
            "SNC_CST": "60",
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
            "IPI_VALOR": 0,
            "E_CEST": "0100200",
            "S_CEST": "1705100",
            "SNC_CBENEF": "SP020030",
            "CODIGO_DESTINO": "00",
            "EAN2": "7891024146606",
        },
        {
            "PRODUTO_ATIVO": "S",
            "PRODUTO": "2002",
            "EAN": "07890000000011",
            "PR_NOME": "PRODUTO CONFLITO UN",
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
            "IPI_VALOR": 0,
            "CODIGO_DESTINO": "00",
            "EAN2": "7890000000011",
        },
        {
            "PRODUTO_ATIVO": "S",
            "PRODUTO": "2002",
            "EAN": "07890000000012",
            "PR_NOME": "PRODUTO CONFLITO CX",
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
            "IPI_VALOR": 0,
            "CODIGO_DESTINO": "00",
            "EAN2": "7890000000012",
        },
        {
            "PRODUTO_ATIVO": "S",
            "PRODUTO": "3003",
            "EAN": "07899999999999",
            "PR_NOME": "NAO ATUALIZADO",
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
            "IPI_VALOR": 0,
            "CODIGO_DESTINO": "00",
            "EAN2": "7899999999999",
        },
    ]

    # 5 linhas na MG (layout sem CEST, com IBS/CBS):
    # 1 valido CST 00, 1 CST 90 (pre-merge), 2 conflito PRODUTO 2002, 1 ausente no ERP
    linhas_mg = [
        [7891024146606, "PRODUTO VALIDO", "34025000", 1012100, 0, 0, 18, 0, 0, "-", 1.65, 1, 7.6, 1, 0, None, 0, "Trib", 1, "Desc"],
        [7890000000090, "PRODUTO CST 90", "34025000", 34025000, 0, 0, 4.5, 0, 90, "SP040200", 1.65, 1, 7.6, 1, 0, None, 0, "Trib", 1, "Desc"],
        [7890000000011, "CONFLITO UN", "34025000", 34025000, 0, 0, 18, 0, 0, "-", 1.65, 1, 7.6, 1, 0, None, 0, "Trib", 1, "Desc"],
        [7890000000012, "CONFLITO CX", "34025000", 34025000, 0, 0, 12, 0, 0, "-", 1.65, 1, 7.6, 1, 0, None, 0, "Trib", 1, "Desc"],
        [7890000000777, "FORA DO ERP", "34025000", 34025000, 0, 0, 18, 0, 0, "-", 1.65, 1, 7.6, 1, 0, None, 0, "Trib", 1, "Desc"],
    ]

    resp = client.post(
        "/api/processar",
        files={
            "arquivo_mg": ("mg.xlsx", _criar_xlsx_mg(incluir_cest=False, linhas_dados=linhas_mg), MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", _criar_xlsx_erp(linhas_dados=linhas_erp), MIME_XLSX),
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["sucesso"] is True
    assert len(body["job_id"]) == 32

    resumo = body["resumo"]
    assert resumo["total_erp"] == 4
    assert resumo["ativos_erp"] == 4
    assert resumo["inativos_erp"] == 0
    assert resumo["total_mg"] == 5
    assert resumo["total_atualizados"] == 1
    assert resumo["total_nao_alterados"] == 3
    assert resumo["ativos_nao_alterados"] == 3
    assert resumo["total_inconsistencias"] == 4
    assert resumo["inconsistencias_pre_merge"] == 1
    assert resumo["nao_encontrados_erp"] == 1
    assert resumo["conflitos_produto_codigos"] == 1
    assert resumo["conflitos_produto_linhas"] == 2
    assert resumo["possui_coluna_cest"] is False

    assert body["total_previa_inconsistencias"] == 4
    assert len(body["previa_inconsistencias"]) == 4
    motivos_map = {m["motivo"]: m["quantidade"] for m in body["resumo_motivos_inconsistencia"]}
    assert motivos_map["Mais de uma tributação para o mesmo produto"] == 2
    assert motivos_map["CST ICMS 90 não permitido"] == 1
    assert motivos_map["EAN não encontrado na planilha do ERP"] == 1

    # Consulta filtrada server-side de inconsistencias por motivo e busca
    job_id = body["job_id"]
    resp_filtro_motivo = client.get(
        f"/api/jobs/{job_id}/inconsistencias",
        params={"motivo": "Mais de uma tributação para o mesmo produto"},
    )
    assert resp_filtro_motivo.status_code == 200
    dados_filtro = resp_filtro_motivo.json()
    assert dados_filtro["total_geral"] == 4
    assert dados_filtro["total_filtrado"] == 2
    assert all(item["PRODUTO"] == "2002" for item in dados_filtro["itens"])

    resp_busca = client.get(
        f"/api/jobs/{job_id}/inconsistencias",
        params={"busca": "7890000000090"},
    )
    assert resp_busca.status_code == 200
    assert resp_busca.json()["total_filtrado"] == 1
    assert resp_busca.json()["itens"][0]["MOTIVO"] == "CST ICMS 90 não permitido"

    # Verifica todos os 6 downloads (5 individuais + todos_zip)
    arquivos = {item["tipo"]: item for item in body["arquivos"]}
    assert set(arquivos.keys()) == {
        "cadastro_atualizado_csv",
        "cadastro_atualizado_xlsx",
        "serao_alterados_xlsx",
        "nao_alterados_xlsx",
        "inconsistencias_xlsx",
        "todos_zip",
    }

    # Download do CSV final
    resp_csv = client.get(arquivos["cadastro_atualizado_csv"]["url"])
    assert resp_csv.status_code == 200
    assert not resp_csv.content.startswith(b"\xef\xbb\xbf")
    csv_texto = resp_csv.content.decode("utf-8")
    cabecalho_csv = csv_texto.splitlines()[0].split(";")
    assert "PRODUTO" not in cabecalho_csv
    assert "EAN2" not in cabecalho_csv
    assert "07891024146606" in csv_texto
    assert "01012100" in csv_texto

    # Download de um XLSX individual
    resp_xlsx = client.get(arquivos["inconsistencias_xlsx"]["url"])
    assert resp_xlsx.status_code == 200
    df_inc = pd.read_excel(BytesIO(resp_xlsx.content), engine="calamine", dtype=str)
    assert len(df_inc) == 4

    # Download do pacote ZIP com todos os 5 arquivos
    resp_zip = client.get(arquivos["todos_zip"]["url"])
    assert resp_zip.status_code == 200
    with zipfile.ZipFile(BytesIO(resp_zip.content)) as zf:
        nomes_no_zip = set(zf.namelist())
        assert len(nomes_no_zip) == 5
        for tipo, info in arquivos.items():
            if tipo != "todos_zip":
                assert info["nome"] in nomes_no_zip


def test_processar_layout_invalido_retorna_422_sem_criar_job(
    client: TestClient, tmp_path: Path
):
    mg_invalida = _criar_xlsx_mg(remover_chaves={("PIS - SAÍDA", "CST")})
    erp_invalida = _criar_xlsx_erp(remover_colunas={"S_CEST"})

    resp = client.post(
        "/api/processar",
        files={
            "arquivo_mg": ("mg.xlsx", mg_invalida, MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", erp_invalida, MIME_XLSX),
        },
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert "PIS - SAIDA > CST" in detail["mg"]
    assert "S_CEST" in detail["erp"]
    assert list(tmp_path.iterdir()) == []


def test_download_inexistente_tipo_invalido_e_job_expirado(
    client: TestClient, tmp_path: Path
):
    # Job inexistente (formato valido) -> 404
    resp_404 = client.get(f"/api/downloads/{'a' * 32}/cadastro_atualizado_csv")
    assert resp_404.status_code == 404

    # Job invalido / tentativa de path traversal -> 404
    resp_trav = client.get("/api/downloads/job-invalido/cadastro_atualizado_csv")
    assert resp_trav.status_code == 404

    # Cria job valido para testar tipo invalido e expiracao TTL
    resp_proc = client.post(
        "/api/processar",
        files={
            "arquivo_mg": ("mg.xlsx", _criar_xlsx_mg(), MIME_XLSX),
            "arquivo_erp": ("erp.xlsx", _criar_xlsx_erp(), MIME_XLSX),
        },
    )
    assert resp_proc.status_code == 200
    job_id = resp_proc.json()["job_id"]

    # Tipo de arquivo fora da whitelist -> 400
    resp_tipo = client.get(f"/api/downloads/{job_id}/arquivo_proibido")
    assert resp_tipo.status_code == 400

    # Simula expiracao do TTL alterando o timestamp nos metadados
    meta_path = tmp_path / job_id / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["criado_em"] = time.time() - 7200  # 2 horas atras (TTL = 60 min)
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    resp_expirado = client.get(f"/api/downloads/{job_id}/cadastro_atualizado_csv")
    assert resp_expirado.status_code == 404
    assert not (tmp_path / job_id).exists()
