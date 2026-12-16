<script setup>
import { formatarNumero } from '../services/api'

defineProps({
  resumo: { type: Object, required: true },
})
</script>

<template>
  <section class="space-y-4">
    <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
      <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <p class="text-xs font-medium uppercase tracking-wide text-slate-500">Produtos no ERP</p>
        <p class="mt-2 text-2xl font-bold text-slate-900">{{ formatarNumero(resumo.total_erp) }}</p>
        <p class="mt-1 text-xs text-slate-500">
          {{ formatarNumero(resumo.ativos_erp) }} ativos · {{ formatarNumero(resumo.inativos_erp) }} inativos
        </p>
      </div>

      <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <p class="text-xs font-medium uppercase tracking-wide text-slate-500">Contabilidade (MG)</p>
        <p class="mt-2 text-2xl font-bold text-slate-900">{{ formatarNumero(resumo.total_mg) }}</p>
        <p class="mt-1 text-xs text-slate-500">
          {{ formatarNumero(resumo.total_mg_validos_pre_merge) }} válidas pré-merge
        </p>
      </div>

      <div class="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-4 shadow-xs">
        <p class="text-xs font-medium uppercase tracking-wide text-emerald-700">Serão Atualizados</p>
        <p class="mt-2 text-2xl font-bold text-emerald-900">
          {{ formatarNumero(resumo.total_atualizados) }}
        </p>
        <p class="mt-1 text-xs text-emerald-700">
          {{ formatarNumero(resumo.ativos_atualizados) }} ativos ·
          {{ formatarNumero(resumo.inativos_atualizados) }} inativos
        </p>
      </div>

      <div class="rounded-2xl border border-amber-200 bg-amber-50/50 p-4 shadow-xs">
        <p class="text-xs font-medium uppercase tracking-wide text-amber-800">Não Atualizados</p>
        <p class="text-[11px] font-medium italic text-amber-700">*contando as inconsistências</p>
        <p class="mt-1 text-2xl font-bold text-amber-950">
          {{ formatarNumero(resumo.total_nao_alterados) }}
        </p>
        <p class="mt-1 text-xs text-amber-800">
          {{ formatarNumero(resumo.ativos_nao_alterados) }} produto(s) ativo(s)
        </p>
      </div>

      <div
        class="rounded-2xl border p-4 shadow-xs"
        :class="
          resumo.total_inconsistencias > 0
            ? 'border-rose-200 bg-rose-50/50'
            : 'border-emerald-200 bg-emerald-50/50'
        "
      >
        <p
          class="text-xs font-medium uppercase tracking-wide"
          :class="resumo.total_inconsistencias > 0 ? 'text-rose-700' : 'text-emerald-700'"
        >
          Inconsistências
        </p>
        <p
          class="mt-2 text-2xl font-bold"
          :class="resumo.total_inconsistencias > 0 ? 'text-rose-900' : 'text-emerald-900'"
        >
          {{ formatarNumero(resumo.total_inconsistencias) }}
        </p>
        <p
          class="mt-1 text-xs"
          :class="resumo.total_inconsistencias > 0 ? 'text-rose-700' : 'text-emerald-700'"
        >
          {{ formatarNumero(resumo.inconsistencias_pre_merge) }} pré-merge ·
          {{ formatarNumero(resumo.nao_encontrados_erp) }} fora ERP ·
          {{ formatarNumero(resumo.conflitos_produto_linhas) }} conflitos
        </p>
      </div>
    </div>

    <div class="space-y-2.5">
      <div
        v-if="!resumo.possui_coluna_cest"
        class="rounded-xl border border-amber-300 border-l-4 border-l-amber-600 bg-amber-50 px-4 py-3 text-sm text-amber-950 shadow-xs"
      >
        <strong>Atenção:</strong> a planilha da contabilidade foi enviada sem a coluna
        <code class="rounded bg-amber-200/80 px-1.5 py-0.5 text-xs font-bold text-amber-950">CEST</code>.
        Todos os itens com <strong>CST 60</strong> foram separados em inconsistências e não serão atualizados.
      </div>

      <div
        v-if="resumo.conflitos_produto_codigos > 0"
        class="rounded-xl border border-rose-300 border-l-4 border-l-rose-600 bg-rose-50 px-4 py-3 text-sm text-rose-950 shadow-xs"
      >
        <strong>Mais de uma tributação para o mesmo produto:</strong>
        {{ formatarNumero(resumo.conflitos_produto_codigos) }} código(s) interno(s) possuem múltiplos
        códigos de barras com tributações divergentes na planilha da contabilidade
        ({{ formatarNumero(resumo.conflitos_produto_linhas) }} linhas movidas para inconsistências).
      </div>

      <div
        v-if="resumo.total_inconsistencias === 0"
        class="rounded-xl border border-emerald-300 border-l-4 border-l-emerald-600 bg-emerald-50 px-4 py-3 text-sm text-emerald-950 shadow-xs"
      >
        Nenhuma inconsistência encontrada. Todos os registros da contabilidade foram validados com sucesso.
      </div>
    </div>
  </section>
</template>
