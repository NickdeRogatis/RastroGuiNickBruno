# Where to read

## Histórico: salvar aos poucos, parar e continuar

O histórico atualiza `pessoas.xlsx` após cada pessoa analisada, mantendo as demais
linhas como não consultadas. O terminal informa a pessoa atual e confirma cada
atualização. Pressione **Ctrl+C uma vez** e aguarde a confirmação de salvamento.
Se a interrupção ocorrer durante a leitura de um processo, as análises já
concluídas daquela pessoa e as páginas baixadas ficam disponíveis para retomada.

Para começar e, depois, continuar, execute o mesmo comando na raiz do projeto:

```sh
PYTHONPATH=src .venv/bin/python -u -m guicredito.historico consultar \
  --planilha saida/casos_djen_2026-11-12_a_2026-11-29.xlsx \
  --saida saida/historico/20261112_a_20261129_top30 \
  --intervalo 10
```

As pessoas concluídas são reutilizadas; as pendentes continuam usando o cache.
Para selecionar um intervalo em vez do topo, substitua `--top` por
`--posicoes 6-15` (até dez posições, também aceita `1,3,5`) e use outra pasta,
por exemplo `--saida saida/historico/20261112_a_20261129_posicoes6-15`.
Os números correspondem à coluna `#` da planilha original.
A seleção e os limites precisam ser os mesmos. Para mudar a seleção, os limites
ou fazer uma coleta atualizada, escolha outra pasta. Sem `--saida`, o comando
agora usa uma pasta estável com o nome da planilha e o top, em vez de criar uma
pasta por horário. Rodadas antigas precisam de `--saida` apontando à pasta antiga.

Para ver o progresso no Excel, feche e reabra `pessoas.xlsx`; o Excel não atualiza
automaticamente um arquivo que já está aberto. Evite editar a planilha gerada
durante a coleta. Se o Excel impedir sua substituição, feche-o e repita o comando:
o resultado da pessoa já foi salvo separadamente antes da atualização da planilha.
Cada substituição da planilha é atômica, preservando a versão anterior se falhar.
Encerrar à força pode impedir o salvamento da pessoa atual, mas os resultados já
gravados permanecem. `reprocessar --saida PASTA` continua recalculando as análises
das páginas salvas, sem rede, mesmo para pessoas anteriormente concluídas.

Read this file first. It is the map of the command you just ran.

The command downloads five business days of the São Paulo court gazette from the national DJEN API, keeps collection cases against a natural person, scores them, and writes an Excel file. One run produced `saida/casos_djen_2026-11-02_a_2026-11-06.xlsx` (300 cases).

`RastroCursor/` is an earlier experiment that reads the old PDF gazette. It has its own `READING.md`. It is not this command. Start in `src/guicredito/djen/`.

## Read in this order

The first four files are the whole story. The rest are one step each, in the order `rodar` calls them.

1. [READING.md](READING.md) — this page.
2. [docs/superpowers/specs/2026-11-08-djen-casos-design.md](docs/superpowers/specs/2026-11-08-djen-casos-design.md) — sections 1 and 2 only. Why the sheet exists: stalled collection cases against a person, so a creditor can be approached later. Stop there on the first pass.
3. [pyproject.toml](pyproject.toml) — Python package, and the only dependencies: `openpyxl` and `pytest`.
4. [src/guicredito/djen/__main__.py](src/guicredito/djen/__main__.py) — four lines. `python -m guicredito.djen` calls `main`.
5. [src/guicredito/djen/pipeline.py](src/guicredito/djen/pipeline.py) — read `rodar` (line 55) slowly. It is the whole pipeline in one function: download each weekday (plus `--historico` days, read only to find settlements), count publications, keep collection classes, build cases, mark settlements in the debtor's other cases, drop company-only debtors, bank creditors and cases under one year old, score, cut at 300, read the full text of the winners a second time, write the workbook. Then read `main` (line 174) for the lines the terminal printed.
6. [src/guicredito/djen/modelos.py](src/guicredito/djen/modelos.py) — the nouns. `Publicacao` is one act in the gazette. `ResumoPublicacao` is that act after parties and signals are pulled out. `Caso` is every act of one process number folded together. `CasoPontuado` is a case plus its score. `ResumoRodada` is the funnel the terminal printed.

Then follow the steps inside `rodar`:

7. [src/guicredito/djen/fonte.py](src/guicredito/djen/fonte.py) — which days, and how a caderno zip lands in `dados/cadernos/`. `periodo_padrao` walks back five weekdays from yesterday. `baixar_caderno` asks the API, checks the SHA-256, and reuses the zip when the hash still matches. A 404 is a day with no caderno.
8. [src/guicredito/djen/leitura.py](src/guicredito/djen/leitura.py) — one zip becomes a stream of `Publicacao`. Cancelled acts are skipped. The text is still the full HTML-stripped act.
9. [src/guicredito/djen/texto.py](src/guicredito/djen/texto.py) — small tools the later files all use. `normalizar` strips accents and lowercases, so every regex is written against that form. `frases` splits sentences without breaking `art. 921` or a CNJ number. `formatar_cnj` is what the Processo column shows. `ano_cnj` is the year inside the case number.
10. [src/guicredito/djen/partes.py](src/guicredito/djen/partes.py) — two jobs. `classe_de_cobranca` decides whether the act is a collection case at all (execução de título, cumprimento de sentença, monitória; fiscal, alimentos, busca e apreensão, and the rest of `_FORA` are out). `eh_empresa`, `tipo_credor`, and `partes_do_cabecalho` decide who the creditor and the debtor are. A CNPJ counts only for the name it follows.
11. [src/guicredito/djen/sinais.py](src/guicredito/djen/sinais.py) — read `PADROES` first, then `CATALOGO`, then `detectar_sinais`. Boilerplate TJSP sentences are masked. What remains can become one signal per key: settlement, real estate, final judgment, wear, vehicle, a discount, or an alert. The points in `CATALOGO` are the points on the sheet.
12. [src/guicredito/djen/casos.py](src/guicredito/djen/casos.py) — `resumir` handles one publication. `montar_casos` groups them by process number. The newest act supplies class, court, and link. The creditor is the highest-precedence name (fund, then bank, then company, then person). `ano_divida` is the case year, or an older case number the text cites. `so_empresa` is what `rodar` throws away before scoring. `marcar_acordos` gives 30 points to a debtor's other cases when one case has an approved settlement.
13. [src/guicredito/djen/pontuacao.py](src/guicredito/djen/pontuacao.py) — short. Five block caps in the order set at the 13/11 meeting (settlement elsewhere, real estate, final judgment, wear, vehicle), creditor points, discounts with no cap, `recente` for the one-year cut, then `ordenar`: highest total, then older debt, then process number, then cut at the limit.
14. [src/guicredito/djen/planilha.py](src/guicredito/djen/planilha.py) — the three tabs. `_COLUNAS` is the Casos header. `_aba_casos`, `_aba_publicacoes`, and `_aba_como_ler` each fill one sheet. Green is 75 or more. Yellow is 50 to 74.

Tests, after the module they lock in. They use the fictional names JOÃO EXEMPLO and BANCO EXEMPLO S.A. and never touch the network.

15. [tests/djen/conftest.py](tests/djen/conftest.py) — `item()` builds one fake publication. `fazer_zip()` packs a fake caderno. `ClienteFalso` stands in for the API.
16. [tests/djen/test_pipeline.py](tests/djen/test_pipeline.py) — one fake week, end to end. Read this test once `rodar` is familiar. It shows which classes survive and which process lands on the sheet.
17. The other tests sit beside their module: `test_texto.py`, `test_leitura.py`, `test_fonte.py`, `test_partes.py`, `test_sinais.py`, `test_casos.py`, `test_pontuacao.py`, `test_planilha.py`. Open one when the matching source file is unclear.

The result, last:

18. [saida/casos_djen_2026-11-02_a_2026-11-06.xlsx](saida/casos_djen_2026-11-02_a_2026-11-06.xlsx) — the workbook from the run. Casos is the ranked list. Publicações is the raw text of those 300 cases. Como ler explains each column and repeats the points table.

## Second pass

Come back to the spec when you want the rule behind a number, not the code that applies it.

- Sections 7 and 8 of [the spec](docs/superpowers/specs/2026-11-08-djen-casos-design.md) — the API and which classes are in.
- Section 9 — the original points, now replaced by section 5 of [the 22/11 design](docs/superpowers/specs/2026-11-22-score-reuniao-design.md). Those numbers are copied into `pontuacao.py` and `sinais.py`.
- Section 10 — what each Excel column must contain.

[docs/superpowers/plans/2026-11-08-djen-casos.md](docs/superpowers/plans/2026-11-08-djen-casos.md) is the build recipe (ten tasks). Read it to see how the code was written. You do not need it to see what the code does.

`dados/cadernos/` holds the downloaded zips, about 700 MB for those five days. Leave them closed. The code reads them. Git ignores `dados/` and `saida/` because both contain names from the gazette.

## Step 4: debtor history (`guicredito.historico`)

It takes the top 30 cases of the DJEN workbook and searches each debtor by name on e-SAJ (TJSP first instance). It counts their cases and opens up to 10 of them, plus the DJEN case, to look for settlements, payments and no-asset rulings. It does not change the score. Design: [docs/superpowers/specs/2026-11-25-historico-devedores-design.md](docs/superpowers/specs/2026-11-25-historico-devedores-design.md).

```
.venv/bin/python -m guicredito.historico consultar --planilha saida/casos_djen_....xlsx
.venv/bin/python -m guicredito.historico reprocessar --saida saida/historico/<pasta>
```

Read in this order:

1. [src/guicredito/historico/modelos.py](src/guicredito/historico/modelos.py): `Devedor`, `LinhaLista`, `ProcessoPessoa`, `Pessoa`.
2. [src/guicredito/historico/entrada.py](src/guicredito/historico/entrada.py): `ler_devedores`. Top N rows, removes `[avalista/sócio]`, skips names under 3 words, and merges the same person.
3. [src/guicredito/historico/busca.py](src/guicredito/historico/busca.py): `url_busca`, `ler_lista`, `filtrar` (exact name only), `polo`.
4. [src/guicredito/historico/marcas.py](src/guicredito/historico/marcas.py): the patterns for settlement, payment, no assets, seizure, archived, extinct and active. Filings never mark.
5. [src/guicredito/historico/cache.py](src/guicredito/historico/cache.py): every page is saved, so `reprocessar` needs no network.
6. [src/guicredito/historico/fluxo.py](src/guicredito/historico/fluxo.py): `pesquisar` (one person) and `rodar` (the batch, which stops on captcha or block and still writes the sheet).
7. [src/guicredito/historico/planilha.py](src/guicredito/historico/planilha.py): `pessoas.xlsx`, with the Pessoas, Processos and Como ler sheets.

Output goes to `saida/historico/<AAAAMMDD_HHMMSS>/`, which is not in git.

## Score v2 — 29/11/2026

O comportamento atual está em [READING_SCORE.md](READING_SCORE.md). As descrições históricas acima sobre bônus de avaliação/leilão e descarte de PJ foram substituídas. Eventos datados (`djen/eventos.py`) alimentam fase do imóvel (`djen/fases.py`) e acordo recente com identidade confirmada (`djen/acordos.py`). A planilha explica os componentes e preserva arquivos de rodadas anteriores.

## Alertas informativos — condomínio, RJ e falência

[READING_ALERTAS.md](READING_ALERTAS.md) explica os estados, evidências e a importação local opcional. `djen/alertas.py` extrai/consolida os avisos; `djen/alertas_locais.py` valida o JSON e a cobertura. Ambos os modos DJEN mostram as três flags e a aba **Evidências dos alertas**, sem alterar score ou seleção.
