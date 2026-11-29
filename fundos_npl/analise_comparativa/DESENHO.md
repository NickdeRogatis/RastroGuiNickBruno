# Análise comparativa dos 50 casos

Implementação autorizada na conversa em 29/11/2026. Objetivo: produzir uma planilha com o perfil observado de cada um dos cinco fundos, começando pelos dez casos por fundo do piloto. A análise utiliza o cache existente; não coleta mais casos nem altera o rastreador.

Abordagens consideradas: descrição simples, comparação entre fundos e modelo de prospecção. O usuário aprovou começar pela comparação. Sem grupo externo de comparação e sem amostra representativa, o resultado descreve este recorte e levanta hipóteses; não estima probabilidade de compra, retorno ou preferência causal.

## Entrega

Tudo nesta subpasta. Um comando Python lê `selecao.json`, a conferência assistida e um snapshot SQLite em memória aberto somente para leitura. Extrai características com fonte e data; publica JSON auditável e um Excel construído com o runtime Artifact Tool. Abas: Perfis, Comparacao, Casos, Evidencias, Lacunas e Metodo. Perfis contém cinco blocos; Comparacao mostra contagens, denominadores e valores disponíveis; Casos mantém exatamente os 50 pares fundo/CNJ.

## Regras

- Não inferir aquisição pela simples presença do fundo. Procurar relatos de cessão com menção específica ao fundo; pedidos, negativas e referências genéricas ficam a conferir. Datas de cessão extraídas são candidatas até validação documental.
- Primeira disponibilização DJEN com parte nominal/documental do fundo é uma observação do cache, não a data da aquisição. Comparação temporal usa o campo original `data_disponibilizacao`, sem inventar data do ato. A evidência identifica o documento e as partes; sem essa referência, a comparação temporal fica indisponível.
- Características: origem CNJ e classe; posição recebida; vínculo externo; valor da causa com proveniência; ano do CNJ; publicações; relatos/menções de cessão, instrumentos, bancos, garantias e atos. Campos sem informação não viram zero econômico ou ausência de patrimônio.
- Menções textuais são candidatas, com trecho e ressalva de contexto; não são critérios de investimento comprovados. Acordo e pagamento permanecem distintos. Não classificar todos os participantes como devedores, nem inferir setor econômico por nome.
- Unidade é o par fundo/processo. Referências a outros CNJs são vínculos para conferência; não provam a mesma dívida. Não somar valores da causa.
- A seleção por sinais de acordo e diversidade foi intencional. As taxas são proporções observadas entre dez casos de cada fundo; o resto dos quarenta é comparação interna, não mercado ou rejeições de compra.
- Fonte externa cancelada ou substituída sai da visão corrente. Uma retificação não valida automaticamente os sinais derivados. Arquivo de entrada e banco permanecem intactos.
- Dados reais, snapshots, runtime e saídas fora do git. Sem serviços novos ou alteração de código fora desta subpasta.

## Aceite

50 pares únicos, dez por fundo; indicadores conciliados com as linhas; valores monetários e datas tipados; vazios preservados; evidência rastreável; exclusão de fontes canceladas; proteção contra fórmulas vindas do texto; teste de denominadores e extração conservadora; renderização das seis abas e inspeção do Excel reaberto.
