# Integração Top 30 e documentos — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Selecionar os 30 maiores scores, consultar fontes processuais acessíveis e executar extração de localizações conforme a origem, com cobertura e retomada.

**Architecture:** Nova orquestração em `guicredito.localizacoes`, reaproveitando consultas individuais de `aprofundamento` e o extrator offline. Seleção imutável, aquisição por documento, versões de extração e relatório consolidado mantêm os contratos existentes.

**Tech Stack:** Python ≥3.12, dataclasses, openpyxl, cliente HTTP existente e pypdf para PDFs textuais. Não instalar dependências durante o planejamento.

**Spec:** [Desenho, limites e decisões propostas](../specs/2026-11-29-top30-documentos-localizacoes-design.md).

Status: comando `lote` implementado, revisado e validado com 173 testes de localizações/aprofundamento. Piloto real de 30 casos concluído: 29 capas/movimentações, um não localizado, 19 municípios processuais, zero documentos individuais. A aquisição individual real continua pendente de rota comprovada e está desabilitada no cliente real. [Cobertura](../../VALIDACAO_FONTES_LOCALIZACOES.md).

## Global Constraints

- Preservar score, posição, planilha original e seleção dos até 30 casos; não repor bloqueados pelo 31º.
- Endereço informado em documento não confirma residência atual. Não buscar endereço residencial de PF em fontes externas.
- Aquisição externa produz localização processual e município/UF de imóveis; extração pessoal detalhada somente de documentos fornecidos. Cache não muda a origem.
- Não contornar login, certificado, captcha, bloqueios ou limites do portal; não prometer pasta digital acessível.
- Não inferir município da parte ou do imóvel a partir do foro; não unir entidades por nome entre CNJs.
- Guardar hash, origem, vínculo CNJ e datas separadas; dados reais fora do Git.
- PDF textual com limite; PDF/imagem sem texto fica pendente. OCR e conector eproc autenticado ficam fora.
- Manter o limite legado de dez casos no comando de aprofundamento; orquestrar consultas individuais, sem fracionamento para contornar restrições.

## Review Focus

1. Planilha reordenada, fórmulas e duplicatas: seleção por score real, erro antes de rede se houver conflito — Task 1.
2. Capa contém link de processo relacionado ou PDF retorna login com HTTP 200: não tratar como documento do caso — Tasks 2 e 3.
3. Um download externo é salvo em TXT e reimportado pelo lote: não perder origem nem habilitar extração residencial — Tasks 3 e 4.
4. Nova fonte altera entidade ou atribuição, mantendo texto parecido: não transferir revisão incorretamente — Task 5.
5. Bloqueio no caso 7 e falha na publicação: preservar seis consultas anteriores, 23 não consultados e último relatório íntegro — Tasks 5 e 6.

## Estrutura e contratos

Novos arquivos em `src/guicredito/localizacoes/`: `selecao.py`, `aquisicao_modelos.py`, `coleta.py`, `documentos.py`, `preparacao.py`, `estado_lote.py`, `lote.py`, `relatorio_lote.py`.

Alterar `__main__.py` para adicionar `lote`; estender modelos/entrada/extração para origem e escopo, sem alterar o comportamento do comando local atual. Alterar `pyproject.toml` somente na implementação do leitor PDF. Testes correspondentes em `tests/localizacoes/`.

Contratos de `aquisicao_modelos.py`:

- `CasoSelecionado(cnj, score, posicao_original, ordem_lote, versao_score)`.
- `SelecaoLote(id, planilha, sha256_planilha, selecionado_em, casos: tuple[CasoSelecionado,...])`.
- `DocumentoAdquirido(id, cnj, origem, tipo, caminho_bruto, sha256_bruto, url, recurso_id, vinculo_cnj, data_documento, coletado_em)`; origem `tribunal_publico` ou `fornecido_usuario`.
- `ResultadoColeta(caso, estado, documentos, pendencias, interromper_portal)` e `TextoDocumental(documento, caminho_texto, sha256_texto, paginas, estado_leitura)`.
- `Preparacao(manifesto: Path, documentos, pendencias)`; versões locais apontam para originais e mantêm os dois hashes. IDs estáveis derivam de CNJ+recurso+origem; ocorrência considera conteúdo/metadados/entidade.

### Task 1: Selecionar os 30 maiores scores

**Files:** criar `selecao.py`, `aquisicao_modelos.py`, `tests/localizacoes/test_selecao.py`.

**Interface:** `selecionar_top(planilha: Path, top: int = 30) -> SelecaoLote`; intervalo aceito de 1 a 30 nesta entrega.

- [x] Criar teste com 35 linhas embaralhadas: retornar 30 CNJs únicos, ordenados por `(-Pontos, #, CNJ)`, com score/posição originais. Testar empate, sete disponíveis, duplicata idêntica, conflito, valor não finito, fórmula, cabeçalho duplicado e CNJ inválido. Arquivo original deve manter hash.
- [x] Executar `pytest tests/localizacoes/test_selecao.py -q`; esperado: falha por interface ausente.
- [x] Implementar seleção com aba `Casos`, colunas por nome e versão/hash de origem. Validação integral precede aquisição; duplicatas idênticas geram observação.
- [x] Executar o mesmo comando; esperado: todos passam, nenhuma chamada HTTP.

### Task 2: Coletar capa e descobrir documentos públicos

**Files:** criar `coleta.py`, `tests/localizacoes/test_coleta.py`; consultar `aprofundamento/{cliente,fluxo,pagina}.py` como dependências. Evidência de capacidade em `docs/VALIDACAO_FONTES_LOCALIZACOES.md`, criada durante execução.

**Interfaces:** `coletar_caso(caso: CasoSelecionado, cliente, destino: Path) -> ResultadoColeta`; `descobrir_documentos(html: str, cnj: str, url: str) -> tuple[dict,...]` retorna somente recurso, tipo, vínculo e URL explicitamente reconhecidos.

- [x] Escrever testes com transporte simulado: capa reconhecida, movimentações parciais, documento público, link de processo relacionado, captcha/login, migração eproc, layout desconhecido e CNJ divergente. Documento inacessível não significa inexistência de endereço ou bem.
- [x] Executar `pytest tests/localizacoes/test_coleta.py -q`; esperado: RED.
- [x] Reutilizar `consultar_caso` e seu registro de evidência. Registrar no adaptador o estado de cada recurso e sua proveniência. Não invocar `rodar` com 30 nem alterar seu limite.
- [x] Validar quais links/endpoints e tipos o acesso público realmente oferece, começando por consulta avulsa sem coleta residencial. Registrar capacidades/impedimentos; só habilitar regras de download comprovadas. Se nenhum documento público for acessível, retornar `sem_documentos_publicos`/`acesso_restrito`, mantendo importação local disponível. Eproc permanece pendente até validação própria.
- [x] Executar os testes da tarefa e `tests/aprofundamento`; esperado: GREEN e contratos legados mantidos.

### Task 3: Baixar e converter documentos com rastreabilidade

**Files:** criar `documentos.py`, `tests/localizacoes/test_documentos.py`; alterar `pyproject.toml` com extra opcional `documentos` para pypdf, versão compatível fixada após teste do SDK do projeto.

**Interfaces:** `baixar_documento(recurso: dict, cliente, destino: Path) -> DocumentoAdquirido`; `converter_documento(documento: DocumentoAdquirido, destino: Path) -> TextoDocumental`.

- [x] Testar HTML textual, PDF textual com duas páginas, imagem/PDF sem texto, PDF protegido, HTML de login disfarçado de PDF, tamanho acima de 20 MB, tempo de conversão excedido, redirecionamento inesperado e CNJ conflitante.
- [x] Executar `pytest tests/localizacoes/test_documentos.py -q`; esperado: RED.
- [x] Implementar download restrito aos destinos observados na Task 2, hash bruto, conversão HTML preservando blocos e PDF por página em processo separado (60 segundos, 200 páginas). Não incluir OCR nem executar anexos/scripts. Ausência da dependência opcional deve gerar mensagem de instalação clara.
- [x] Preservar `origem` após conversão, JSON intermediário e leitura do cache. Datas e vínculo técnico não podem ser inventados no texto para vencer validação do CNJ.
- [x] Executar os testes; esperado: GREEN, todos os formatos/limites produzem estado explícito.

### Task 4: Preparar e executar extração conforme a origem

**Files:** criar `preparacao.py`, `tests/localizacoes/test_preparacao.py`; alterar `modelos.py`, `entrada.py`, `extracao.py`, `relatorio.py` e testes existentes quando necessário.

**Interface:** `preparar_extracao(selecao: SelecaoLote, textos: tuple[TextoDocumental,...], documentos_fornecidos: Path | None, destino: Path) -> Preparacao`.

- [x] Testar geração automática de entidades e manifesto; partes e imóveis sem identidade suficiente ficam pendentes. Conferir dois devedores, advogado, espólio/representante, cartórios distintos e ausência de número no texto com vínculo técnico verificável.
- [x] Testar que origem externa só produz localização processual e município/UF do imóvel; endereço residencial não aparece em ocorrência, trecho, log ou relatório. Arquivo reapresentado em `--documentos-fornecidos`, com hash bruto/textual conhecido ou só espaços alterados, continua externo e registra conflito. Documentos locais novos explicitamente fornecidos mantêm extração detalhada existente.
- [x] Executar `pytest tests/localizacoes/test_preparacao.py -q`; esperado: RED.
- [x] Implementar adaptador sem nomes/CPFs como chaves entre processos. Índice de proveniência restrito ao lote e aos caches indicados, com hashes bruto, textual e textual com espaços normalizados; origem externa conhecida prevalece sobre declaração conflitante. Reutilizar apenas extração de partes de campos reconhecidos; não chamar fluxo de contatos nem pesquisa nominal. Para documentos públicos, limitar também conteúdo exibido, não só campos estruturados.
- [x] Alimentar o extrator com fontes dentro de pasta própria e trilha até o bruto original; cabeçalho conflitante sempre recusa atribuição.
- [x] Executar `pytest tests/localizacoes -q`; esperado: GREEN, fluxo local atual preservado.

### Task 5: Orquestrar, retomar e preservar revisões

**Files:** criar `estado_lote.py`, `lote.py`, `tests/localizacoes/test_lote.py`; estender CLI em `__main__.py`.

**Interface:** `rodar_lote(planilha: Path, saida: Path, *, top: int = 30, documentos_fornecidos: Path | None = None, cache: Path | None = None, tentar_pendentes: bool = False, cliente=None) -> Path`.

- [x] Testar o fluxo seleção→coleta→conversão→extração com 30 casos; bloqueio no sétimo impede requisições posteriores e deixa todos os casos no estado. Interrupção local não rebaixa consultas concluídas. Não completar com caso 31.
- [x] Testar reexecução sem novas requisições para recursos íntegros; cache com hash/CNJ errado, troca da planilha, duas gravações simultâneas, falha de publicação, acréscimo de documento e mudança de entidade após revisão. Após bloqueio, reiniciar sem `--tentar-pendentes` não consulta nem os casos nunca iniciados; com a opção, um captcha persistente interrompe antes dos demais casos.
- [x] Executar `pytest tests/localizacoes/test_lote.py -q`; esperado: RED.
- [x] Implementar `selecao.json` congelado, `estado.json` por recurso e `extracoes/<hash>/`. Usar versões porque o extrator atual recusa mudança na composição do lote. Transferir revisão só quando evidência e atribuição forem idênticas; preservar histórico inativo.
- [x] Requisições sequenciais com cinco segundos de intervalo, máximo 300/lote, oito documentos/caso. Persistir interrupção de portal em `estado.json`; ela vale para o lote inteiro e precede a retomada de tarefas nunca iniciadas. Não retentar pendências silenciosamente; `--tentar-pendentes` permite uma verificação pública nova antes de prosseguir.
- [x] Adicionar `lote --planilha ... --top 30 --saida ...` e opções descritas no contrato. Manter `processar`/`revisar` existentes. Testar erros de parâmetros antes de rede.
- [x] Executar testes da tarefa e CLI; esperado: GREEN.

### Task 6: Relatório, documentação e validação final

**Files:** criar `relatorio_lote.py`, `tests/localizacoes/test_relatorio_lote.py`; atualizar `READING_LOCALIZACOES.md`, `COMANDOS_GUICREDITO.md`, `CHECKPOINTS_REUNIAO.md`.

**Interface:** `exportar_lote(selecao: SelecaoLote, estado: dict, destino: Path) -> Path` retorna `relatorio.html` e grava `top30_localizacoes.xlsx`.

- [x] Testar 30 linhas mesmo sem documento; score/posição original, cobertura separada de extração, pendência e próxima ação por caso. Linkar detalhe da versão atual, mantendo histórico; HTML escapado, Excel sem fórmulas externas.
- [x] Executar `pytest tests/localizacoes/test_relatorio_lote.py -q`; esperado: RED. Implementar relatório e executar novamente; esperado: GREEN.
- [x] Testar integração completa com 35 candidatos fictícios e pelo menos uma fonte adquirida convertida (além de capa). Se a fonte real não expuser documentos, relatar precisamente essa limitação.
- [x] Consultar o SDK configurado antes de rodar `.venv/bin/python -m pytest tests fundos_npl/tests -q`; esperado: suíte completa verde. Fazer revisão independente dos pontos de Review Focus e corrigir regressões.
- [x] Piloto real: o usuário indica a planilha; começar pelos três primeiros e registrar cobertura, sem buscar residência particular. Expandir até os 30 somente se o acesso observado permitir; bloqueio mantém os demais pendentes.
- [x] Atualizar checkpoints conforme cada entrega comprovada. Selecionar 30, consultar capas, obter documentos e extrair localizações são quatro resultados diferentes; não marcar todos por existir um relatório.

## Como ficaria o uso

```bash
.venv/bin/python -m guicredito.localizacoes lote \
  --planilha saida/casos_djen_2026-11-12_a_2026-11-29.xlsx \
  --top 30 \
  --saida saida/localizacoes/top30_20261129
```

Comando implementado e executado com a planilha indicada pelo usuário. Repetir reaproveita o cache íntegro; não força consultas restritas nem converte ausência de acesso em ausência de bem.
