# Separação de localizações documentais — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Distinguir localização do processo, endereço atribuído ao devedor nos documentos fornecidos e localização descrita do imóvel, com evidências e pendências.

**Architecture:** Criar módulo local `guicredito.localizacoes`, que recebe uma seleção de processos e documentos fornecidos, classifica ocorrências e exporta relatório separado. Reutilizar CNJ, normalização e identidade das partes existentes. Preservar score, ranking e planilhas de origem; não acionar conectores, pesquisa nominal ou fornecedores de contatos.

**Tech Stack:** Python ≥3.12, dataclasses, JSON, hashlib, openpyxl e pytest. Sem nova dependência na primeira versão.

**Spec:** [Especificação e limites da informação](../specs/2026-11-29-localizacoes-documentais-design.md). Vinculado ao [checklist central](../../../CHECKPOINTS_REUNIAO.md), seções 2 e 3.

**Execução em 29/11/2026:** módulo e CLI implementados; revisão independente concluída e achados corrigidos com testes de regressão. Validação final: 72 testes do módulo; 838 no conjunto principal + fundos (783 + 55). Piloto fictício com 3 documentos legíveis e 13 ocorrências. Manual: [READING_LOCALIZACOES.md](../../../READING_LOCALIZACOES.md).

- [ ] Piloto com até dez processos reais: depende da seleção/fornecimento dos documentos pertinentes pelo usuário. Não incluído nas marcações de validação fictícia abaixo.

## Global Constraints

- Endereço informado nos autos não comprova residência atual.
- Trabalhar apenas com documentos locais fornecidos e selecionados pelo usuário; ausência de documento gera pendência, sem busca externa.
- Classificar separadamente processo, parte e imóvel. Endereço de advogado/credor/representante não é endereço do devedor.
- Não completar dados por geocodificação, consulta de CEP, busca por nome/CPF ou fontes externas.
- Conservar fonte, data do documento, data do evento quando expressa e data de importação separadamente.
- Não alterar score, elegibilidade, contatos ou seleções anteriores. Revisão documental não é confirmação presencial nem prova de residência atual.
- Dados reais e relatórios ficam em `dados/` e `saida/`, fora do Git; fixtures de testes usam pessoas e endereços fictícios.

## Review Focus

1. Cabeçalho/rodapé do advogado ou fórum aparece perto do nome do executado: não atribuir ao devedor — tarefa 3.
2. Processo na capital com parte no interior e imóvel em outra cidade: preservar as três localizações — tarefas 2 e 5.
3. Petição recente reproduz endereço antigo ou diligência negativa: não promover a residência atual — tarefa 4.
4. Dois devedores ou dois imóveis com nomes/números parecidos: não misturar entidades — tarefas 1, 3 e 4.
5. Documento sem endereço, imagem sem texto, CNJ divergente ou reimportação: registrar limitação/rejeitar vínculo indevido sem duplicar dados — tarefas 1 e 5.

## Diagnóstico do projeto

- `djen/modelos.py` guarda `Caso.comarca`, partes e eventos com `imovel_id`; não há modelo de endereço com finalidade, entidade e data.
- `djen/casos.py:comarca` converte qualquer órgão contendo “regional” em São Paulo. Isso é insuficiente para identificar município com segurança.
- `aprofundamento/pagina.py` extrai foro, vara, partes e movimentações quando presentes; não é um leitor de petição inicial nem comprova domicílio.
- `pessoas/entrada.py` já verifica CNJ/seleção e extrai partes; essa identidade pode ser reaproveitada. Seu módulo de contatos é independente e não será acionado.
- A planilha principal tem coluna “Comarca”, sem separação entre localização do processo, da parte e do imóvel.

## Entrega proposta

Comando implementado:

```bash
.venv/bin/python -m guicredito.localizacoes processar \
  --manifesto dados/localizacoes/entrada.json \
  --saida saida/localizacoes/lote_01
```

O manifesto lista CNJs selecionados, partes e documentos locais explicitamente fornecidos. Cada documento informa caminho relativo à pasta do manifesto, tipo, CNJ e data quando conhecida. Texto importado pode declarar página/seção. O usuário não precisa preencher um endereço esperado para que a extração funcione.

Saídas: `manifesto.json`, `ocorrencias.json`, `revisoes.json`, `localizacoes.xlsx` e `relatorio.html`. Abas: **Resumo**, **Ocorrências**, **Pendências**, **Como ler**. Uma linha de ocorrência pertence a uma entidade; o resumo apresenta municípios/UF e situação documental, permitindo ver vários registros por parte/imóvel sem concatená-los como um único endereço.

## Tarefa 1 — Contrato dos dados e importação local

**Criar:** `src/guicredito/localizacoes/{__init__,modelos,entrada}.py`, `tests/localizacoes/test_entrada.py`.

**Interfaces:**
- Em `modelos.py`: `EntidadeLocal(id, processo, tipo, nome, referencia)`; tipo = `devedor_pf`, `devedor_pj`, `imovel`, `processo`, `outro`.
- `DocumentoLocal(id, processo, tipo, texto, caminho, sha256, data_documento, pagina_secao)`; data desconhecida é `None`.
- `OcorrenciaLocal(id, processo, entidade_id, categoria, finalidade, endereco_original, logradouro, numero, complemento, bairro, cep, municipio, uf, documento_id, trecho, data_evento, resultado_diligencia)`; componentes não encontrados são `None`.
- Categoria = `local_processo`, `endereco_parte`, `local_imovel`, `outro`, `sem_atribuicao`. Finalidade = `residencial_declarado`, `citacao`, `correspondencia`, `sede`, `estabelecimento`, `imovel_descrito`, `foro`, `nao_informada`.
- `ler_manifesto(caminho: Path) -> LoteLocal`; `LoteLocal(entidades, documentos, pendencias)` em `modelos.py`.

- [x] Escrever testes de documento com CNJ correto, divergente e ausente; mesma pessoa em dois CNJs não é fundida; documento sem data mantém `None`.
- [x] Testar arquivo ausente, PDF/imagem sem texto e caminhos fora da pasta declarada: registrar pendência ou erro de entrada explícito, sem leitura indiscriminada nem requisição de rede.
- [x] Implementar importação TXT/JSON com validação do manifesto, hash e IDs estáveis por CNJ/documento/posição. CNJ divergente rejeita atribuição ao caso; CNJ não presente no texto exige vínculo declarado e visível no manifesto.
- [x] Verificar `.venv/bin/python -m pytest tests/localizacoes/test_entrada.py -q`: novos testes falham antes da implementação e passam depois.

## Tarefa 2 — Localização do processo sem inferência sobre o devedor

**Criar:** `src/guicredito/localizacoes/processo.py`, `tests/localizacoes/test_processo.py`. **Alterar:** `src/guicredito/djen/casos.py`, `tests/djen/test_casos.py`, explicação correspondente em `djen/planilha.py`.

**Interface:** `extrair_local_processo(documento: DocumentoLocal) -> tuple[OcorrenciaLocal, ...]`. Consumir foro/comarca/município explicitamente presentes no material fornecido; documento sem campos reconhecidos não preenche município.

- [x] Testar foro em São Paulo e parte em Campinas: município do processo não preenche o da parte.
- [x] Testar “Regional” sem município, “Foro Central” sem município e nome de comarca com trecho ambíguo: preservar rótulo original e município desconhecido. Não assumir capital por palavra isolada.
- [x] Remover a generalização em `comarca()`. Manter `Caso.comarca` como texto descritivo compatível; se não houver município explícito, preservar o órgão e informar limitação no relatório novo. Atualizar testes que hoje esperam São Paulo automaticamente.
- [x] Verificar `.venv/bin/python -m pytest tests/localizacoes/test_processo.py tests/djen/test_casos.py -q` e confirmar que nenhum filtro geográfico foi introduzido.

## Tarefa 3 — Classificar endereços expressamente informados

**Criar:** `src/guicredito/localizacoes/extracao.py`, `tests/localizacoes/test_extracao.py`.

**Interface:** `extrair_ocorrencias(documento: DocumentoLocal, entidades: tuple[EntidadeLocal, ...]) -> tuple[OcorrenciaLocal, ...]`.

- [x] Escrever fixtures fictícias com qualificação do devedor, endereço profissional do advogado, sede de PJ e descrição de imóvel no mesmo documento. Verificar categoria, entidade e finalidade independentemente.
- [x] Testar dois executados, inventariante, endereço de correspondência e endereço sem sujeito explícito. O último vira `sem_atribuicao`, não “endereço provável”.
- [x] Implementar reconhecimento por seções/rótulos explícitos e expressões de atribuição. Priorizar a qualificação da petição inicial fornecida; manter o contexto e a página/seção. Não vincular por proximidade de nome isolada.
- [x] Separar a descrição do imóvel mesmo se o documento disser que o devedor mora nele; registrar essa declaração como ocorrência documental distinta, sem inferir propriedade ou residência atual.
- [x] Normalizar espaços e componentes sem inventar dados; preservar zeros de CEP, “s/n”, unidade e complemento. Não unir imóveis só pela matrícula quando faltar cartório.
- [x] Verificar `.venv/bin/python -m pytest tests/localizacoes/test_extracao.py -q`, com casos positivos, ambíguos e negativos.

## Tarefa 4 — Histórico documental, divergências e revisão

**Criar:** `src/guicredito/localizacoes/{consolidacao,revisao}.py`, `tests/localizacoes/test_consolidacao.py`, `tests/localizacoes/test_revisao.py`.

**Interfaces:** `consolidar(ocorrencias: tuple[OcorrenciaLocal, ...]) -> tuple[ResumoLocal, ...]`; `ResumoLocal(entidade_id, ocorrencia_ids, situacao, pendencias)`, situação = `informado_no_documento`, `divergente`, `sem_atribuicao`, `nao_informado`. `RevisaoLocal(ocorrencia_id, decisao, motivo, revisado_em, sha256_documento)`; decisão = `atribuicao_confirmada`, `atribuicao_incorreta`, `a_conferir`.

- [x] Testar endereço de 2022 citado em documento de 2026, mudança expressa, diligência positiva e negativa. Preservar cronologia e resultado do ato; nenhum estado chamado `residencia_atual_confirmada` será produzido.
- [x] Testar dois endereços diferentes do mesmo devedor: manter ambos e sinalizar divergência; ausência de data não ganha precedência pela importação.
- [x] Deduplicar somente a mesma ocorrência/documento. O mesmo texto em duas fontes continua com duas referências, sem ser tratado como duas confirmações independentes automáticas.
- [x] Implementar revisão de atribuição/transcrição; ligar ao hash da fonte. Texto alterado invalida aplicação silenciosa da revisão anterior e exige nova conferência.
- [x] Verificar `.venv/bin/python -m pytest tests/localizacoes/test_consolidacao.py tests/localizacoes/test_revisao.py -q`.

## Tarefa 5 — CLI e relatório separado

**Criar:** `src/guicredito/localizacoes/{__main__,fluxo,relatorio}.py`, `tests/localizacoes/test_fluxo.py`. **Atualizar:** `COMANDOS_GUICREDITO.md`.

**Interface:** `processar(manifesto: Path, saida: Path) -> Path`. Consumir contratos das tarefas 1–4. CLI `processar` recebe os argumentos mostrados acima; CLI `revisar` recebe arquivo JSON de `RevisaoLocal`, sem necessidade de editar IDs em planilha.

- [x] Testar lote fictício com processo em São Paulo, parte em Campinas e imóvel em Santos: três valores distintos, ligados ao mesmo CNJ e às entidades corretas.
- [x] Exportar evidências, datas e pendências. Usar o rótulo **“Endereço informado no documento”**, nunca **“Onde mora hoje”**. Resumo por município/UF; detalhe documental disponível na aba de ocorrências.
- [x] Preservar arquivos de origem e score. Relatório HTML escapa conteúdo; planilha trata texto externo como texto, sem fórmulas. Reprocessamento não duplica ocorrências nem perde revisão vinculada à mesma evidência.
- [x] Testar retomada do mesmo lote e recusa de reutilizar pasta de outro lote. Comprovar ausência de chamadas externas bloqueando transporte nos testes de integração.
- [x] Executar `.venv/bin/python -m pytest tests/localizacoes -q` e depois `.venv/bin/python -m pytest -q`. Consultar as instruções do ambiente Python antes de executar.

## Tarefa 6 — Piloto documental e atualização dos checkpoints

**Criar:** `READING_LOCALIZACOES.md`. **Atualizar:** `CHECKPOINTS_REUNIAO.md`. Evidências reais somente em `saida/localizacoes/`.

- [x] Validar primeiro um lote fictício com todos os casos de confusão previstos. Depois, se o usuário fornecer/selecionar os documentos pertinentes, produzir piloto documental de até dez processos; não preencher a amostra com buscas externas.
- [x] Revisar atribuição de cada ocorrência, datas, fontes e divergências. Registrar quantidade de documentos legíveis, ocorrências classificadas, ambiguidades e casos sem informação; não reportar “taxa de pessoas localizadas”.
- [x] Documentar limitações: fonte antiga, documento ausente, OCR não disponível, endereço não atribuído e impossibilidade de afirmar residência atual.
- [x] Marcar como concluídos no checklist apenas **distinguir as três localizações** e **registrar endereço com fonte/data** quando a implementação e a revisão documental comprovarem esses comportamentos. O checkpoint de petição inicial só fecha no alcance dos documentos fornecidos e efetivamente suportados.

## Sequência e limites de conclusão

Executar 1 → 2 → 3 → 4 → 5 → 6. Nenhuma busca externa é necessária para construir e testar o módulo. O piloto com material real depende da seleção dos documentos, não de permissão adicional para tarefas já autorizadas.

Este plano organiza informação documental; não entrega localização residencial atual de particulares. O filtro “somente capital”, o conector eproc, extração PDF/OCR e qualquer alteração no score permanecem frentes separadas.
