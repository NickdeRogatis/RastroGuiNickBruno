# Top 30: coleta documental e extração de localizações

Data: 29/11/2026. Status: comando `lote` implementado e testado; piloto real de 30 casos concluído com cobertura parcial das fontes. Downloads individuais dependem de comprovação de rota pública. Ver [checkpoints](../../../CHECKPOINTS_REUNIAO.md) e [validação das fontes](../../VALIDACAO_FONTES_LOCALIZACOES.md).

## Objetivo

Receber uma planilha de triagem, congelar os 30 processos com maior score, consultar fontes processuais acessíveis e gerar um relatório de localizações e cobertura documental. O usuário não deve precisar montar manualmente uma seleção de 30 CNJs nem digitar um manifesto para cada documento coletado.

Fluxo proposto:

```text
Planilha escolhida → seleção dos 30 maiores scores → consulta por CNJ
  → documentos acessíveis + documentos fornecidos → conversão para texto
  → extração conforme origem → relatório dos 30, incluindo os pendentes
```

## Alcance da extração

- A coleta externa serve à análise processual e à localização geral dos imóveis descritos (município/UF). Não deve buscar, inferir ou organizar endereço residencial particular de pessoas físicas.
- A extração detalhada de endereços pessoais permanece limitada aos documentos fornecidos pelo usuário, como no módulo local existente. Um arquivo coletado e salvo no cache continua sendo de origem externa.
- O relatório distingue localização do processo, endereço da parte informado em documento fornecido e localização descrita do imóvel. Não comprova residência atual, propriedade ou disponibilidade do bem.
- A origem deve governar a extração e os trechos exibidos, não apenas uma coluna do relatório. Texto residencial de fonte externa não entra em ocorrência, trecho, log ou planilha de localizações.
- Manter um índice de proveniência do lote e dos caches explicitamente indicados, com hashes brutos, de texto convertido e de texto com espaços normalizados. Se um arquivo reaparecer como fornecido mas corresponder a uma fonte externa conhecida nesse índice, prevalece `tribunal_publico` e registra-se o conflito. Não varrer outras pastas do usuário. Um documento novo, explicitamente selecionado no manifesto fornecido e sem correspondência conhecida, tem origem `fornecido_usuario`; ausência de evidência externa não é uma consulta de origem fora desse alcance.
- Não pesquisar pessoas por nome/CPF nem acionar fornecedores de contatos. Consultar somente CNJs da seleção congelada.

## Estado do projeto

- `djen/planilha.py` exporta `Casos` com `#`, `Pontos`, `Processo`, partes e versão do score.
- `aprofundamento/fluxo.py:consultar_caso` consulta e salva capa e movimentações do e-SAJ. `selecionar`, `validar_casos` e `rodar` pertencem ao fluxo de até dez casos; não aceitam lote de 30.
- O cliente atual aceita somente HTML em rotas e-SAJ reconhecidas. Não é um baixador de PDF/pasta digital, e sua existência não prova acesso atual a documentos.
- O suporte ao eproc ainda não está validado neste projeto; indicação de migração gera pendência.
- `localizacoes` lê TXT/JSON selecionados, confere CNJ, extrai e exporta relatórios. Não seleciona ranking, consulta tribunal ou lê PDF.
- A identidade do lote local inclui entidades e documentos; acrescentar fontes à mesma pasta causa conflito. A integração precisa versionar as entradas, preservando revisões das evidências realmente idênticas.

## Abordagem proposta

Criar uma orquestração em `guicredito.localizacoes.lote`, com seleção e aquisição separadas da extração offline. Reutilizar `consultar_caso` para consultas individuais e manter intacto o limite do comando legado de aprofundamento. Não dividir rodadas para contornar bloqueios ou limites do portal.

Alternativas consideradas: alterar diretamente o fluxo de aprofundamento afetaria usuários e contratos de dez casos; selecionar manualmente três lotes manteria o trabalho operacional que o usuário quer eliminar. Uma orquestração própria preserva os comandos existentes e oferece uma entrada única. Esta é uma escolha técnica proposta, não uma decisão já validada em produção.

## Seleção reproduzível

1. Exigir `--planilha` explícita; não escolher silenciosamente o arquivo mais recente da pasta.
2. Ler apenas `Casos`, ordenar por `Pontos` decrescente, depois `#` crescente e CNJ normalizado. Não usar posição física da linha. Em planilha íntegra, o desempate mantém o ranking exportado.
3. Selecionar até 30 CNJs distintos. Com menos casos, processar os disponíveis e informar a quantidade.
4. Cabeçalhos duplicados, CNJ inválido, score ausente/não numérico/não finito, fórmula em campo de identidade/score, posições duplicadas ou CNJ repetido com informação conflitante interrompem a seleção antes de qualquer rede. Duplicatas exatamente iguais são reduzidas a uma e registradas.
5. Preservar score, posição original, versão, hash da planilha e instante da seleção. Não recalcular score nem declarar que todos os filtros da reunião já foram implantados.
6. Não substituir um caso bloqueado pelo 31º para completar a amostra. Todos os selecionados permanecem no relatório.

## Aquisição e cobertura

Primeiro validar o acesso a uma página e a um documento público antes de habilitar o adaptador de downloads. Esta tarefa deve registrar capacidades realmente observadas: capa, movimentações, links de documentos, tipos retornados, exigência de autenticação. Não prometer petição inicial a partir de uma capa.

- Usar cache explicitamente indicado e íntegro; depois consultar e-SAJ pelo CNJ. Cada recurso precisa estar ligado à página do processo correto.
- Seguir apenas links públicos explícitos em endpoints oficiais previamente verificados. Não inventar URLs de documentos, extrair tokens ou automatizar certificado/captcha/login.
- A primeira integração externa reconhece localização processual e referências de imóveis em decisões/movimentações públicas. Documentos restritos e petições não disponíveis ficam pendentes; o usuário pode fornecê-los pelo caminho local.
- Eproc começa com estado `eproc_pendente_validacao`, link oficial verificado quando disponível e importação assistida. Habilitar download automático somente após uma validação específica de acesso sem certificado/chave.
- Consultas sequenciais, intervalo padrão de cinco segundos, nunca inferior ao limite do adaptador. Bloqueio, captcha, autenticação ou redirecionamento não reconhecido interrompem novas requisições ao portal. Continuar apenas extrações locais já disponíveis.
- Limites iniciais propostos: oito documentos por caso, 20 MB por documento, 200 páginas e 60 segundos por conversão PDF; no máximo 300 requisições por lote. Registrar limites atingidos como cobertura parcial. Não baixar autos completos.
- Priorizar documentos públicos explicitamente relacionados a imóveis e decisões pertinentes; petição inicial fornecida continua prioritária na extração de qualificação local. Guardar URL, CNJ, identificador do recurso, hash bruto, hash do texto, origem, tipo e datas conhecidas. Data de consulta não substitui data documental.

Estados de aquisição: `aguardando`, `coletado`, `parcial`, `sem_documentos_publicos`, `acesso_restrito`, `bloqueado`, `captcha`, `erro_rede`, `layout_nao_reconhecido`, `cnj_divergente`, `eproc_pendente_validacao`, `limite_atingido`. Estados de leitura: `texto_disponivel`, `sem_texto`, `pdf_protegido`, `formato_nao_suportado`, `limite_atingido`. A cobertura e a extração são campos diferentes.

## Conversão e vínculo das evidências

HTML deve preservar títulos, rótulos, parágrafos e páginas/seções, excluindo scripts e campos de sessão. PDF textual será lido com `pypdf`, em processo separado com tempo limite e limites de páginas/tamanho; não executar conteúdo incorporado. Imagens e PDFs sem camada de texto geram `sem_texto`, sem OCR automático. A limitação é descrita na [documentação oficial do pypdf](https://pypdf.readthedocs.io/en/stable/user/extract-text.html).

Não fabricar um cabeçalho de CNJ para fazer o extrator aceitar uma página. Registrar o vínculo do recurso ao processo separadamente; cabeçalho divergente sempre impede atribuição. Quando o texto não trouxer número, o vínculo técnico só é aceito com identidade inequívoca da página pai e identificador do documento; ambiguidade exige conferência.

Entidades de partes vêm de campos processuais explícitos e ficam locais ao CNJ. Advogado e inventariante não viram devedores. Imóveis recebem identidade apenas por referência documental suficiente, incluindo cartório quando a matrícula for usada; caso contrário permanecem sem atribuição. Não inferir bens a partir do score.

## Retomada e revisão

`selecao.json` congela os candidatos. `estado.json` registra cada etapa por processo/documento e a interrupção persistente do portal. Uma pasta com outra planilha/seleção é recusada antes da rede. Evidência íntegra não é baixada novamente; erro transitório só é repetido com `--tentar-pendentes`, após remoção do impedimento pelo usuário. O bloqueio do portal tem precedência sobre tarefas nunca iniciadas: reiniciar sem essa opção permite apenas trabalho local naquele portal, mesmo para casos ainda não consultados. Sem interrupção de portal registrada, etapas nunca iniciadas podem continuar normalmente. Com `--tentar-pendentes`, fazer uma nova verificação pública; se o impedimento persistir, interromper novamente antes dos demais casos.

Cada conjunto de documentos/entidades gera uma versão de extração imutável em `extracoes/<hash>/`. Acrescentar documentos não muda o ranking. Levar revisão a uma nova versão somente quando CNJ, identidade completa da entidade, ocorrência, hashes e metadados relevantes permanecerem iguais. Alteração exige nova revisão; histórico permanece disponível. Reutilizar trava e publicação recuperável, preservando a última saída íntegra em falhas.

## Saída e comando pretendido

```bash
.venv/bin/python -m guicredito.localizacoes lote \
  --planilha saida/ARQUIVO_DA_RODADA.xlsx \
  --top 30 \
  --saida saida/localizacoes/top30_rodada
```

`--documentos-fornecidos caminho/manifesto.json` acrescenta a seleção local explícita; `--cache caminho/indice.json` reutiliza aquisições verificadas, sem varrer todas as pastas do usuário. Os arquivos reais ficam em `dados/` e `saida/`.

Um relatório consolidado apresenta: posição/score original; CNJ; cobertura de consulta; documentos disponíveis/lidos; local processual; município/UF do imóvel; endereço da parte apenas quando extraído de documento fornecido; fonte/data; divergências; próxima ação. Deve incluir os 30 casos mesmo se nenhum documento for acessível. Planilha/HTML detalhados do extrator ficam vinculados à versão de extração.

## Conclusão da entrega

Teste integrado com 35 casos fictícios seleciona os 30 corretos, preserva ranking e originais, passa pelos estados de bloqueio/ausência e retoma sem duplicar consultas nem perder revisão. Validação real começa com três casos da planilha explicitamente escolhida; só expande aos 30 se o caminho público e seus limites forem compatíveis. Captcha ou acesso restrito tornam a cobertura parcial, nunca sucesso fictício. OCR, consulta residencial externa e acesso autenticado não fazem parte desta entrega.

Revisão de viabilidade concluída em 29/11/2026: as duas lacunas apontadas foram resolvidas por regras explícitas de precedência da origem externa e de persistência da interrupção do portal. São escolhas técnicas propostas; o escopo continua sendo planejamento.
