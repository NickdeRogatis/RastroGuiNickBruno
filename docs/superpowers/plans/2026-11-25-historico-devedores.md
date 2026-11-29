# Histórico dos devedores no e-SAJ — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `python -m guicredito.historico` takes the top 30 cases of the DJEN workbook, searches each debtor by name on TJSP e-SAJ, opens up to 10 of their cases, and writes `pessoas.xlsx` with counts of cases, settlements, payments and no-asset rulings per person.

**Architecture:** New package `src/guicredito/historico/`. It reuses `aprofundamento` for HTTP (`Cliente`), CNJ helpers, HTML tree (`pagina.Arvore`), page diagnosis and single-case lookup (`fluxo.consultar_caso`). Every downloaded page goes through a recording client, so `reprocessar` replays from disk with zero requests.

**Tech Stack:** Python ≥3.12, stdlib `urllib`/`html.parser`, openpyxl, pytest.

**Spec:** `docs/superpowers/specs/2026-11-25-historico-devedores-design.md`

## Global Constraints

- Only `https://esaj.tjsp.jus.br/cpopg/` is requested. Everything goes through `aprofundamento.cliente.Cliente` (minimum 3 s gap, no retry).
- Default `--top 30`, `--max-abertos 10`, `--max-paginas 10`, `--intervalo 5`.
- Debtor names: strip `[avalista/sócio]`, skip `não identificado` and names with fewer than 3 words after `djen.texto.normalizar`.
- A list row counts only when `normalizar(nome_parte) == normalizar(devedor)`.
- Captcha, block (HTTP 401/403/429), network error or unknown list layout stops the run and writes the partial output. An error on one opened case marks that case and the run goes on.
- No score: nothing in `djen` changes.
- Output under `saida/historico/<AAAAMMDD_HHMMSS>/` (git-ignored). Tests use fictional names only (JOÃO EXEMPLO DA SILVA, EMPRESA EXEMPLO LTDA) and no network.
- Commit footer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push.

## Review Focus

1. A name search with one result may redirect straight to the case page (`show.do`) instead of a list. It must become one row, not "layout desconhecido". Test in Task 5.
2. The DJEN case may not appear in the name list (the name is spelled differently on e-SAJ). It is still opened and gets a row with `origem="djen"`. Test in Task 5.
3. A list row with no parsable date sorts last when choosing the cases to open, and never crashes. Test in Task 2.
4. A petition line ("Petição de acordo", "Pedido de penhora") never yields a mark. Test in Task 3.
5. `reprocessar` on a folder with a missing page marks that page `nao_baixado` instead of hitting the network. Test in Task 4.

---

### Task 1: Models and reading the DJEN workbook

**Files:**
- Create: `src/guicredito/historico/__init__.py` (empty docstring module), `src/guicredito/historico/modelos.py`, `src/guicredito/historico/entrada.py`
- Test: `tests/historico/test_entrada.py`

**Interfaces:**
- Produces (in `modelos.py`, frozen dataclasses):
  - `CasoDjen(posicao: int, pontos: int, processo: str)`, where `processo` is 20 digits.
  - `Devedor(nome: str, chave: str, casos: tuple[CasoDjen, ...])`. `chave = normalizar(nome)`.
  - `LinhaLista(processo: str, rotulo: str, nome_parte: str, classe: str, assunto: str, recebido_em: date | None, vara: str, foro: str, url: str)`.
  - `ProcessoPessoa(processo: str, origem: str, polo: str, rotulo: str, classe: str, assunto: str, recebido_em: date | None, vara: str, foro: str, url: str, aberto: bool, status: str, situacao: str | None, marcas: tuple[str, ...], trechos: tuple[str, ...])`. `origem` is `"lista"` or `"djen"`.
  - `Pessoa(devedor: Devedor, situacao_busca: str, url_busca: str, total_site: int | None, truncada: bool, descartadas: int, processos: tuple[ProcessoPessoa, ...])`. `situacao_busca` is one of `"consultada"`, `"nenhum_processo"`, `"nao_consultada"`, or a stop status.
- Produces (in `entrada.py`): `ler_devedores(planilha: Path, top: int) -> list[Devedor]`.

- [ ] **Step 1: Set up the venv in the worktree**

Run: `python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' && .venv/bin/pytest -q`
Expected: the existing suite passes.

- [ ] **Step 2: Write failing tests** in `tests/historico/test_entrada.py`. Build the workbook with openpyxl, with a `Casos` sheet and header `#, Pontos, Processo, Devedor` (plus one extra column, to prove extra columns are ignored). Use valid TJSP CNJ numbers (reuse the `cnj(i)` approach from `tests/aprofundamento`).
  - `test_pega_so_as_primeiras_posicoes`: rows 1–3, `top=2` → only the debtors of #1 and #2.
  - `test_tira_sufixo_avalista`: `"JOÃO EXEMPLO DA SILVA [avalista/sócio]"` → `nome == "JOÃO EXEMPLO DA SILVA"`.
  - `test_pula_nao_identificado_e_nome_curto`: `"não identificado"` and `"JOSÉ SILVA"` → not returned.
  - `test_mesmo_devedor_em_dois_casos_vira_uma_pessoa`: #1 and #3 with `"João Exemplo da Silva"` / `"JOAO EXEMPLO DA SILVA"` → one `Devedor` with `casos` positions `(1, 3)`, in position order.
  - `test_planilha_sem_colunas_da_erro`: no `Devedor` column → `ValueError`.

- [ ] **Step 3: Run** `.venv/bin/pytest tests/historico/test_entrada.py -q`. Expected: FAIL (ImportError).

- [ ] **Step 4: Implement** `modelos.py` and `ler_devedores`. Use `djen.texto.normalizar` and `aprofundamento.cnj.normalizar` for the process number. Order: by first DJEN position.

- [ ] **Step 5: Run** the same command. Expected: PASS.

- [ ] **Step 6: Commit** `feat: read the top DJEN debtors for the history step`.

### Task 2: Name search URL and list page parser

**Files:**
- Create: `src/guicredito/historico/busca.py`
- Test: `tests/historico/test_busca.py`

**Interfaces:**
- Consumes: `LinhaLista` (Task 1), `aprofundamento.pagina.Arvore`, `aprofundamento.pagina.diagnostico`, `aprofundamento.cnj.BASE`.
- Produces:
  - `url_busca(nome: str, pagina: int = 1) -> str`. Page 1 is `BASE + "search.do?" + urlencode({"conversationId": "", "cbPesquisa": "NMPARTE", "dadosConsulta.valorConsulta": nome, "cdForo": "-1"})`. Page N>1 is `BASE + "trocarPagina.do?"` with the same params plus `paginaConsulta=N`.
  - `Lista(status: str, total: int | None, linhas: tuple[LinhaLista, ...], proxima: bool)`, a dataclass. `status` is one of `"ok"`, `"nao_localizado"`, `"captcha"`, `"bloqueado"`, `"pagina_de_processo"`, `"layout_nao_reconhecido"`.
  - `ler_lista(html: str) -> Lista`.
  - `filtrar(linhas, chave: str) -> tuple[list[LinhaLista], int]`: rows whose `normalizar(nome_parte) == chave`, plus how many were dropped.
  - `polo(rotulo: str) -> str`: `"passivo"`, `"ativo"` or `"outro"`.

- [ ] **Step 1: Write failing tests** with a fictional list fixture built from the real structure. Each row has:
  - `h2.foroDosProcessos` before the `ul.unj-list-row`;
  - `a.linkProcesso` with an `href="/cpopg/show.do?processo.codigo=...&processo.foro=..."` and a CNJ number as its text;
  - `label.tipoDeParticipacao` (e.g. `"Exectdo:"`);
  - `div.nomeParte`, `div.classeProcesso`, `div.assuntoPrincipalProcesso`;
  - `div.dataLocalDistribuicaoProcesso` (`"12/07/2023 - 2ª Vara Cível"`);
  - `span.resultadoPaginacao` (`"3 Processos encontrados"`);
  - optionally `a.unj-pagination__next`.

  Tests:
  - `test_le_linhas_da_lista`: 3 rows. Check every field, `url` absolute on `esaj.tjsp.jus.br`, `foro == "Foro de Exemplo"`, `recebido_em == date(2023, 7, 12)`, `vara == "2ª Vara Cível"`, `total == 3`.
  - `test_proxima_pagina`: with the next link → `proxima is True`; without it → `False`.
  - `test_data_invalida_vira_none`: date text `"sem data"` → `recebido_em is None`, no exception.
  - `test_nao_localizado`: `"Não existem informações disponíveis para os parâmetros informados."` → status `"nao_localizado"`, no rows.
  - `test_captcha`: a visible `"Não sou um robô"` → status `"captcha"`.
  - `test_pagina_de_processo`: an HTML with `id="numeroProcesso"` and no `linkProcesso` → status `"pagina_de_processo"`.
  - `test_filtrar_descarta_nome_parecido`: chave `"empresa exemplo ltda"` against `"EMPRESA EXEMPLO LTDA"`, `"Empresa Exemplo Ltda."` and `"EMPRESA EXEMPLO TERRAS LTDA"` → keeps 1, drops 2 (the trailing `.` makes `Ltda.` differ; that is accepted and recorded).
  - `test_polo`: parametrized. Passivo: `Exectdo:`, `Exectda`, `Executado`, `Réu`, `Ré`, `Reqdo`, `Requerida`, `Embargdo`, `Embargado`, `Devedor`. Ativo: `Exeqte`, `Exequente`, `Autor`, `Reqte`, `Requerente`, `Embargte`, `Credor`. Outro: `Perito`, `TerIntCer`.
  - `test_url_busca`: page 1 has `cbPesquisa=NMPARTE`, `cdForo=-1` and the encoded name. Page 2 uses `trocarPagina.do` with `paginaConsulta=2`. Both pass `aprofundamento.cliente.destino_permitido`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/historico/test_busca.py -q`. Expected: FAIL (ImportError).

- [ ] **Step 3: Implement** `busca.py`.
  - Walk the `Arvore` in document order, keeping the last `foroDosProcessos` text.
  - Check `diagnostico` first: captcha/bloqueado/nao_localizado win.
  - `polo` normalizes and strips `:`/`.`, then matches prefixes: passivo `exectd, executad, reu, re, reqd, requerid, embargd, embargad, devedor, impugnad`; ativo `exeqt, exequente, autor, reqt, requerente, embargt, embargante, credor, impugnant`. `re` must be an exact match, not a prefix.

- [ ] **Step 4: Run** the same command. Expected: PASS.

- [ ] **Step 5: Commit** `feat: parse e-SAJ name search results`.

### Task 3: Marks from a case's situation and movements

**Files:**
- Create: `src/guicredito/historico/marcas.py`
- Test: `tests/historico/test_marcas.py`

**Interfaces:**
- Produces:
  - `MARCAS = ("acordo", "pagamento", "sem_bens", "penhora", "arquivado", "extinto", "ativo")`.
  - `marcar(situacao: str | None, movimentos: list[list[str]]) -> tuple[tuple[str, ...], tuple[str, ...]]`, returning `(marcas, trechos)`. Each trecho is the original movement text that produced a mark, at most one per mark.

- [ ] **Step 1: Write failing tests** (`movimentos` rows are `[data, descrição]`).
  - `test_acordo_homologado_marca`: parametrized over `"Homologo o acordo celebrado entre as partes"`, `"Homologada a Transação"`, `"Sentença - Homologação de Acordo"` → `"acordo"` in marcas.
  - `test_peticao_nao_marca`: parametrized over `"Petição de acordo"`, `"Juntada de petição - pedido de homologação de acordo"`, `"Pedido de Penhora"`, `"Requerimento de penhora on-line"` → marcas has no `acordo` and no `penhora`.
  - `test_pagamento`: `"Extinta a execução pelo pagamento"` and `"Execução extinta - satisfação da obrigação (art. 924, II)"` → `"pagamento"`.
  - `test_sem_bens`: `"Não foram encontrados bens penhoráveis"`, `"Suspensão - art. 921, III"`, `"Sisbajud - resultado negativo"` → `"sem_bens"`.
  - `test_situacao`:
    - `situacao="Arquivado"` → `"arquivado"`;
    - `"Extinto"` with no payment → `"extinto"`;
    - `"Extinto"` plus a payment movement → `"pagamento"` and not `"extinto"`;
    - `"Em andamento"` or `None`, with no archive/extinction movement → `"ativo"`.
  - `test_trecho_guarda_texto_original`: the trecho for acordo equals the original (accented) description.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/historico/test_marcas.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement** with regexes on `djen.texto.normalizar` of `" ".join(row)`.
  - Skip any row that matches `\b(?:peticao|pedido|requer\w*|juntada)\b` for every mark.
  - Starting patterns (adjust in Task 7):
    - acordo: `homologo\w*,?(?: por sentenca,?)? (?:o |os )?(?:presente )?acordo|homologad[oa] (?:o acordo|a transacao)|homologacao d[eo] (?:acordo|transacao)|acordo (?:ja )?homologado`
    - pagamento: `extint\w*.{0,60}(?:pagamento|satisfacao)|satisfacao da obrigacao|art\.? ?924,? (?:inc\.? )?ii\b|quitacao`
    - sem_bens: `nao (?:foram )?(?:encontrad|localizad)\w* bens|ausencia de bens|art\.? ?921|(?:bloqueio|sisbajud|bacenjud|renajud).{0,40}(?:negativ|infrutifer)|resultado negativo`
    - penhora: `\bpenhora\b|penhorad[oa]`
    - arquivado: `arquivad|remetid\w* ao arquivo|arquivamento`, in the situação or a movement.

- [ ] **Step 4: Run** the same command. Expected: PASS.

- [ ] **Step 5: Commit** `feat: mark settlements, payments and no-asset rulings in case movements`.

### Task 4: Recording and replay clients

**Files:**
- Create: `src/guicredito/historico/cache.py`
- Test: `tests/historico/test_cache.py`

**Interfaces:**
- Consumes: `aprofundamento.cliente.FalhaConsulta`.
- Produces:
  - `ClienteGravador(cliente, pasta: Path)` with `.get(url) -> str`. It saves to `pasta / "html" / f"{sha1(url)}.html"` and appends `{url, arquivo, baixado_em}` to `pasta / "html" / "indice.jsonl"`. A `FalhaConsulta` passes through unchanged and nothing is saved.
  - `ClienteArquivo(pasta: Path)` with `.get(url) -> str`. It reads the saved file and raises `FalhaConsulta("nao_baixado", ...)` when the file is missing. It never imports or uses the network.

- [ ] **Step 1: Write failing tests**:
  - `test_grava_e_reproduz`: a fake client returns `"<p>a</p>"`. After the gravador's get, `ClienteArquivo(...).get(same url)` returns the same text.
  - `test_falha_nao_grava`: a fake client raising `FalhaConsulta("captcha", "x")` → re-raised, no file written.
  - `test_arquivo_ausente_vira_nao_baixado`: `ClienteArquivo(tmp).get("https://esaj.tjsp.jus.br/cpopg/x")` raises `FalhaConsulta` with `.status == "nao_baixado"`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/historico/test_cache.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `cache.py`.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `feat: record e-SAJ pages so the history step can be reprocessed offline`.

### Task 5: Searching one person and running the batch

**Files:**
- Create: `src/guicredito/historico/fluxo.py`
- Test: `tests/historico/test_fluxo.py`

**Interfaces:**
- Consumes: Tasks 1–4. Also `aprofundamento.fluxo.consultar_caso(caso: dict, cliente, pasta: Path) -> dict` (returns `status`, `campos["situacao_texto"]`, `campos["classe"]`, `movimentacoes_linhas`, optional `interromper_lote`) and `aprofundamento.fluxo.gravar_json`.
- Produces:
  - `PARAR = {"captcha", "bloqueado", "erro_rede", "erro_http", "redirecionamento_manual", "layout_nao_reconhecido"}`.
  - `pesquisar(devedor: Devedor, cliente, pasta: Path, max_abertos: int, max_paginas: int) -> Pessoa`.
  - `rodar(devedores: list[Devedor], cliente, saida: Path, max_abertos: int = 10, max_paginas: int = 10) -> list[Pessoa]`. It writes `saida/entrada.json` (the debtors), `saida/pessoas/<posicao:02d>.json` per person, and calls `planilha.escrever` (Task 6) at the end, also when stopped early. Until Task 6 exists, `escrever` is injected as a parameter `escrever=None`, and Task 6 sets the default.
  - `reprocessar(saida: Path) -> list[Pessoa]`: reads `entrada.json` and runs `rodar` with `ClienteArquivo(saida)` into the same folder.

**Algorithm (`pesquisar`):**
1. Fetch `url_busca(nome, 1)`, then pages 2.. while `proxima` and the page is ≤ `max_paginas`. Set `truncada` when `proxima` is still true at the cap.
2. `nao_localizado` → `situacao_busca="nenhum_processo"`.
3. A status in `PARAR` → return immediately with `situacao_busca=status`. `rodar` stops on it.
4. `pagina_de_processo` → treat as a single row. Run `aprofundamento.pagina.extrair(html, numero)`, with the number taken from `id="numeroProcesso"`. Keep the row only when some `partes_linhas` cell normalized starts with `chave`.
5. `filtrar` the rows. Keep `descartadas`.
6. Choose cases to open: passivo rows, by `recebido_em` descending (`None` last), first `max_abertos`. Always add the DJEN case numbers. A DJEN number absent from the list becomes a `ProcessoPessoa` with `origem="djen"` and `polo="passivo"`.
7. For each one to open, call `consultar_caso({"numero_processo": n}, cliente, pasta / "processos" / n)`. Map the result:
   - `status` in `{"coletado", "coletado_parcial"}` → `aberto=True`, and `marcar(situacao_texto, movimentacoes_linhas)`;
   - `consultar_eproc` → `status="conferir_eproc"`, no marks;
   - `captcha` or `bloqueado` (in `status` or `interromper_lote`) → stop like step 3;
   - any other status → kept on that case, and the run goes on.
8. Rows not opened → `aberto=False`, no marks.

- [ ] **Step 1: Write failing tests.** Use a `ClienteFalso(respostas: dict[str, str | FalhaConsulta])` keyed by URL, which records the URLs it was asked for. Reuse the fixture builders from `test_busca.py` (move them to `tests/historico/conftest.py`) and the case-page HTML from `tests/aprofundamento`.
  - `test_conta_so_nome_igual`: the list has 2 exact rows and 1 similar row → `len(processos) == 2`, `descartadas == 1`.
  - `test_teto_de_paginas_marca_truncada`: 3 pages, each with a next link, `max_paginas=2` → `truncada is True`, and page 3 is never requested.
  - `test_abre_no_maximo_n_passivos_mais_o_djen`: 12 passive rows, `max_abertos=10`, DJEN case = the oldest → 11 opened, and the DJEN one is among them.
  - `test_caso_djen_fora_da_lista_e_aberto`: the DJEN number is not in the list → it has a `ProcessoPessoa` with `origem == "djen"` and `aberto is True`.
  - `test_pagina_de_processo_vira_uma_linha` (Review Focus 1).
  - `test_captcha_na_lista_para_e_grava_parcial`: person 1 is fine, person 2's list is captcha, person 3 exists →
    - `rodar` returns 3 people with `situacao_busca` `consultada` / `captcha` / `nao_consultada`;
    - `pessoas/01.json` exists;
    - the escrever stub was called once;
    - person 3's URL was never requested.
  - `test_erro_num_processo_segue`: one opened case returns HTML that `extrair` cannot read → that case has `status == "layout_nao_reconhecido"`, the next case is still opened, and `situacao_busca == "consultada"`.
  - `test_eproc_vira_conferir`: a case page with the eproc migration text → `status == "conferir_eproc"`, `marcas == ()`.
  - `test_reprocessar_nao_faz_requisicao` (Review Focus 5): run `rodar` with a `ClienteGravador` around the fake client, then `reprocessar(saida)`. It must return equal `Pessoa` values. Then delete one saved page and run `reprocessar` again: that case has `status == "nao_baixado"`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/historico/test_fluxo.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `fluxo.py`.
- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: everything passes.
- [ ] **Step 5: Commit** `feat: search each top debtor on e-SAJ and open their cases`.

### Task 6: Workbook, CLI and docs

**Files:**
- Create: `src/guicredito/historico/planilha.py`, `src/guicredito/historico/__main__.py`
- Modify: `src/guicredito/historico/fluxo.py` (default `escrever`), `READING.md` (new section for the step)
- Test: `tests/historico/test_planilha.py`, `tests/historico/test_main.py`

**Interfaces:**
- Produces:
  - `escrever(caminho: Path, pessoas: list[Pessoa]) -> None`, with sheets `Pessoas`, `Processos` and `Como ler`, and the exact columns in spec §6.4. The Pessoas sheet also has `Foros diferentes` (spec §7), right after `Processos no e-SAJ`.
  - `main(argv: list[str] | None = None) -> int`, with subcommands:
    - `consultar --planilha P [--top 30] [--max-abertos 10] [--max-paginas 10] [--intervalo 5] [--saida DIR]`, where `DIR` defaults to `saida/historico/<AAAAMMDD_HHMMSS>`;
    - `reprocessar --saida DIR`.

    It returns 0 when every person is `consultada` or `nenhum_processo`, and 2 otherwise. It prints `Pessoas: N · consultadas: X · sem processo: Y · não consultadas: Z` and the workbook path.

Column rules (Pessoas sheet):
- `Casos DJEN` = `"#1 · 69 pts; #3 · 55 pts"`.
- Counts are over `processos`:
  - `Como passiva` / `Como ativa` by `polo`;
  - `Abertos` = `aberto`;
  - `Acordos`, `Pagamentos`, `Sem bens`, `Penhoras`, `Ativos` = opened cases with that mark;
  - `Arquivados/extintos` = opened cases with `arquivado` or `extinto`;
  - `Conferir no eproc` = `status == "conferir_eproc"`.
- `Mais antigo` / `Mais recente` = min/max `recebido_em` year.
- `Processos no e-SAJ` = number of exact-name rows. When `truncada`, show `"250+ (site: 312)"` using `total_site`.
- `Link da busca` = hyperlink to `url_busca`.

- [ ] **Step 1: Write failing tests**:
  - `test_colunas_e_contagens`: two `Pessoa` values built by hand → check headers, then one row's counts, `Casos DJEN` text and the hyperlink.
  - `test_truncada_mostra_mais`.
  - `test_aba_processos_uma_linha_por_processo`: `Marcas` is `"acordo, penhora"` and the trecho column holds the original text.
  - `test_como_ler_tem_avisos`: it mentions "homônimo", "eproc" and "só nos processos abertos".
  - `test_main_reprocessar` (tmp folder from a fake run) → exit 0, workbook exists.
  - `test_main_rejeita_top_zero` → `SystemExit`.

- [ ] **Step 2: Run** `.venv/bin/pytest tests/historico -q`. Expected: FAIL.
- [ ] **Step 3: Implement**. In `READING.md`, add a section "Etapa 4: histórico dos devedores (`guicredito.historico`)" with the reading order `entrada → busca → marcas → cache → fluxo → planilha` and the command.
- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: everything passes.
- [ ] **Step 5: Commit** `feat: write the people workbook and add the historico command`.

### Task 7: First real run and pattern fixes

**Files:** whatever the run shows. Usually `marcas.py`, `busca.py` and their tests.

- [ ] **Step 1: Run** in the background (30–45 min):

  `.venv/bin/python -m guicredito.historico consultar --planilha /Users/nick/PycharmProjects/RastroGuiNickBruno/saida/casos_djen_2026-11-04_a_2026-11-06.xlsx --saida /Users/nick/PycharmProjects/RastroGuiNickBruno/saida/historico/<timestamp>`

  Expected: exit 0 or 2 with the summary line. If it stops on a captcha or block, do not retry. Report it to Nick.
- [ ] **Step 2: Inspect.** For each mark, look at its trechos and at the movements of opened cases with no mark. Check for:
  - false positives (template or petition text);
  - missed settlement/payment phrases;
  - list rows dropped by the exact-name filter only because of punctuation.
- [ ] **Step 3: For each problem:** add a failing test row with fictional text, fix the pattern, run `reprocessar` on the run folder (no network) and compare. Commit each fix as `fix: ...` and note it 🐞 in READING.md.
- [ ] **Step 4: Run** `.venv/bin/pytest -q`. Expected: everything passes. Report the totals to Nick: people, consulted, cases found, opened, and how many have settlements, payments and no-asset rulings.
