<script setup>
import { ref } from 'vue'
import { formatarTamanho } from '../services/api'

const props = defineProps({
  id: { type: String, required: true },
  titulo: { type: String, required: true },
  subtitulo: { type: String, required: true },
  arquivo: { type: Object, default: null },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:arquivo'])

const inputRef = ref(null)
const arrastando = ref(false)
const erroLocal = ref('')

function aceitarArquivo(file) {
  erroLocal.value = ''
  if (!file) return

  if (!file.name.toLowerCase().endsWith('.xlsx')) {
    erroLocal.value = 'Selecione um arquivo Excel no formato .xlsx.'
    return
  }

  emit('update:arquivo', file)
}

function aoAlterarInput(event) {
  const file = event.target.files?.[0]
  aceitarArquivo(file)
}

function aoSoltar(event) {
  arrastando.value = false
  if (props.disabled) return
  const file = event.dataTransfer?.files?.[0]
  aceitarArquivo(file)
}

function limparArquivo() {
  erroLocal.value = ''
  if (inputRef.value) {
    inputRef.value.value = ''
  }
  emit('update:arquivo', null)
}
</script>

<template>
  <div class="rounded-2xl border border-slate-300 bg-white p-5 shadow-sm">
    <div class="mb-3">
      <h2 class="text-base font-bold text-slate-900">{{ titulo }}</h2>
      <p class="mt-0.5 text-sm text-slate-600">{{ subtitulo }}</p>
    </div>

    <label
      :for="id"
      class="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors"
      :class="[
        disabled ? 'cursor-not-allowed opacity-60' : '',
        arrastando
          ? 'border-indigo-600 bg-indigo-50'
          : arquivo
            ? 'border-emerald-500 bg-emerald-50/70 hover:border-emerald-600'
            : 'border-slate-300 bg-slate-50 hover:border-indigo-500 hover:bg-indigo-50/50',
      ]"
      @dragover.prevent="!disabled && (arrastando = true)"
      @dragleave.prevent="arrastando = false"
      @drop.prevent="aoSoltar"
    >
      <input
        :id="id"
        ref="inputRef"
        type="file"
        accept=".xlsx"
        class="sr-only"
        :disabled="disabled"
        @change="aoAlterarInput"
      />

      <template v-if="!arquivo">
        <div class="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-indigo-600 text-white shadow-xs">
          <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 16V4m0 0l-4 4m4-4l4 4M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" />
          </svg>
        </div>
        <p class="text-sm font-semibold text-slate-800">
          Arraste o arquivo <span class="text-indigo-700">.xlsx</span> ou clique para selecionar
        </p>
        <p class="mt-1 text-xs font-medium text-slate-500">Somente planilhas Excel (.xlsx)</p>
      </template>

      <template v-else>
        <div class="mb-2 flex h-10 w-10 items-center justify-center rounded-full bg-emerald-600 text-white shadow-xs">
          <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
          </svg>
        </div>
        <p class="max-w-full truncate text-sm font-bold text-slate-900" :title="arquivo.name">
          {{ arquivo.name }}
        </p>
        <p class="mt-0.5 text-xs font-medium text-slate-600">{{ formatarTamanho(arquivo.size) }}</p>
      </template>
    </label>

    <div v-if="arquivo" class="mt-3 flex justify-end">
      <button
        type="button"
        class="text-xs font-semibold text-rose-700 hover:text-rose-900 hover:underline disabled:opacity-50"
        :disabled="disabled"
        @click="limparArquivo"
      >
        Remover arquivo
      </button>
    </div>

    <p v-if="erroLocal" class="mt-2 text-xs font-semibold text-rose-700">
      {{ erroLocal }}
    </p>
  </div>
</template>
