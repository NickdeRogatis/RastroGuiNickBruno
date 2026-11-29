# Fontes verificadas em 29/11/2026

## DJEN

Consulta pública: `https://comunicaapi.pje.jus.br/api/v1/comunicacao`.

Filtros verificados por respostas reais: `nomeParte`, `numeroProcesso`, `dataDisponibilizacaoInicio`, `dataDisponibilizacaoFim`, `pagina` (inicia em 1) e `itensPorPagina` (1, 2 e 100 testados). Resposta JSON com `status=success`, `count` e `items`. Publicações contêm ID, número CNJ, texto, data, tribunal, partes e link; também há `ativo`, `motivo_cancelamento` e `data_cancelamento`.

A busca MIRUNA, de 21 a 28/11/2026, retornou count=41. A consulta por número do processo da primeira resposta retornou count=17. A coleta posterior de sete dias completou paginação de SC1 com respostas de 100 itens e última página de 80. Esses resultados verificam o contrato observado, não uma garantia de ordenação estável ou cobertura integral do Judiciário.

Exaustão: o número de itens recebido deve corresponder ao restante declarado pela fonte. Página repetida, resposta menor que o contrato e inconsistência de total ficam parciais. O teto interno de 10.000 publicações por intervalo aciona subdivisão temporal; esse teto é escolha da aplicação, não limite atribuído à API. Uma consulta de um único dia que ultrapasse o teto permanece parcial.

Original preservado no cache por SHA-256. HTML do texto é convertido em texto para leitura, mas o JSON original permanece. Não foi demonstrado que a API devolva todos os cancelamentos históricos; ausência em nova consulta não cancela dados locais.

## TJSP/e-SAJ

Consulta pública por documento verificada: `cpopg/search.do`, `cbPesquisa=DOCPARTE`, `dadosConsulta.valorConsulta=<CNPJ>`, `cdForo=-1`. A consulta de Miruna retornou 185 processos e links de detalhe. Isso não deve ser comparado como variação de carteira aos 188 do levantamento recebido: são datas/fontes/condições de consulta distintas.

A consulta por número utiliza `NUMPROC` e o formato CNJ. A leitura de capa/movimentos usa os parsers públicos já existentes no projeto, com validação do número retornado. HTML bruto é salvo antes da extração. Movimentações da tabela de últimas movimentações ou de uma primeira página não são apresentadas como histórico completo.

eproc, segundo grau e outros tribunais não ganharam conectores de detalhe nesta versão. Seus casos continuam recebendo publicações DJEN e aparecem como pendências de detalhamento. O piloto não faz login, não resolve captcha nem tenta contornar bloqueio.

## Evidência e execução

As sondagens estão em `dados/validacao_fontes/`; respostas do programa em `dados/brutos/`; seleção, relatório e resumo em `saida/`. Essas pastas são ignoradas pelo git. Os CNPJs do cadastro vêm da planilha recebida e não substituem consulta cadastral atual.

As consultas de rede precisam rodar num ambiente que permita acesso a esses dois domínios. Na sessão de implementação, o sandbox local não resolvia DNS; a execução autorizada fora desse isolamento conectou normalmente. Erros de rede continuam registrados como falhas, nunca como zero processos.
