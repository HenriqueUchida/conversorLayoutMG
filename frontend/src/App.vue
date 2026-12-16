<script setup>
import { computed, ref } from 'vue'
import DownloadsPanel from './components/DownloadsPanel.vue'
import InconsistenciasTable from './components/InconsistenciasTable.vue'
import ResumoCards from './components/ResumoCards.vue'
import UploadCard from './components/UploadCard.vue'
import { ApiError, processarPlanilhas, validarLayout } from './services/api'

const arquivoMg = ref(null)
const arquivoErp = ref(null)

const validando = ref(false)
const processando = ref(false)
const mostrarRegras = ref(false)

const validacaoOk = ref(null)
const erroGeral = ref('')
const erroLayout = ref(null)
const resultado = ref(null)

const ocupado = computed(() => validando.value || processando.value)
const podeEnviar = computed(() => Boolean(arquivoMg.value && arquivoErp.value) && !ocupado.value)

const arquivoInconsistencias = computed(() =>
  resultado.value?.arquivos?.find((a) => a.tipo === 'inconsistencias_xlsx') || null,
)

function limparFeedback() {
  validacaoOk.value = null
  erroGeral.value = ''
  erroLayout.value = null
}

function aoTrocarArquivoMg(file) {
  arquivoMg.value = file
  limparFeedback()
}

function aoTrocarArquivoErp(file) {
  arquivoErp.value = file
  limparFeedback()
}

function tratarErroApi(erro) {
  if (erro instanceof ApiError && erro.status === 422) {
    erroLayout.value = {
      mensagem: erro.message,
      mg: erro.faltantesMg,
      erp: erro.faltantesErp,
    }
    return
  }
  erroGeral.value = erro?.message || 'Ocorreu um erro inesperado ao comunicar com a API.'
}

async function executarValidacaoLayout() {
  if (!podeEnviar.value) return
  limparFeedback()
  validando.value = true

  try {
    validacaoOk.value = await validarLayout(arquivoMg.value, arquivoErp.value)
  } catch (erro) {
    tratarErroApi(erro)
  } finally {
    validando.value = false
  }
}

async function executarProcessamento() {
  if (!podeEnviar.value) return
  limparFeedback()
  resultado.value = null
  processando.value = true

  try {
    resultado.value = await processarPlanilhas(arquivoMg.value, arquivoErp.value)
  } catch (erro) {
    tratarErroApi(erro)
  } finally {
    processando.value = false
  }
}

function reiniciar() {
  arquivoMg.value = null
  arquivoErp.value = null
  resultado.value = null
  limparFeedback()
}
</script>

<template>
  <div class="min-h-screen bg-slate-100">
    <header class="border-b border-slate-800 bg-slate-900 text-white shadow-sm">
      <div class="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div>
          <div class="flex items-center gap-2.5">
            <h1 class="text-xl font-bold tracking-tight text-white">Conversor Layout MG</h1>
            <span class="rounded-full bg-indigo-500/25 px-2.5 py-0.5 text-xs font-bold text-indigo-200 ring-1 ring-indigo-400/40">
              v3.0
            </span>
          </div>
          <p class="mt-0.5 text-sm text-slate-300">
            Validação fiscal e conversão automática da planilha da contabilidade para o layout do ERP.
          </p>
        </div>

        <button
          type="button"
          class="inline-flex items-center justify-center rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-semibold text-slate-100 transition-colors hover:bg-slate-700"
          @click="mostrarRegras = !mostrarRegras"
        >
          {{ mostrarRegras ? 'Ocultar regras aplicadas' : 'Ver regras aplicadas' }}
        </button>
      </div>
    </header>

    <main class="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <section
        v-if="mostrarRegras"
        class="rounded-2xl border border-indigo-300 bg-indigo-50 p-5 text-sm text-slate-800 shadow-sm"
      >
        <h2 class="text-sm font-bold text-indigo-950">Resumo das regras fiscais aplicadas</h2>
        <ul class="mt-2.5 grid grid-cols-1 gap-2 md:grid-cols-2">
          <li>• <strong>Cabeçalho original MG</strong>: lido direto em 3 linhas, ignorando IBS/CBS.</li>
          <li>• <strong>NCM</strong>: 8 dígitos obrigatórios (7 dígitos recebem zero à esquerda).</li>
          <li>• <strong>ICMS</strong>: CST 00, 20, 40 e 60 (com CEST); CST 90 ou nulo = inconsistência; IVA &quot;Pauta&quot; = 0.</li>
          <li>• <strong>PIS/COFINS</strong>: CSTs iguais; CST 01 (1,65% / 7,6%) e CST 04/06 (zerados).</li>
          <li>• <strong>Entradas × Saídas</strong>: entradas herdadas do ERP; saídas (inclusive S_CEST e SNC_CBENEF) sobrescritas pela MG.</li>
          <li>• <strong>Código interno</strong>: múltiplos EANs do mesmo produto com tributação divergente vão para inconsistências.</li>
        </ul>
      </section>

      <section class="grid grid-cols-1 gap-5 md:grid-cols-2">
        <UploadCard
          id="input-mg"
          titulo="1. Planilha da Contabilidade (MG)"
          subtitulo="Envie o arquivo original em 3 linhas de cabeçalho (sem precisar editar manualmente)."
          :arquivo="arquivoMg"
          :disabled="ocupado"
          @update:arquivo="aoTrocarArquivoMg"
        />

        <UploadCard
          id="input-erp"
          titulo="2. Planilha do ERP"
          subtitulo="Exportação atual do cadastro fiscal do ERP contendo EAN, PRODUTO, E_CEST e S_CEST."
          :arquivo="arquivoErp"
          :disabled="ocupado"
          @update:arquivo="aoTrocarArquivoErp"
        />
      </section>

      <section class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex flex-wrap items-center gap-3">
          <button
            type="button"
            data-testid="btn-processar"
            class="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-indigo-800 disabled:cursor-not-allowed disabled:bg-slate-400"
            :disabled="!podeEnviar"
            @click="executarProcessamento"
          >
            <svg
              v-if="processando"
              class="h-4 w-4 animate-spin"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
            </svg>
            {{ processando ? 'Processando planilhas...' : 'Processar planilhas' }}
          </button>

          <button
            type="button"
            data-testid="btn-validar"
            class="inline-flex items-center justify-center rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 shadow-xs transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            :disabled="!podeEnviar"
            @click="executarValidacaoLayout"
          >
            {{ validando ? 'Validando cabeçalhos...' : 'Validar cabeçalhos' }}
          </button>
        </div>

        <button
          v-if="arquivoMg || arquivoErp || resultado"
          type="button"
          class="text-sm font-semibold text-slate-600 hover:text-slate-900 hover:underline disabled:opacity-50"
          :disabled="ocupado"
          @click="reiniciar"
        >
          Limpar / Novo processamento
        </button>
      </section>

      <div
        v-if="processando"
        class="rounded-xl border border-indigo-300 border-l-4 border-l-indigo-600 bg-indigo-50 px-4 py-3 text-sm text-indigo-950 shadow-xs"
      >
        Validando regras fiscais, realizando cruzamento com o ERP e gerando os 5 arquivos de saída.
        Em planilhas grandes (40 mil a 80 mil linhas), esta etapa pode levar cerca de 30 segundos.
      </div>

      <div
        v-if="validacaoOk"
        class="rounded-xl border border-emerald-300 border-l-4 border-l-emerald-600 bg-emerald-50 px-4 py-3 text-sm text-emerald-950 shadow-xs"
      >
        <strong>Layout validado:</strong> {{ validacaoOk.mensagem }}
      </div>

      <div
        v-if="erroGeral"
        role="alert"
        class="rounded-xl border border-rose-300 border-l-4 border-l-rose-600 bg-rose-50 px-4 py-3 text-sm text-rose-950 shadow-xs"
      >
        <strong>Erro:</strong> {{ erroGeral }}
      </div>

      <section
        v-if="erroLayout"
        role="alert"
        class="rounded-2xl border border-rose-300 border-l-4 border-l-rose-600 bg-rose-50 p-5 text-sm text-rose-950 shadow-sm"
      >
        <h2 class="font-bold">{{ erroLayout.mensagem }}</h2>
        <div class="mt-3 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div v-if="erroLayout.mg.length > 0" class="rounded-xl border border-rose-200 bg-white p-3.5">
            <p class="font-bold text-rose-900">Colunas faltantes na Contabilidade (MG):</p>
            <ul class="mt-1.5 list-disc space-y-1 pl-5 text-xs font-medium text-rose-800">
              <li v-for="col in erroLayout.mg" :key="col">{{ col }}</li>
            </ul>
          </div>

          <div v-if="erroLayout.erp.length > 0" class="rounded-xl border border-rose-200 bg-white p-3.5">
            <p class="font-bold text-rose-900">Colunas faltantes no ERP:</p>
            <ul class="mt-1.5 list-disc space-y-1 pl-5 text-xs font-medium text-rose-800">
              <li v-for="col in erroLayout.erp" :key="col">{{ col }}</li>
            </ul>
          </div>
        </div>
      </section>

      <template v-if="resultado">
        <ResumoCards :resumo="resultado.resumo" />

        <DownloadsPanel
          :arquivos="resultado.arquivos"
          :expira-em-minutos="resultado.expira_em_minutos"
        />

        <InconsistenciasTable
          v-if="resultado.resumo.total_inconsistencias > 0"
          :job-id="resultado.job_id"
          :total-inconsistencias="resultado.resumo.total_inconsistencias"
          :resumo-motivos="resultado.resumo_motivos_inconsistencia"
          :previa-inconsistencias="resultado.previa_inconsistencias"
          :arquivo-inconsistencias="arquivoInconsistencias"
        />
      </template>
    </main>
  </div>
</template>
