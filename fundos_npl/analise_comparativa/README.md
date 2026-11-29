# Análise comparativa dos fundos

Compara os cinco fundos nos mesmos cinquenta casos do piloto, dez por fundo. Tudo é processado localmente a partir do cache e da seleção já existentes.

## Rodar

Na raiz do projeto:

```sh
.venv/bin/python -m fundos_npl.analise_comparativa
```

Saída principal: [perfis_fundos_piloto_50.xlsx](saida/perfis_fundos_piloto_50.xlsx). O comando também salva `analise.json`, a verificação das fórmulas e prévias das seis abas.

O ambiente Python deve ser o configurado no projeto. Para agentes, consultar `get_python_environment` antes de cada execução. A exportação usa o Node e o pacote Artifact Tool já provisionados em `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/`; não instala pacotes nem usa serviços externos. Se o runtime não existir em outra máquina, a CLI preserva o JSON e informa o requisito de exportação.

Entradas alternativas:

```sh
.venv/bin/python -m fundos_npl.analise_comparativa \
  --base fundos_npl/dados/rastreamento.sqlite \
  --piloto fundos_npl/saida/piloto_50_7a30ef4df3_2026-11-29 \
  --saida fundos_npl/analise_comparativa/saida
```

## Ler a planilha

| Aba | Conteúdo |
| --- | --- |
| Perfis | Cinco blocos, comparando cada fundo aos outros quarenta casos do piloto |
| Comparacao | Matriz de classes, tribunais, cobertura, valores e sinais por fundo |
| Casos | Os cinquenta registros, com tipos numéricos/datas, identificação e notas de conferência |
| Evidencias | Trechos, fonte, URL, documento, versão e relação temporal de cada extração |
| Lacunas | Dados que faltam para estudar a seleção de créditos e próximos pontos de conferência |
| Metodo | Definições, denominadores, limites e identificação do snapshot |

As fórmulas ligam as contagens e os valores ao nome do fundo em Casos, preservando o resultado quando a tabela é ordenada. A grade de apoio monetário fica abaixo da matriz em Comparacao. As fontes são uma fotografia do cache; novas evidências exigem executar o comando novamente. A origem e o banco não são editados. Evidências canceladas ou substituídas não entram na leitura atual.

Links acima de 255 caracteres ficam como endereço completo em texto, para copiar no navegador. Isso evita a limitação da fórmula HYPERLINK no Excel.

## O que este recorte permite

Há diferenças descritivas entre famílias processuais e tribunais. Elas ainda não demonstram critérios de compra: a seleção original privilegia sinais de acordo, processos relacionados podem se referir à mesma dívida, e algumas aparições do fundo não representam aquisição.

Relatos de cessão exigem uma relação textual explícita com o nome específico do fundo e continuam candidatos para conferir nos autos. A primeira disponibilização nominal/documental DJEN no cache não é a data da compra; uma evidência própria identifica o documento e as partes. Sem essa referência, a comparação temporal fica indisponível. Datas de cessão mencionadas no processo permanecem candidatas, inclusive quanto à ligação com o fundo. Bancos e instrumentos citados não são automaticamente o cedente ou o título adquirido. A ausência de um sinal não prova que o fato não ocorreu.

Valores são valores da causa observados, sem atualização monetária, e não são somados. Não representam saldo, preço de aquisição ou retorno. A mediana mostra seu denominador ao lado; há fundos com somente um valor disponível.

Preço, custos, recebimentos, setor do devedor e aquisições em lote não foram inferidos. Não existe nesta etapa um modelo de recomendação, pesquisa externa de controles ou confronto com regulamentos dos fundos.

## Verificação

Testes: `.venv/bin/python -m pytest fundos_npl/analise_comparativa/tests -q`. Os 30 testes incluem parsing estrito de dinheiro, negativas/pedidos, datas candidatas, exclusão de cancelamento, unicidade da seleção, banco preservado, denominadores, ausência versus zero, origem das datas e Excel reaberto. O teste de ordenação importa o XLSX, troca linhas entre fundos e recalcula a contagem de valores, mediana, mínimo, máximo e perfil. A exportação também confere o recálculo após alterar um valor em memória e restaura antes de salvar.

Aceite de 29/11/2026: 992 testes passaram na regressão completa; o Excel real contém 50 casos, oito valores da causa, 47 referências temporais auditáveis e nenhuma célula de erro. Leitura inicial: [RESULTADO.md](RESULTADO.md).

Saídas, prévias e runtime local são ignorados pelo git. [Desenho](DESENHO.md), [plano](PLANO.md) e [execução](EXECUCAO.md).
