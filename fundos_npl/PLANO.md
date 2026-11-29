# Rastreamento dos fundos NPL — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Descobrir e acompanhar os processos dos cinco fundos, com eventos, fontes e cobertura verificável.

**Architecture:** Frente independente em `fundos_npl/`. Cadastro dos fundos e planilha alimentam uma base SQLite; conectores acrescentam publicações e observações; classificação versionada e relatório mostram casos, mudanças e pendências. A descoberta no DJEN e o detalhamento nos tribunais têm estados separados.

**Tech Stack:** Python >=3.12, biblioteca padrão (`sqlite3`, `urllib`, `json`, `hashlib`), `openpyxl>=3.1`, `certifi`, `pytest>=8`.

**Spec:** [DESENHO.md](DESENHO.md), incluindo cadastro dos fundos, fontes e regras de cobertura. Plano autorizado e implementado em 29/11/2026. [Resultado](RESULTADO_PILOTO.md).

## Estado de execução

- [x] Tarefa 1: contratos DJEN/e-SAJ verificados; limitações registradas.
- [x] Tarefa 2: cinco fundos; 1.663 linhas importadas e reconciliadas.
- [x] Tarefa 3: evidências, versões, revisões e checkpoints persistidos.
- [x] Tarefa 4: descoberta e publicações por CNJ, paginação, orçamento e retomada.
- [x] Tarefa 5: detalhe e-SAJ; demais sistemas explicitamente pendentes.
- [x] Tarefa 6: eventos com trecho/versão, incertezas e revisão preservada.
- [x] Tarefa 7: comandos, fila, comparação de rodadas, Excel e HTML.
- [x] Tarefa 8: piloto real de 50 casos, conferência assistida e regressões.

O roteiro abaixo preserva o planejamento original, inclusive nomes de arquivos e checklists de desenvolvimento. O estado verificado está acima e no [registro de execução](EXECUCAO.md). Os testes foram consolidados em sete arquivos, com 55 casos. A conferência é assistida e limitada a trechos, sem revisão humana integral. A inspeção visual foi tentada, mas o host do navegador estava indisponível; estrutura e conteúdo foram verificados nos arquivos. Commits intermediários por etapa foram dispensados para isolar o trabalho concorrente.

## Restrições globais

- Todos os arquivos novos ficam em `fundos_npl/`; não alterar score nem comandos atuais.
- Cadastrar os cinco CNPJs e variantes da tabela do desenho. Valores numéricos de CNPJ são proibidos.
- Importar Acordos, A conferir e Tratativas; preservar 1.663 linhas como registros aceitos ou pendentes, sem assumir que são o acervo inteiro.
- Período histórico inicial: 01/01/2025 até D-1. Incremental: sobreposição de 7 dias corridos; reconciliação mensal dos 90 anteriores.
- Uma requisição por vez por fonte, intervalo de 5 segundos, timeout de 30 segundos, sem retry automático na primeira versão.
- Até 100 consultas de detalhe por execução. O teto deixa fila explícita e não corta o cadastro de casos.
- Reservar 50 detalhes para os casos consultáveis mais atrasados e 50 para publicação nova; redistribuir sobra. Até 500 requisições DJEN por rodada, com retomada e revezamento. Frequência diária não significa cobertura diária completa.
- Não avançar cursores sobre intervalos falhos/parciais. Não apagar evidência por ausência em busca posterior.
- Dados em `fundos_npl/dados/` e relatórios em `fundos_npl/saida/`, fora do git. Fixtures usam nomes fictícios; o cadastro público dos fundos pode ser versionado.
- Nenhum login, serviço pago, agenda, envio de mensagem ou busca por outros créditos é criado nesta implementação.
- Antes de cada comando Python, obter o ambiente via `get_python_environment`, conforme skill do PyCharm. Nos comandos abaixo, `<PYTHON_DO_PROJETO>` significa exatamente o executável retornado, não `python` do PATH.

## Foco da revisão

1. Fundo homônimo ou número romano parecido: conflito de CNPJ não pode virar vínculo confirmado (tarefa 2).
2. Mesmo CNJ em mais de um fundo, tribunal de publicação ou sistema: preservar fontes sem inflar processos distintos (tarefas 2–3).
3. Retificação, cancelamento ou evento publicado com atraso: histórico preservado e visão atual recalculada (tarefas 3 e 6).
4. SC1 com paginação extensa, ordenação instável ou teto da fonte: detectar incompletude, não concluir silenciosamente (tarefas 1 e 4).
5. Texto com pedido e decisão, negativa ou citação de terceiro: classificar a evidência local correta e manter ambiguidade quando necessário (tarefa 6).

## Ordem e entregas

| Marco | Tarefas | Resultado verificável |
| --- | --- | --- |
| Acessos e base | 1–3 | Contratos de fontes registrados, cinco fundos cadastrados e planilha reconciliada |
| Descoberta e detalhe | 4–5 | Casos encontrados, consultas rastreáveis e pendências de cobertura |
| Acompanhamento | 6–7 | Histórico de eventos e comparação entre rodadas, com Excel |
| Piloto | 8 | Revisão de 50 casos, reexecução sem duplicação e falhas recuperáveis |

Não há estimativa fechada de duração da coleta: medir páginas, tamanho das respostas, tempo e bloqueios na tarefa 1. Processos listados na planilha não equivalem a número de requisições.

## Mapa dos arquivos planejados

| Arquivo | Responsabilidade |
| --- | --- |
| `fontes.md`, `contratos_fontes.json` | Evidência da verificação de acesso e capacidades por fonte |
| `cadastro.json`, `cadastro.py` | Identidade dos fundos e variantes com origem |
| `modelos.py`, `identidade.py` | Registros comuns, validação de identificadores e vínculo com o fundo |
| `entrada.py` | Importação da planilha com origem e hyperlinks |
| `estado.py` | SQLite, evidências versionadas, consultas e checkpoints |
| `http.py`, `descoberta.py` | Transporte, planejamento das buscas e paginação |
| `fontes/djen.py`, `fontes/esaj.py`, `fontes/roteamento.py` | Contratos de cada fonte e encaminhamento de processos |
| `eventos.py` | Extração de eventos e cronologia verificável |
| `fluxo.py`, `relatorio.py`, `__main__.py` | Execução, comparação de rodadas, Excel e comandos |
| `tests/` | Testes offline e fixtures sanitizadas dos contratos |

`__init__.py` e `.gitignore` locais são criados quando os primeiros arquivos executáveis forem implementados. Não criar módulos vazios para funcionalidades futuras.

## Tarefa 1 — Verificar os contratos de consulta

**Arquivos:** criar `fundos_npl/fontes.md`, `fundos_npl/contratos_fontes.json`, `fundos_npl/tests/fixtures/fontes/`.

**Interfaces:** produzir um contrato por fonte com `id`, `verificado_em`, `url_base`, `capacidades`, `campos`, `paginacao`, `limites_observados`, `criterio_fim`, `estados_de_falha` e referências às amostras. Capacidades distinguem pesquisa por nome, documento, processo e leitura de movimentos. Nenhum endpoint de produção deve ser inventado pelo implementador.

- [ ] Verificar no portal e nas respostas públicas a busca DJEN por nome e por processo; registrar parâmetros exatos de data, tribunal, paginação, ID, retificação/cancelamento quando disponíveis e critério de exaustão.
- [ ] Fazer uma consulta pequena por fundo em janela de 7 dias. Para SC1, testar também uma janela capaz de revelar paginação. Não interpretar zero nessa semana como ausência histórica de processos.
- [ ] Conferir consulta TJSP por CNPJ e por CNJ, incluindo uma consulta unificada e encaminhamento e-SAJ/eproc. Registrar acessos indisponíveis sem contornar desafios.
- [ ] Salvar respostas reais em `dados/validacao_fontes/`. Criar fixtures sanitizadas correspondentes, sem dados reais de pessoas físicas, para os testes posteriores.
- [ ] Documentar o limite superior observado, paginação repetida, diferenças de ordenação e se é possível dividir a consulta por dia. Se o teto não puder ser resolvido, o contrato exige estado `parcial`.
- [ ] Definir a rota viável: busca direcionada verificada; ou cadernos de tribunais/dias explicitamente escolhidos; ou importação e relatório com fonte bloqueada. Atualizar o desenho e este plano apenas com evidência. A indisponibilidade de uma fonte não autoriza anunciar cobertura equivalente por outra.

**Verificação:** o documento permite reproduzir uma resposta e reconhecer fim, vazio, parcial e bloqueio sem adivinhar. Não há teste de produto nesta tarefa de validação; fixtures e critérios serão exercitados na tarefa 4. Registrar esse marco num commit só de documentação/fixtures sanitizadas.

## Tarefa 2 — Cadastrar fundos e importar a planilha

**Arquivos:** criar `fundos_npl/{__init__.py,.gitignore,cadastro.json,cadastro.py,identidade.py,modelos.py,entrada.py}` e `fundos_npl/tests/test_entrada.py`, `test_identidade.py`.

**Interfaces:**

- `Fundo(id: str, nome: str, cnpj: str, variantes: tuple[Variante, ...])`; `Variante(texto: str, origem: str, ampla: bool, validada: bool)`.
- `RegistroImportado(fundo_id: str, processo_original: str, cnj: str | None, aba: str, linha: int, valores: dict, hyperlinks: dict[str, str], pendencias: tuple[str, ...])`.
- `ResultadoImportacao(arquivo_sha256: str, registros: tuple[RegistroImportado, ...])`.
- `ler_cadastro(caminho: Path) -> tuple[Fundo, ...]`; `normalizar_cnj(valor: str) -> str` valida formato nacional e dígitos ou lança `ValueError`.
- `ler_planilha(caminho: Path, fundos: tuple[Fundo, ...]) -> ResultadoImportacao` não faz rede e não modifica a entrada.
- `Parte(nome: str, documento: str | None, papel: str | None)` mantém nome e documento associados. `vincular_fundo(fundo: Fundo, partes: tuple[Parte, ...], texto: str) -> str`, com saídas `documental`, `nominal`, `pendente`, `sem_correspondencia`. Documento conflitante pertence à parte candidata, não a qualquer outra parte da lista.

- [ ] Escrever testes com planilha sintética: três abas, data/valor vazios, hyperlinks, CNJ de outro estado, CNJ inválido, fundo desconhecido, conflito de documento e original intacto. Asserções centrais: `aceitos + pendentes == linhas_lidas`, `cnpj` é string, `origem.aba/linha` preservada; fundo desconhecido vira pendência, não associação presumida.
- [ ] Acrescentar `test_alternative_assets_i_nao_casa_ii`, `test_cf_isolado_nao_confirma` e `test_mesmo_cnj_dois_fundos_preserva_vinculos`. Testar correspondência de nome sem acentos e diferença entre termo amplo no texto e nome em parte estruturada.
- [ ] Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests/test_entrada.py fundos_npl/tests/test_identidade.py -q`; confirmar falha pelo comportamento ausente.
- [ ] Implementar cadastro e importação. Não criar uma coluna de devedor confirmado a partir de `Outras partes`. Para observações sem data, manter `None`.
- [ ] Reexecutar os testes até passar e conferir localmente a planilha real: 5 fundos, 1.663 linhas, contagem de aceitas/pendentes por aba, arquivo original preservado. Commit apenas do código, cadastro e testes sintéticos.

## Tarefa 3 — Guardar evidências e progresso sem duplicar

**Arquivos:** criar `fundos_npl/estado.py`, ampliar `modelos.py`, criar `tests/test_estado.py`.

**Interfaces:**

- `Evidencia(fonte: str, chave: str, versao: str, cnj: str | None, dados: dict, bruto_sha256: str, coletada_em: datetime, cancelada: bool)`; datas de ato e publicação ficam em campos separados de `dados`.
- `Consulta(chave: str, fonte: str, fundo_id: str | None, parametros: dict, inicio: date | None, fim: date | None, cursor: str | None, estado: str, motivo: str | None)`; estados `pendente`, `em_andamento`, `concluida`, `parcial`, `bloqueada`, `erro`.
- `Repositorio(caminho: Path)` expõe `importar(resultado: ResultadoImportacao) -> dict[str, int]`, `salvar_pagina(consulta: Consulta, evidencias: tuple[Evidencia, ...], bruto: bytes) -> None`, `consultas_pendentes() -> tuple[Consulta, ...]` e `evidencias_atuais(cnj: str) -> tuple[Evidencia, ...]`.

- [ ] Testar importação repetida (`novos == 0` na segunda), mesmo CNJ associado a dois fundos (`processos == 1`, `vinculos == 2`) e nova versão do mesmo documento (`documentos == 1`, `versoes == 2`).
- [ ] Testar falha entre gravação e avanço do cursor: retomada não perde página nem duplica evidência. Arquivo bruto é gravado atomicamente antes da transação que referencia seu hash; órfão de falha é reaproveitável.
- [ ] Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests/test_estado.py -q` e confirmar falhas; implementar tabelas, índices únicos e transações.
- [ ] Testar cancelamento explícito com preservação histórica e ausência em nova busca sem apagar dados. Reexecução do mesmo arquivo com nova versão do importador cria rastreio de processamento, não uma nova origem independente.
- [ ] Rodar os testes da tarefa e confirmar PASS. Conferir arquivos de dados ignorados pelo git; commit de código e testes.

## Tarefa 4 — Descobrir processos e coletar publicações

**Arquivos:** criar `fundos_npl/http.py`, `descoberta.py`, `fontes/__init__.py`, `fontes/djen.py`, `tests/test_descoberta.py`, `tests/test_djen.py`.

**Interfaces:**

- `Pagina(evidencias: tuple[Evidencia, ...], bruto: bytes, proximo_cursor: str | None, total: int | None, estado: str, motivo: str | None)`; estado descreve sucesso, limite ou falha, sem usar página vazia como prova universal de exaustão.
- `FonteDjen.consultar(consulta: Consulta) -> Pagina`, conforme contrato da tarefa 1.
- `planejar_buscas(fundos: tuple[Fundo, ...], inicio: date, fim: date, contratos: dict) -> tuple[Consulta, ...]`.
- `coletar(consultas: tuple[Consulta, ...], fonte: FonteDjen, repositorio: Repositorio, limite_requisicoes: int = 500) -> dict[str, int]`.

- [ ] Com fixtures da tarefa 1, testar duas páginas com duplicatas, intervalo vazio concluído, erro na página 2, cursor repetido e resultado limitado. Asserções: repetir páginas não aumenta a base; falha não torna o intervalo concluído; teto gera subdivisão ou estado parcial, nunca omissão silenciosa.
- [ ] Testar sobreposição temporal e captura do mesmo processo por dois aliases. Testar que ausência do nome do fundo em uma nova publicação não impede guardar o evento de um CNJ já acompanhado.
- [ ] Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests/test_descoberta.py fundos_npl/tests/test_djen.py -q`; confirmar falha, então implementar transporte e conector segundo o contrato observado.
- [ ] Implementar particionamento mês/dia, consulta por CNJ conhecido e persistência por página. Congelar o fim em D-1 durante a rodada. Se a fonte não garantir ordenação estável, registrar a limitação e usar reconciliação, sem alegar instantâneo exaustivo.
- [ ] Testar orçamento com `limite_requisicoes=2`: exatamente duas requisições, cursor restante preservado, consulta parcial e próximo fundo atendido no revezamento. Retomar consulta por CNJ sem perder a associação aos fundos participantes.
- [ ] Testar 401/403/429/captcha/layout desconhecido: uma fonte é suspensa sem retry, dados já coletados persistem. Passar testes e commit. Não disparar carga histórica ampla neste marco.

## Tarefa 5 — Conferir capas e movimentações nos tribunais

**Arquivos:** criar `fundos_npl/fontes/esaj.py`, `fontes/roteamento.py`, `tests/test_tribunais.py`.

**Interfaces:**

- `ConsultaDetalhe(cnj: str, fonte: str, url: str | None, motivo: str | None)`.
- `rotear(cnj: str, evidencias: tuple[Evidencia, ...], contratos: dict) -> ConsultaDetalhe` usa CNJ, instância e informação explícita do sistema, nunca só a coluna Tribunal da planilha.
- `FonteEsaj.consultar(detalhe: ConsultaDetalhe) -> Pagina`; o registro de capa é uma evidência versionada. Consulta por CNPJ, se verificada, expõe `FonteEsaj.descobrir(consulta: Consulta) -> Pagina`.

- [ ] Testar detalhes e-SAJ, migração para eproc, portal bloqueado, consulta sem dados de situação e notícia STJ com número de origem TJSP. Asserções: `conferir_eproc` permanece pendência; situação ausente não vira ativo; publicação em tribunal superior não muda a identidade do CNJ.
- [ ] Testar busca por CNPJ que atinge teto: particionar por foro somente se contrato validado permitir enumeração de foros e paginação; caso contrário registrar parcial.
- [ ] Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests/test_tribunais.py -q`; confirmar falhas e implementar somente capacidades verificadas. Reaproveitar parsers antigos por adaptação, sem enfraquecer controles de destino do cliente existente.
- [ ] Preservar nomes e papéis originais. Um fundo no polo passivo de embargos não se torna automaticamente devedor. Recursos/incidentes são relacionados somente por referência explícita.
- [ ] Passar testes, conferir que falha numa fonte não impede coleta de outra, e commit. eproc/TJSC/TJPR sem contrato implementado aparecem como cobertura pendente.

## Tarefa 6 — Extrair eventos e interpretar a sequência

**Arquivos:** criar `fundos_npl/eventos.py`, `tests/test_eventos.py`; ampliar `modelos.py` e `estado.py`.

**Interfaces:**

- `Evento(id: str, evidencia_chave: str, evidencia_versao: str, regra_versao: str, cnj: str, tipo: str, data_ato: date | None, data_publicacao: date | None, trecho: str, estado: str)`; estados `detectado`, `a_conferir`, `confirmado`, `invalidado`.
- `classificar(evidencia: Evidencia, regra_versao: str) -> tuple[Evento, ...]` usa os tipos definidos no desenho. `confirmado` é reservado à revisão registrada; regra automática produz `detectado` ou `a_conferir`.
- `resumir_eventos(eventos: tuple[Evento, ...]) -> dict` retorna fatos cronológicos com suas evidências e incertezas, sem score. `registrar_revisao(evento_id: str, decisao: str, motivo: str, revisado_em: datetime) -> None` persiste anotação independente.

- [ ] Escrever testes: homologação real; mero pedido; pedido seguido de decisão homologatória; negativa; acordo de terceiro/jurisprudência; pagamento parcial; quitação explícita; arquivamento sem pagamento; acordo antigo seguido de descumprimento; ordem indeterminada.
- [ ] Fixar asserções: `pedido` não implica `acordo_homologado`; palavra `pedido` em outro trecho não apaga homologação; `arquivamento` não cria `quitacao_confirmada`; descumprimento posterior continua visível; datas ausentes não ganham data fictícia.
- [ ] Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests/test_eventos.py -q`; confirmar falhas e implementar regras com trechos e versão. Não reutilizar diretamente `historico.marcas.marcar` como prova de atividade ou pagamento.
- [ ] Testar retificação/cancelamento: eventos derivados da versão substituída saem da visão atual, histórico e revisão humana permanecem ligados à versão original; correção humana não migra silenciosamente para conteúdo alterado.
- [ ] Testar precedência da revisão: regra nova no mesmo conteúdo não desfaz a decisão humana; conteúdo novo fica a conferir; cancelamento explícito invalida a visão atual mesmo após aprovação. Identificar revisão por evidência/conteúdo, tipo e trecho, além do ID de ocorrência, para sobreviver à mudança de versão da regra.
- [ ] Testar a mesma homologação em três fontes: três observações rastreáveis, um processo no indicador de homologação e um destaque agrupado por processo/tipo. Não estimar número de acordos distintos quando não houver relação explícita entre as evidências.
- [ ] Reexecutar testes até PASS e commit. Manter classificações importadas da planilha separadas das novas extrações.

## Tarefa 7 — Executar rodadas e entregar o acompanhamento

**Arquivos:** criar `fundos_npl/fluxo.py`, `relatorio.py`, `__main__.py`, `tests/test_fluxo.py`, `tests/test_relatorio.py`, `tests/test_cli.py`.

**Interfaces:**

- `ConfigRodada(acao: str, inicio: date | None, fim: date | None, limite_detalhes: int, limite_buscas: int, pasta: Path)`; padrões `limite_detalhes=100` e `limite_buscas=500`.
- `executar(config: ConfigRodada, repositorio: Repositorio, fontes: dict) -> dict` devolve contagens e cobertura por fonte/fundo, ID da rodada e caminhos de saída.
- `exportar(repositorio: Repositorio, rodada_id: str, destino: Path) -> Path` gera `rastreamento.xlsx` com Resumo, Casos, Eventos e Cobertura.
- CLI planejada: `python -m fundos_npl importar --planilha ...`, `descobrir --inicio AAAA-MM-DD --fim AAAA-MM-DD`, `atualizar`, `reprocessar`, `exportar`. Estes comandos ainda não existem. `reprocessar` não faz rede.

- [ ] Escrever teste offline ponta a ponta com duas rodadas: primeiro cadastro; depois publicação nova, correção e falha parcial. Asserções: carga inicial não vira acontecimento judicial novo; repetição idêntica não gera mudanças; falha aparece na cobertura e não altera a última consulta bem-sucedida.
- [ ] Testar 100 detalhes por execução, sendo 50 reservados aos consultáveis mais atrasados e 50 a publicações novas; sobra redistribuída, CNJ único por rodada e revezamento entre fundos nos empates. Executar duas rodadas sintéticas com mais de 100 casos e entrada contínua de novidades; casos antigos continuam sendo atendidos. Fila restante e atraso ficam visíveis, sem promessa de cobertura semanal.
- [ ] Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests/test_fluxo.py fundos_npl/tests/test_relatorio.py fundos_npl/tests/test_cli.py -q`; confirmar falhas, implementar fluxo e CLI, e passar os testes.
- [ ] Implementar incremental de 7 dias e reconciliação de 90 dias quando estiver vencida a revisão mensal. Retomar intervalos incompletos antes de avançar seus próprios checkpoints. Mudanças com causas distintas usam os seis rótulos definidos no desenho.
- [ ] Gerar Excel sintético e conferir visualmente as quatro abas, links, datas, filtros, contagem de processos versus vínculos e ausência de zeros inventados para valores ausentes. Colunas de evidência legíveis, sem fórmulas vindas de texto externo. Commit de código/testes, nunca do relatório com dados reais.

## Tarefa 8 — Validar com os fundos reais e documentar a operação

**Arquivos:** atualizar `fundos_npl/README.md` e `fontes.md`; criar `fundos_npl/tests/test_aceite.py`. Evidências reais apenas em `fundos_npl/dados/piloto/` e `fundos_npl/saida/`.

**Interfaces:** consumir os comandos e relatórios da tarefa 7. Produzir relatório de piloto com contagens, tempos, cobertura, falsos positivos por tipo e limitações observadas.

- [ ] Completar teste offline de aceite: 5 fundos fictícios, múltiplas fontes, caso com dois vínculos, cancelamento, parada e retomada. Rodar `<PYTHON_DO_PROJETO> -m pytest fundos_npl/tests -q`; exigir PASS.
- [ ] Importar a planilha real e reconciliar 1.411 + 29 + 223 = 1.663 linhas. Verificar separadamente quantidade válida após normalização, pendências e vínculos; não ajustar os dados para forçar um total de válidos.
- [ ] Executar descoberta restrita a 7 dias para os cinco fundos, depois selecionar 10 registros por fundo para revisão, usando o procedimento do desenho. Registrar ausência de categorias/portais na amostra.
- [ ] Conferir manualmente vínculos e eventos dos 50 registros com as fontes acessíveis. Registrar todos os bloqueios; evento sem evidência suficiente continua a conferir. Ajustar regras, adicionar regressões sintéticas para os erros e reprocessar o cache.
- [ ] Repetir rodada e simular interrupção/retomada. Confirmar idempotência, invalidação correta e cobertura parcial honesta. Medir custo de requisições antes de ampliar o período histórico.
- [ ] Rodar uma vez `<PYTHON_DO_PROJETO> -m pytest tests fundos_npl/tests -q` para regressão do projeto; corrigir falhas relacionadas à mudança. Atualizar README com comandos efetivamente implementados, alcance por fonte e operação manual diária. Não agendar execução neste plano. Commit final somente de código, testes e documentação sem dados pessoais.

## Depois do piloto

Ampliar a descoberta ao período inicial definido, com retomada por intervalos. Acrescentar conectores de eproc, TJSC e TJPR conforme acesso verificado. Somente depois usar os devedores identificados para outra pesquisa de títulos, com definição própria de identidade e relação entre dívidas. A automação recorrente poderá ser configurada em uma tarefa posterior; aqui a frequência é uma proposta operacional.
