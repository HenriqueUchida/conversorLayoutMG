# ConversorLaoutMG

Aplicação feita para conversão de dados fiscais, os quais são enviados pela contabilidade no layout deles e que precisa ser passado para o layout aceito pelo ERP para conseguir ser importado e processado.

Aplicação nasceu em um google colab, escrita por mim mesmo, foi modificada para rodar online (hospedagem gratuita no streamlit). E agora na versão 3 irei desenvolver uma aplicação completa, com frontend responsivo, backend que receberá requisições de uma API e irá processar o que for necessário. 

## Stack: frontend -> vue.js com tailwind, api -> FastAPI, backend -> python com pandas. Tudo estará rodando em docker

## Regras que valem sempre
O que esperar da aplicação: 

1. Input de duas planilhas, uma no laytout da contabilidade e outra no layout do ERP. Sendo que a planilha da contabilidade possui os dados fiscais atualizados. Por enquanto essa aplicação só faz o processo para as tributações atuais e não considera a reforma tributária.

2. A planilha da contabilidade atualiza as tributações de saida, as tributações de entradas serão herdadas da planilha do ERP.

3. Antes de fazer merge com as planilhas, algumas regras fiscais devem ser validadas diretamente na planilha da contabilidade. Sendo elas:
    # Linhas com EAN duplicado, campos obrigatórios vazios, ou que não atendam às regras acima são automaticamente separadas em um arquivo de inconsistências para devolver à contabilidade.

    # NCM
    **Deverá ser preenchido e com 8 posições (se houver 7 posições podemos colocar um zero a esquerda), o campo nulo é considerado incosistência**

    # ICMS
    **Aliquotas e redução nulas deverão ser consideradas como 0**
    **Produtos tributados (CST 00) devem ter aliquota maior que zero e redução igual a zero**
    **Produtos reduzidos (CST 20) devem ter aliquota maior que zero, redução maior que zero e CBENEF preenchido**
    **Produtos isentos (CST 40) devem ter aliquota igual a zero, redução igual a zero e CBENEF preenchido**
    **Produtos reduzidos (CST 60) sem exigência (alíquota e redução são opcionais) e CEST preenchido**
    **CST 90 deverá ser considerado inconsistência**
    **CST nulo é inconsistência**
    
    **% do IVA igual a pauta deverá ser considerado como 0**

    **Produtos com o mesmo código interno e multiplos códigos de barras e diferença de tributação entre eles, deverão ser considerados como incosistência**

    

    # PIS/COFINS
    **Devem ter CST's iguais**
    **A alíquota tem que bater com o CST:**
        **CST 01 (regime não cumulativo, tributado): PIS 1,65% e COFINS 7,6%.**
        **CST 04 (monofásico) e CST 06 (alíquota zero): alíquotas 0 nos dois.**
        **CST 07 (isentos): alíquotas 0 nos dois.**
    **Qualquer linha com CST 01 e alíquota zero, ou com CST 04/06 e alíquota maior que zero, é erro.**

    # Merge
    **O campo EAN da planilha do ERP é texto de 14 posições (sempre completa com zeros a esquerda) para o merge, podemos replicar um campo EAN_MERGE transformando para numerico e eliminando os zeros a esquerda**

4. Após a analise preliminar na planilha da contabilidade, deverá ocorrer o merge, sendo o EAN a chave de ligação entre as duas planilhas. O merge deverá ser feito com how=left e produtos que existem na planilha da contabiliade mas não existem na planilha do ERP deverão ser descartados do merge e entrar no arquivo de inconsistencias. 

5. A aplicação deverá contabilizar os produtos que não foram atualizados e gerar um XLSX com eles.  

6. Por fim, será gerado a planilha final em CSV e XLSX apenas com os registros integros e que sofrerão alteração

Produtos que não se enqudrarem nessas regras, deverão entrar num arquivo xlsx de inconsistência que será devolvido para a contabilidade realizar as devidas correções.

Leia este arquivo antes de cada tarefa. Se algum pedido entrar em conflito com as regras abaixo, pare e explique o conflito. Não siga sem autorização!


## Como trabalhar

- Uma tarefa pequena por vez. Mostre o plano e espere aprovação antes de editar arquivos.
- Escreva ou atualize testes junto com o código.
- No fim de cada tarefa, liste os arquivos alterados e o que merece revisão humana.
- Registre decisões relevantes em `docs/DECISOES.md`.
- Prefira perguntar a assumir. Não refatore fora do escopo pedido.