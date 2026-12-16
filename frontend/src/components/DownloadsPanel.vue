<script setup>
import { computed } from 'vue'
import { formatarTamanho, montarUrlDownload } from '../services/api'

const props = defineProps({
  arquivos: { type: Array, required: true },
  expiraEmMinutos: { type: Number, default: 60 },
})

const arquivoZip = computed(() => props.arquivos.find((a) => a.tipo === 'todos_zip'))
const arquivosIndividuais = computed(() => props.arquivos.filter((a) => a.tipo !== 'todos_zip'))

function badgeFormato(nome) {
  return nome.toLowerCase().endsWith('.csv') ? 'CSV' : 'XLSX'
}
</script>

<template>
  <section class="rounded-2xl border border-slate-300 bg-white p-5 shadow-sm">
    <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 class="text-lg font-bold text-slate-900">Downloads disponíveis</h2>
        <p class="text-sm text-slate-600">
          Arquivos disponíveis por até {{ expiraEmMinutos }} minutos neste servidor.
        </p>
      </div>

      <a
        v-if="arquivoZip"
        :href="montarUrlDownload(arquivoZip.url)"
        :download="arquivoZip.nome"
        class="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-indigo-800"
      >
        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
        </svg>
        Baixar todos (.zip)
      </a>
    </div>

    <div class="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
      <a
        v-for="arq in arquivosIndividuais"
        :key="arq.tipo"
        :href="montarUrlDownload(arq.url)"
        :download="arq.nome"
        class="group flex items-center justify-between gap-3 rounded-xl border border-slate-300 bg-slate-50 p-3.5 transition-colors hover:border-indigo-500 hover:bg-indigo-50/70"
      >
        <div class="min-w-0">
          <div class="flex items-center gap-2">
            <span
              class="inline-flex rounded-md px-1.5 py-0.5 text-[10px] font-extrabold tracking-wider"
              :class="
                badgeFormato(arq.nome) === 'CSV'
                  ? 'bg-emerald-700 text-white'
                  : 'bg-sky-700 text-white'
              "
            >
              {{ badgeFormato(arq.nome) }}
            </span>
            <p class="truncate text-sm font-bold text-slate-900 group-hover:text-indigo-800">
              {{ arq.rotulo }}
            </p>
          </div>
          <p class="mt-1 truncate text-xs font-medium text-slate-600">
            {{ arq.nome }}
            <span v-if="arq.tamanho_bytes"> · {{ formatarTamanho(arq.tamanho_bytes) }}</span>
          </p>
        </div>

        <svg
          class="h-4 w-4 shrink-0 text-slate-500 transition-colors group-hover:text-indigo-700"
          fill="none"
          stroke="currentColor"
          stroke-width="2.2"
          viewBox="0 0 24 24"
        >
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
        </svg>
      </a>
    </div>
  </section>
</template>
