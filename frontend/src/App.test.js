import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App.vue'
import UploadCard from './components/UploadCard.vue'

afterEach(() => {
  vi.restoreAllMocks()
})

function selecionarArquivos(wrapper) {
  const arqMg = new File(['mg'], 'contabilidade.xlsx')
  const arqErp = new File(['erp'], 'erp.xlsx')
  const cards = wrapper.findAllComponents(UploadCard)
  cards[0].vm.$emit('update:arquivo', arqMg)
  cards[1].vm.$emit('update:arquivo', arqErp)
}

describe('App.vue', () => {
  it('mantem botoes desabilitados ate que os dois arquivos sejam selecionados', async () => {
    const wrapper = mount(App)

    expect(wrapper.get('[data-testid="btn-processar"]').attributes('disabled')).toBeDefined()
    expect(wrapper.get('[data-testid="btn-validar"]').attributes('disabled')).toBeDefined()

    selecionarArquivos(wrapper)
    await wrapper.vm.$nextTick()

    expect(wrapper.get('[data-testid="btn-processar"]').attributes('disabled')).toBeUndefined()
    expect(wrapper.get('[data-testid="btn-validar"]').attributes('disabled')).toBeUndefined()
  })

  it('exibe painel detalhado de colunas faltantes quando a API retorna 422', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          detail: {
            mensagem: 'Cabeçalho inválido em uma ou mais planilhas.',
            mg: ['ICMS - SAIDA > cBenef'],
            erp: ['S_CEST'],
          },
        }),
      }),
    )

    const wrapper = mount(App)
    selecionarArquivos(wrapper)
    await wrapper.vm.$nextTick()

    await wrapper.get('[data-testid="btn-validar"]').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Cabeçalho inválido em uma ou mais planilhas.')
    expect(wrapper.text()).toContain('ICMS - SAIDA > cBenef')
    expect(wrapper.text()).toContain('S_CEST')
  })

  it('processa planilhas, exibe resumo, downloads e filtra inconsistencias via API do job', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url) => {
      if (String(url).startsWith('/api/processar')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            sucesso: true,
            job_id: 'a'.repeat(32),
            expira_em_minutos: 60,
            resumo: {
              total_erp: 100,
              ativos_erp: 40,
              inativos_erp: 60,
              total_mg: 50,
              total_mg_validos_pre_merge: 48,
              total_atualizados: 46,
              ativos_atualizados: 30,
              inativos_atualizados: 16,
              total_nao_alterados: 54,
              ativos_nao_alterados: 20,
              total_inconsistencias: 2,
              inconsistencias_pre_merge: 2,
              nao_encontrados_erp: 0,
              conflitos_produto_linhas: 0,
              conflitos_produto_codigos: 0,
              possui_coluna_cest: false,
            },
            resumo_motivos_inconsistencia: [
              { motivo: 'CST 60 exige CEST preenchido', quantidade: 1 },
              { motivo: 'CST ICMS 90 não permitido', quantidade: 1 },
            ],
            total_previa_inconsistencias: 2,
            previa_inconsistencias: [
              {
                EAN: '7890000000060',
                DESCRICAO: 'PRODUTO ST',
                PRODUTO: '1001',
                NCM_VALIDADO: '22021000',
                CST_ICMS: '60',
                ALIQUOTA_ICMS: '18',
                REDUCAO_ICMS: '0',
                CST_PIS: '06',
                CST_COFINS: '06',
                MOTIVO: 'CST 60 exige CEST preenchido',
              },
              {
                EAN: '7890000000090',
                DESCRICAO: 'PRODUTO CST90',
                PRODUTO: '1002',
                NCM_VALIDADO: '34025000',
                CST_ICMS: '90',
                ALIQUOTA_ICMS: '4.5',
                REDUCAO_ICMS: '0',
                CST_PIS: '01',
                CST_COFINS: '01',
                MOTIVO: 'CST ICMS 90 não permitido',
              },
            ],
            arquivos: [
              {
                tipo: 'cadastro_atualizado_csv',
                rotulo: 'Cadastro Atualizado (.csv)',
                nome: 'cadastro_atualizado_15122026.csv',
                tamanho_bytes: 1024,
                url: '/api/downloads/' + 'a'.repeat(32) + '/cadastro_atualizado_csv',
              },
              {
                tipo: 'inconsistencias_xlsx',
                rotulo: 'Inconsistências para Contabilidade (.xlsx)',
                nome: 'inconsistencias_15122026.xlsx',
                tamanho_bytes: 2048,
                url: '/api/downloads/' + 'a'.repeat(32) + '/inconsistencias_xlsx',
              },
              {
                tipo: 'todos_zip',
                rotulo: 'Todos os Arquivos (.zip)',
                nome: 'conversor_layout_mg_15122026.zip',
                tamanho_bytes: null,
                url: '/api/downloads/' + 'a'.repeat(32) + '/todos_zip',
              },
            ],
          }),
        }
      }

      return {
        ok: true,
        status: 200,
        json: async () => ({
          total_geral: 2,
          total_filtrado: 1,
          limite: 200,
          itens: [
            {
              EAN: '7890000000090',
              DESCRICAO: 'PRODUTO CST90',
              PRODUTO: '1002',
              NCM_VALIDADO: '34025000',
              CST_ICMS: '90',
              ALIQUOTA_ICMS: '4.5',
              REDUCAO_ICMS: '0',
              CST_PIS: '01',
              CST_COFINS: '01',
              MOTIVO: 'CST ICMS 90 não permitido',
            },
          ],
        }),
      }
    })
    vi.stubGlobal('fetch', fetchMock)

    const wrapper = mount(App)
    selecionarArquivos(wrapper)
    await wrapper.vm.$nextTick()

    await wrapper.get('[data-testid="btn-processar"]').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('40 ativos · 60 inativos')
    expect(wrapper.text()).toContain('*contando as inconsistências')
    expect(wrapper.text()).toContain('Serão Atualizados')
    expect(wrapper.text()).toContain('Baixar todos (.zip)')
    expect(wrapper.text()).toContain('PRODUTO ST')
    expect(wrapper.text()).toContain('PRODUTO CST90')
    expect(wrapper.text()).toContain('sem a coluna')

    // Filtra clicando no chip de motivo CST 90 (consulta server-side)
    const chipCst90 = wrapper
      .findAll('button')
      .find((b) => b.text().includes('CST ICMS 90 não permitido'))
    expect(chipCst90).toBeDefined()
    await chipCst90.trigger('click')
    await flushPromises()

    const linhasTabela = wrapper.findAll('tbody tr')
    expect(linhasTabela).toHaveLength(1)
    expect(linhasTabela[0].text()).toContain('PRODUTO CST90')
    expect(linhasTabela[0].text()).toContain('1002')
  })
})
