# Decisões do Projeto — ConversorLayoutMG (v3)

Registro das decisões de negócio, regras fiscais e escolhas técnicas/arquiteturais tomadas no desenvolvimento da versão 3.

---

## 1. Regras de Negócio e Fiscais

### 1.1 Leitura dos layouts originais (sem edição manual)
- **Planilha da contabilidade (MG)**: leitura direta do **cabeçalho original em 3 linhas** (com células mescladas na linha 2 para desambiguar os múltiplos campos `ALIQUOTA` e `CST` da linha 3), eliminando a necessidade de renomear colunas manualmente antes do upload.
- **Reforma Tributária (IBS/CBS)**: as colunas sob o bloco `REFORMA TRIBUTÁRIA - IBS/CBS` (e a coluna separadora vazia que o antecede) são **ignoradas** na v3. O suporte à reforma tributária fica reservado para uma futura v4.
- **Planilha do ERP**: leitura do cabeçalho original na linha 1, preservando os nomes reais das colunas de CEST do ERP (**`E_CEST`** e **`S_CEST`**) em vez de `CEST_E`/`CEST_S` citados no PDF de referência.

### 1.2 Regra do campo `CEST` e sobrescrita absoluta das saídas
- A coluna `CEST` na planilha da contabilidade é tratada como **opcional no cabeçalho** (sua ausência não bloqueia o arquivo inteiro na validação de layout).
- Quando presente na planilha da contabilidade, geralmente vem nomeada `CEST` (sob `ICMS - SAÍDA`, após `cBenef`).
- Produtos com **`CST ICMS = 60`** exigem `CEST` preenchido na planilha da contabilidade: caso a coluna não exista ou esteja vazia na linha, o registro é marcado como **inconsistente logo na validação preliminar** (pré-merge) e não é atualizado (não herda `S_CEST` do ERP).
- **Atualização somente de saída (`S_CEST`) e sobrescrita absoluta**: o `CEST` da contabilidade atualiza **exclusivamente `S_CEST`** (mantendo `E_CEST` sempre herdado do ERP, em conformidade total com a regra geral de herança de entradas). Os dados de saída da contabilidade sobrescrevem absolutamente os do ERP para registros válidos — portanto, se um produto era `CST 60` no ERP e virou `CST 00` na contabilidade (sem `CEST` / sem `cBenef`), tanto `S_CEST` quanto `SNC_CBENEF` são limpos para **nulo**.

### 1.3 Validações preliminares na planilha da contabilidade (pré-merge)
- **Processamento parcial**: registros inconsistentes são removidos do fluxo principal e acumulados no arquivo de inconsistências com uma coluna **`MOTIVO`** (acumulando todos os motivos caso uma mesma linha viole múltiplas regras), sem interromper o processamento dos registros válidos.
- **EAN (`Cod. Ean`)**: obrigatório, somente dígitos válidos e sem duplicados (havendo duplicidade, todas as linhas com o EAN repetido vão para inconsistências).
- **NCM (`NCM VALIDADO`)**: obrigatório, somente dígitos e exatamente **8 posições** (quando vier com 7 posições, completa-se com `0` à esquerda; nulo ou outro tamanho → inconsistência).
- **EX TIPI**: quando nulo, assume `"00"`; formatado com 2 posições.
- **ICMS**:
  - Alíquota e redução nulas são consideradas `0`.
  - `% do IVA` igual a `"Pauta"` (case-insensitive) ou nulo é considerado `0` em `MVA` (`MVA_PAUTA` continua herdado do ERP). Valores textuais inválidos → inconsistência.
  - `cBenef` igual a `"-"` ou espaços em branco é tratado como nulo/vazio e gravado como **nulo** no arquivo final (`SNC_CBENEF`).
  - `CST 00` (tributado): alíquota `> 0` e redução `== 0`.
  - `CST 20` (reduzido): alíquota `> 0`, redução `> 0` e `cBenef` preenchido.
  - `CST 40` (isento): alíquota `== 0`, redução `== 0` e `cBenef` preenchido.
  - `CST 60` (ST): alíquota e redução opcionais e `CEST` preenchido.
  - `CST 90` (gerou problemas na NFC-e), `CST` nulo ou qualquer outro CST fora de `{00, 20, 40, 60}` → **inconsistência**.
- **PIS e COFINS**:
  - `CST_PIS` e `CST_COFINS` obrigatórios e **iguais entre si**.
  - `CST 01` (tributado não cumulativo): `PIS == 1,65%` e `COFINS == 7,6%`.
  - `CST 04` (monofásico) e `CST 06` (alíquota zero): `PIS == 0` e `COFINS == 0`.
  - Qualquer combinação fora dessas regras → **inconsistência**.
- **Natureza da Receita (`NATUREZA RECEITA`)**: mantida com o valor enviado pela contabilidade (inclusive com 1 dígito, sem `zfill(3)`).

### 1.4 Merge e validações pós-merge
- **Chave de cruzamento (`EAN_MERGE`)**: gerada a partir do `EAN` do ERP (texto de 14 posições com zeros à esquerda) e do `Cod. Ean` da contabilidade, convertidos para numérico/canônico sem zeros à esquerda. No arquivo final do ERP, o campo `EAN` preserva as 14 posições com zeros à esquerda.
- **Direção do merge**: `how="left"` a partir da planilha do ERP. Registros válidos da contabilidade cujo EAN não existe no ERP são descartados do merge e adicionados em `inconsistencias.xlsx` com motivo.
- **Conflito por código interno (`PRODUTO`)**: após o merge, se um mesmo `PRODUTO` tiver múltiplos EANs atualizados pela contabilidade com **diferença em qualquer campo fiscal vindo da contabilidade**, todos os EANs daquele `PRODUTO` são removidos do arquivo final e enviados para `inconsistencias.xlsx`. Se apenas 1 EAN de um `PRODUTO` vier atualizado pela contabilidade, é considerado válido (o ERP aplica a tributação ao código interno).
- **Produtos inativos (`PRODUTO_ATIVO = 'N'`)**: entram normalmente no arquivo final quando atualizados pela contabilidade; no resumo da aplicação, destacamos a contagem de produtos *ativos* que ficaram sem atualização.

### 1.5 Arquivos de saída
1. **Cadastro atualizado (`.csv` e `.xlsx`)**: apenas registros íntegros que sofrerão alteração; mantém todas as colunas da planilha do ERP **eliminando apenas `PRODUTO`** (código interno) e colunas auxiliares (`EAN_MERGE`, etc.); todas as entradas herdadas do ERP (incluindo `E_CEST`); saídas atualizadas absolutamente pela MG (incluindo `S_CEST` e `SNC_CBENEF`); CSV separado por `;` com separador decimal `.` (mantendo padrão da v2).
2. **`serao_alterados.xlsx`**: comparativo lado a lado (Antes × Depois) para validação humana antes da importação no ERP.
3. **`nao_alterados.xlsx`**: produtos do ERP que não serão atualizados.
4. **`inconsistencias.xlsx`**: consolidação de todas as rejeições (pré-merge e pós-merge) com coluna `PRODUTO` preenchida via ERP (sempre que o EAN existir no ERP) e coluna `MOTIVO` padronizada (conflitos de múltiplos EANs registrados como `"Mais de uma tributação para o mesmo produto"`, ordenados por `PRODUTO`), pronta para filtro e devolução à contabilidade.

---

## 2. Stack e Decisões Técnicas

- **Linguagem e versão do backend**: **Python 3.12** (baixado de 3.14 para 3.12 pela estabilidade de wheels pré-compilados e imagens Docker `python:3.12-slim`). Decidiu-se manter Python em vez de migrar para Go porque o uso não será de alta concorrência e o ganho principal de performance vem das engines de Excel, preservando a clareza de manutenção para regras fiscais e futura v4.
- **API e processamento**: **FastAPI** + **pandas**, com **`python-calamine`** (engine Rust para leitura rápida de `.xlsx`) e **`xlsxwriter`** (escrita rápida de `.xlsx`), mitigando o gargalo de I/O das planilhas de 40k–80k linhas.
- **Testes**: **`pytest`** + **`httpx`** (`TestClient` do FastAPI), com testes unitários independentes dos arquivos reais em `arquivos_testes/`.
- **Frontend**: **Vue 3** (Vite) com **JavaScript** + **Tailwind CSS**.
- **Persistência**: **sem banco de dados** na v3. Arquivos gerados e um índice JSON leve de inconsistências (para filtros server-side em `GET /api/jobs/{job_id}/inconsistencias`) são salvos temporariamente em disco por `job_id` (UUID) com limpeza automática por TTL.
- **Infraestrutura**: **Docker** (`docker-compose.yml`) com 2 serviços: `backend` (FastAPI + Uvicorn) e `frontend` (build estático Vue servido via **Nginx** com proxy reverso `/api/*` → `backend`).
