import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  buscarInconsistencias,
  formatarNumero,
  formatarTamanho,
  processarPlanilhas,
  validarLayout,
} from './api'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('utilitarios de formatacao', () => {
  it('formata tamanhos de arquivo legiveis', () => {
    expect(formatarTamanho(512)).toBe('512 B')
    expect(formatarTamanho(1024 * 10)).toBe('10,0 KB')
    expect(formatarTamanho(1024 * 1024 * 4.5)).toBe('4,50 MB')
    expect(formatarTamanho(null)).toBe('')
  })

  it('formata numeros inteiros no padrao pt-BR', () => {
    expect(formatarNumero(33780)).toMatch(/33\.?780/)
  })
})

describe('cliente da API', () => {
  const arqMg = new File(['mg'], 'mg.xlsx', {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  })
  const arqErp = new File(['erp'], 'erp.xlsx', {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  })

  it('envia arquivo_mg e arquivo_erp para /api/validar-layout', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        sucesso: true,
        mensagem: 'Layout validado com sucesso.',
        possui_coluna_cest: false,
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const resp = await validarLayout(arqMg, arqErp)

    expect(resp.sucesso).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/validar-layout')
    expect(options.method).toBe('POST')
    expect(options.body.get('arquivo_mg')).toBe(arqMg)
    expect(options.body.get('arquivo_erp')).toBe(arqErp)
  })

  it('propaga listas mg e erp em erro HTTP 422', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          detail: {
            mensagem: 'Cabeçalho inválido.',
            mg: ['ICMS - SAIDA > cBenef'],
            erp: ['E_CEST'],
          },
        }),
      }),
    )

    await expect(processarPlanilhas(arqMg, arqErp)).rejects.toMatchObject({
      name: 'ApiError',
      status: 422,
      message: 'Cabeçalho inválido.',
      faltantesMg: ['ICMS - SAIDA > cBenef'],
      faltantesErp: ['E_CEST'],
    })
  })

  it('trata resposta nao-JSON (ex.: 502) e erro de rede sem quebrar', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        json: async () => {
          throw new SyntaxError('invalid json')
        },
      }),
    )

    await expect(processarPlanilhas(arqMg, arqErp)).rejects.toBeInstanceOf(ApiError)

    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(processarPlanilhas(arqMg, arqErp)).rejects.toMatchObject({
      status: 0,
    })
  })

  it('consulta inconsistencias filtradas em /api/jobs/{job_id}/inconsistencias', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        total_geral: 8739,
        total_filtrado: 253,
        limite: 200,
        itens: [{ EAN: '7890000000011', PRODUTO: '2002', MOTIVO: 'Mais de uma tributação para o mesmo produto' }],
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const resp = await buscarInconsistencias('a'.repeat(32), {
      motivo: 'Mais de uma tributação para o mesmo produto',
      busca: '2002',
    })

    expect(resp.total_filtrado).toBe(253)
    const [url, options] = fetchMock.mock.calls[0]
    expect(options.method).toBe('GET')
    expect(url).toContain(`/api/jobs/${'a'.repeat(32)}/inconsistencias?`)
    expect(url).toContain('busca=2002')
  })
})
