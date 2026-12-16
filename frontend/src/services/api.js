const API_BASE = (import.meta.env?.VITE_API_BASE_URL || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(mensagem, { status = 0, detail = null, faltantesMg = [], faltantesErp = [] } = {}) {
    super(mensagem)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.faltantesMg = faltantesMg
    this.faltantesErp = faltantesErp
  }
}

async function enviarPlanilhas(endpoint, arquivoMg, arquivoErp) {
  const formData = new FormData()
  formData.append('arquivo_mg', arquivoMg)
  formData.append('arquivo_erp', arquivoErp)

  let response
  try {
    response = await fetch(`${API_BASE}${endpoint}`, {
      method: 'POST',
      body: formData,
    })
  } catch {
    throw new ApiError(
      'Não foi possível conectar ao servidor da API. Verifique se o backend está em execução.',
      { status: 0 },
    )
  }

  let body = null
  try {
    body = await response.json()
  } catch {
    body = null
  }

  if (!response.ok) {
    const detail = body?.detail
    if (response.status === 422 && detail && typeof detail === 'object') {
      throw new ApiError(detail.mensagem || 'Cabeçalho inválido em uma ou mais planilhas.', {
        status: 422,
        detail,
        faltantesMg: Array.isArray(detail.mg) ? detail.mg : [],
        faltantesErp: Array.isArray(detail.erp) ? detail.erp : [],
      })
    }

    const mensagem =
      typeof detail === 'string'
        ? detail
        : `Erro na requisição (HTTP ${response.status}).`

    throw new ApiError(mensagem, {
      status: response.status,
      detail,
    })
  }

  return body
}

export function validarLayout(arquivoMg, arquivoErp) {
  return enviarPlanilhas('/api/validar-layout', arquivoMg, arquivoErp)
}

export function processarPlanilhas(arquivoMg, arquivoErp) {
  return enviarPlanilhas('/api/processar', arquivoMg, arquivoErp)
}

export function montarUrlDownload(urlRelativa) {
  return `${API_BASE}${urlRelativa}`
}

export function formatarTamanho(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(Number(bytes))) {
    return ''
  }
  const valor = Number(bytes)
  if (valor < 1024) return `${valor} B`
  if (valor < 1024 * 1024) return `${(valor / 1024).toFixed(1).replace('.', ',')} KB`
  return `${(valor / (1024 * 1024)).toFixed(2).replace('.', ',')} MB`
}

export function formatarNumero(valor) {
  return Number(valor ?? 0).toLocaleString('pt-BR')
}
