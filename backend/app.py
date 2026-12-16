"""Ponto de entrada da API FastAPI do ConversorLayoutMG v3."""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.processar import router as processar_router
from routes.validaCabecalho import router as validar_router
from schemas import HealthResponse

API_VERSION = "3.0.0"

_ORIGENS_PADRAO = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
)


def _obter_origens_cors() -> list[str]:
    env_origens = os.getenv("CORS_ORIGINS")
    if not env_origens:
        return list(_ORIGENS_PADRAO)
    return [o.strip() for o in env_origens.split(",") if o.strip()]


app = FastAPI(
    title="ConversorLayoutMG API",
    version=API_VERSION,
    description="API para validacao fiscal e conversao de planilhas da contabilidade para o layout do ERP.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_obter_origens_cors(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse, tags=["Sistema"])
def healthcheck() -> HealthResponse:
    return HealthResponse(status="ok", versao=API_VERSION)


app.include_router(validar_router, prefix="/api", tags=["Validação"])
app.include_router(processar_router, prefix="/api", tags=["Processamento"])
