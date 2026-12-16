<script setup>
import { computed, ref } from 'vue'
import { formatarNumero, montarUrlDownload } from '../services/api'

const props = defineProps({
  totalInconsistencias: { type: Number, required: true },
  resumoMotivos: { type: Array, default: () => [] },
  previaInconsistencias: { type: Array, default: () => [] },
  arquivoInconsistencias: { type: Object, default: null },
})

const busca = ref('')
const motivoSelecionado = ref('')

function alternarMotivo(motivo) {
  motivoSelecionado.value = motivoSelecionado.value === motivo ? '' : motivo
}

const linhasFiltradas = computed(() => {
  const termo = busca.value.trim().toLowerCase()
  return props.previaInconsistencias.filter((linha) => {
    if (motivoSelecionado.value && linha.MOTIVO !== motivoSelecionado.value) {
      return false
    }
    if (!termo) return true

    const campos = [
      linha.EAN,
      linha.DESCRICAO,
      linha.PRODUTO,
      linha.NCM_VALIDADO,
      linha.CST_ICMS,
      linha.MOTIVO,
    ]
    return campos.some((c) => c !== null && c !== undefined && String(c).toLowerCase().includes(termo))
  })
})
</script>

<template>
  <section class="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 class="text-lg font-semibold text-slate-900">
          Inconsistências encontradas ({{ formatarNumero(totalInconsistencias) }})
        </h2>
        <p class="text-sm text-slate-500">
          Registros separados para devolução e correção pela contabilidade.
        </p>
      </div>

      <a
        v-if="arquivoInconsistencias"
        :href="montarUrlDownload(arquivoInconsistencias.url)"
        :download="arquivoInconsistencias.nome"
        class="inline-flex items-center justify-center rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
      >
        Baixar planilha completa (.xlsx)
      </a>
    </div>

    <div v-if="resumoMotivos.length > 0" class="mt-4 flex flex-wrap gap-2">
      <button
        v-for="item in resumoMotivos.slice(0, 10)"
        :key="item.motivo"
        type="button"
        class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors"
        :class="
          motivoSelecionado === item.motivo
            ? 'border-indigo-600 bg-indigo-600 text-white'
            : 'border-slate-200 bg-slate-50 text-slate-700 hover:border-indigo-300 hover:bg-indigo-50'
        "
        @click="alternarMotivo(item.motivo)"
      >
        <span class="max-w-xs truncate">{{ item.motivo }}</span>
        <span
          class="rounded-full px-1.5 py-0.5 text-[10px] font-bold"
          :class="
            motivoSelecionado === item.motivo
              ? 'bg-white/20 text-white'
              : 'bg-slate-200 text-slate-800'
          "
        >
          {{ formatarNumero(item.quantidade) }}
        </span>
      </button>
    </div>

    <div class="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
      <input
        v-model="busca"
        type="search"
        placeholder="Filtrar prévia por EAN, descrição, código interno ou motivo..."
        class="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none sm:max-w-md"
      />
      <p class="text-xs text-slate-500">
        Mostrando {{ formatarNumero(linhasFiltradas.length) }} de
        {{ formatarNumero(previaInconsistencias.length) }} na prévia
        <span v-if="totalInconsistencias > previaInconsistencias.length">
          (total completo: {{ formatarNumero(totalInconsistencias) }})
        </span>
      </p>
    </div>

    <div class="mt-3 overflow-x-auto rounded-xl border border-slate-200">
      <table class="min-w-full divide-y divide-slate-200 text-left text-xs">
        <thead class="bg-slate-50 font-semibold uppercase tracking-wide text-slate-500">
          <tr>
            <th class="px-3 py-2.5">EAN</th>
            <th class="px-3 py-2.5">Descrição</th>
            <th class="px-3 py-2.5">Cód. Interno</th>
            <th class="px-3 py-2.5">NCM</th>
            <th class="px-3 py-2.5">ICMS</th>
            <th class="px-3 py-2.5">PIS / COFINS</th>
            <th class="px-3 py-2.5">Motivo</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100 bg-white">
          <tr v-for="(linha, idx) in linhasFiltradas" :key="`${linha.EAN}-${idx}`" class="hover:bg-slate-50">
            <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-800">{{ linha.EAN ?? '—' }}</td>
            <td class="max-w-xs truncate px-3 py-2 text-slate-700" :title="linha.DESCRICAO ?? ''">
              {{ linha.DESCRICAO ?? '—' }}
            </td>
            <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-600">{{ linha.PRODUTO ?? '—' }}</td>
            <td class="whitespace-nowrap px-3 py-2 font-mono text-slate-700">{{ linha.NCM_VALIDADO ?? '—' }}</td>
            <td class="whitespace-nowrap px-3 py-2 text-slate-700">
              CST {{ linha.CST_ICMS ?? '—' }} ({{ linha.ALIQUOTA_ICMS ?? '0' }}% / red. {{ linha.REDUCAO_ICMS ?? '0' }}%)
            </td>
            <td class="whitespace-nowrap px-3 py-2 text-slate-700">
              {{ linha.CST_PIS ?? '—' }} / {{ linha.CST_COFINS ?? '—' }}
            </td>
            <td class="min-w-[16rem] px-3 py-2 font-medium text-rose-700">
              {{ linha.MOTIVO }}
            </td>
          </tr>
          <tr v-if="linhasFiltradas.length === 0">
            <td colspan="7" class="px-3 py-6 text-center text-slate-500">
              Nenhum registro na prévia corresponde ao filtro atual.
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
