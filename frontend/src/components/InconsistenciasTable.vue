<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { buscarInconsistencias, formatarNumero, montarUrlDownload } from '../services/api'

const props = defineProps({
  jobId: { type: String, required: true },
  totalInconsistencias: { type: Number, required: true },
  resumoMotivos: { type: Array, default: () => [] },
  previaInconsistencias: { type: Array, default: () => [] },
  arquivoInconsistencias: { type: Object, default: null },
})

const busca = ref('')
const motivoSelecionado = ref('')
const carregandoFiltro = ref(false)
const erroFiltro = ref('')

const itensExibidos = ref([...props.previaInconsistencias])
const totalFiltrado = ref(props.totalInconsistencias)

let timerBusca = null
let sequenciaRequisicao = 0

const filtroAtivo = computed(() => Boolean(motivoSelecionado.value || busca.value.trim()))

watch(
  () => [props.jobId, props.previaInconsistencias, props.totalInconsistencias],
  () => {
    busca.value = ''
    motivoSelecionado.value = ''
    erroFiltro.value = ''
    itensExibidos.value = [...props.previaInconsistencias]
    totalFiltrado.value = props.totalInconsistencias
  },
)

async function consultarServidor() {
  const motivo = motivoSelecionado.value
  const termo = busca.value.trim()

  if (!motivo && !termo) {
    erroFiltro.value = ''
    carregandoFiltro.value = false
    itensExibidos.value = [...props.previaInconsistencias]
    totalFiltrado.value = props.totalInconsistencias
    return
  }

  const reqAtual = ++sequenciaRequisicao
  carregandoFiltro.value = true
  erroFiltro.value = ''

  try {
    const resp = await buscarInconsistencias(props.jobId, {
      motivo,
      busca: termo,
      limite: 200,
    })
    if (reqAtual !== sequenciaRequisicao) return
    itensExibidos.value = resp.itens
    totalFiltrado.value = resp.total_filtrado
  } catch (erro) {
    if (reqAtual !== sequenciaRequisicao) return
    erroFiltro.value = erro?.message || 'Erro ao filtrar inconsistências.'
  } finally {
    if (reqAtual === sequenciaRequisicao) {
      carregandoFiltro.value = false
    }
  }
}

function alternarMotivo(motivo) {
  motivoSelecionado.value = motivoSelecionado.value === motivo ? '' : motivo
  if (timerBusca) {
    clearTimeout(timerBusca)
    timerBusca = null
  }
  consultarServidor()
}

function limparFiltros() {
  busca.value = ''
  motivoSelecionado.value = ''
  if (timerBusca) {
    clearTimeout(timerBusca)
    timerBusca = null
  }
  consultarServidor()
}

watch(busca, () => {
  if (timerBusca) clearTimeout(timerBusca)
  timerBusca = setTimeout(() => {
    consultarServidor()
  }, 250)
})

onBeforeUnmount(() => {
  if (timerBusca) clearTimeout(timerBusca)
})
</script>

<template>
  <section class="rounded-2xl border border-slate-300 bg-white p-5 shadow-sm">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 class="text-lg font-bold text-slate-900">
          Inconsistências encontradas ({{ formatarNumero(totalInconsistencias) }})
        </h2>
        <p class="text-sm text-slate-600">
          Registros separados para devolução e correção pela contabilidade.
        </p>
      </div>

      <a
        v-if="arquivoInconsistencias"
        :href="montarUrlDownload(arquivoInconsistencias.url)"
        :download="arquivoInconsistencias.nome"
        class="inline-flex items-center justify-center rounded-xl border border-rose-300 bg-rose-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-rose-700"
      >
        Baixar planilha completa (.xlsx)
      </a>
    </div>

    <div v-if="resumoMotivos.length > 0" class="mt-4 flex flex-wrap gap-2">
      <button
        v-for="item in resumoMotivos"
        :key="item.motivo"
        type="button"
        class="inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors"
        :class="
          motivoSelecionado === item.motivo
            ? 'border-indigo-700 bg-indigo-700 text-white shadow-xs'
            : 'border-slate-300 bg-white text-slate-800 hover:border-indigo-500 hover:bg-indigo-50'
        "
        @click="alternarMotivo(item.motivo)"
      >
        <span class="max-w-md truncate">{{ item.motivo }}</span>
        <span
          class="rounded-full px-2 py-0.5 text-[11px] font-bold"
          :class="
            motivoSelecionado === item.motivo
              ? 'bg-white/25 text-white'
              : 'bg-slate-200 text-slate-900'
          "
        >
          {{ formatarNumero(item.quantidade) }}
        </span>
      </button>
    </div>

    <div class="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
      <div class="flex w-full items-center gap-2 sm:max-w-lg">
        <input
          v-model="busca"
          type="search"
          placeholder="Buscar em todas as inconsistências por EAN, descrição, cód. interno ou motivo..."
          class="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-500 focus:border-indigo-600 focus:ring-2 focus:ring-indigo-100 focus:outline-none"
        />
        <button
          v-if="filtroAtivo"
          type="button"
          class="shrink-0 rounded-xl border border-slate-300 bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-200"
          @click="limparFiltros"
        >
          Limpar
        </button>
      </div>

      <p class="text-xs font-medium text-slate-600">
        <span v-if="carregandoFiltro" class="font-semibold text-indigo-700">Filtrando registros...</span>
        <template v-else>
          Exibindo <strong>{{ formatarNumero(itensExibidos.length) }}</strong> de
          <strong>{{ formatarNumero(totalFiltrado) }}</strong>
          <span v-if="filtroAtivo"> encontrado(s) no filtro</span>
          <span v-else-if="totalInconsistencias > itensExibidos.length">
            (prévia inicial · total: {{ formatarNumero(totalInconsistencias) }})
          </span>
        </template>
      </p>
    </div>

    <p v-if="erroFiltro" class="mt-2 text-xs font-semibold text-rose-700">
      {{ erroFiltro }}
    </p>

    <div class="mt-3 overflow-x-auto rounded-xl border border-slate-300">
      <table class="min-w-full divide-y divide-slate-200 text-left text-xs">
        <thead class="bg-slate-800 font-semibold uppercase tracking-wide text-slate-100">
          <tr>
            <th class="px-3 py-3">EAN</th>
            <th class="px-3 py-3">Descrição</th>
            <th class="px-3 py-3">Cód. Interno</th>
            <th class="px-3 py-3">NCM</th>
            <th class="px-3 py-3">ICMS</th>
            <th class="px-3 py-3">PIS / COFINS</th>
            <th class="px-3 py-3">Motivo</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-200 bg-white">
          <tr
            v-for="(linha, idx) in itensExibidos"
            :key="`${linha.EAN}-${linha.PRODUTO}-${idx}`"
            class="odd:bg-white even:bg-slate-50/90 hover:bg-indigo-50/60"
          >
            <td class="whitespace-nowrap px-3 py-2.5 font-mono font-medium text-slate-900">
              {{ linha.EAN ?? '—' }}
            </td>
            <td class="max-w-xs truncate px-3 py-2.5 text-slate-800" :title="linha.DESCRICAO ?? ''">
              {{ linha.DESCRICAO ?? '—' }}
            </td>
            <td class="whitespace-nowrap px-3 py-2.5 font-mono font-semibold text-slate-800">
              {{ linha.PRODUTO ?? '—' }}
            </td>
            <td class="whitespace-nowrap px-3 py-2.5 font-mono text-slate-800">
              {{ linha.NCM_VALIDADO ?? '—' }}
            </td>
            <td class="whitespace-nowrap px-3 py-2.5 text-slate-800">
              CST {{ linha.CST_ICMS ?? '—' }} ({{ linha.ALIQUOTA_ICMS ?? '0' }}% / red. {{ linha.REDUCAO_ICMS ?? '0' }}%)
            </td>
            <td class="whitespace-nowrap px-3 py-2.5 text-slate-800">
              {{ linha.CST_PIS ?? '—' }} / {{ linha.CST_COFINS ?? '—' }}
            </td>
            <td class="min-w-[16rem] px-3 py-2.5 font-semibold text-rose-700">
              {{ linha.MOTIVO }}
            </td>
          </tr>
          <tr v-if="!carregandoFiltro && itensExibidos.length === 0">
            <td colspan="7" class="px-3 py-6 text-center font-medium text-slate-600">
              Nenhum registro corresponde ao filtro atual.
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
