# Histórico dos devedores no e-SAJ: design

- **Data:** 25/11/2026
- **Status:** rascunho para aprovação do Nick
- **Base:** design do DJEN (08/11), score da reunião (22/11), módulo `aprofundamento` (consulta e-SAJ por número) e conversa de 25/11.

Convenção: **decisão do Nick** e *(escolha minha)*.

## 1. Intenção e porquê

O score do DJEN diz quais casos parecem bons. Ele não diz como o devedor se comporta. A reunião de 13/11 pôs "já fez acordo em outros processos" no topo, mas o DJEN só enxerga os poucos dias de diário lidos. Esta etapa pega os **30 casos de maior score** e busca cada devedor no e-SAJ pelo nome. Ela conta quantos processos a pessoa tem, se fez acordo ou pagou em algum e como os outros andaram (**decisão do Nick**).

O resultado é uma **planilha de pessoas**, separada da planilha do DJEN. Ela é a base para desenhar depois um score de bom ou mau pagador com dados reais na frente (**decisão do Nick**: opção A, só os números agora, score depois).

## 2. Objetivos

- Um comando lê a planilha do DJEN e gera `pessoas.xlsx` com uma linha por devedor e uma linha por processo encontrado.
- Para cada pessoa: total de processos, quantos como ré, acordos, extinções por pagamento, execuções sem bens, ativos e arquivados, processo mais antigo e mais recente.
- **Critério de sucesso:** o Nick lê a planilha dos 30 casos e consegue separar à mão quem parece bom e quem parece mau pagador. É dessa leitura que sai o score.

## 3. Fora desta mudança

- **Score:** nada muda no score nem na ordem do DJEN. Esta etapa também não dá nota a ninguém (**decisão do Nick**).
- **eproc:** a consulta pública tem captcha da Cloudflare (Turnstile), conferido em 25/11. Processo no eproc vira "conferir no eproc", com o link da consulta pública. Não se contorna captcha.
- **Busca por CPF:** a etapa de pessoas pode trazer o CPF depois. A busca "Documento da Parte" do e-SAJ evitaria homônimos, mas fica para depois.
- Contatos, redes sociais e terceiros (familiares, sócios): seguem as regras da etapa de pessoas e não fazem parte desta.
- 2º grau, autos completos, documentos e PDFs.

## 4. Regras que mudam

| Regra anterior | Agora |
|---|---|
| 08/11 §4: "Raspar sites de tribunal. O TJSP proíbe robôs. A única fonte é o DJEN." | O e-SAJ 1º grau pode ser consultado automaticamente, por número e por nome, nos 30 casos do topo. Uma consulta por vez, com pausa, sem contornar bloqueio (**decisão do Nick**, 25/11). |
| Pessoas 23/11, tabela final: "não crawler e-SAJ por pessoa" | Busca por nome do devedor no e-SAJ, com limite por pessoa (seção 6) (**decisão do Nick**). |

Isto registra a decisão. Não é parecer sobre a permissão jurídica de consultar o e-SAJ de forma automatizada.

## 5. Abordagens

| | Abordagem | Troca |
|---|---|---|
| **A** | **Planilha só com os números, score depois** | O Nick vê os dados antes de qualquer peso. **Escolhida pelo Nick.** |
| B | Nota provisória já na primeira versão | A ordem sai pronta, mas os pesos seriam chute antes de ver os dados. |

Estrutura *(escolha minha)*: módulo novo `src/guicredito/historico/` com testes em `tests/historico/`. Ele reaproveita do `aprofundamento` o `Cliente` (só `esaj.tjsp.jus.br/cpopg/`, pausa mínima de 3 s, sem retry), `cnj`, `pagina.extrair`, `pagina.diagnostico` e `pagina.extrair_movimentacoes`, e de `djen.texto` o `normalizar`. Pôr isso dentro do `aprofundamento` misturaria uma etapa de até 10 casos escolhidos à mão com uma busca por pessoa.

## 6. Como funciona

### 6.1 Entrada

`python -m guicredito.historico --planilha saida/casos_djen_....xlsx [--top 30] [--max-abertos 10] [--intervalo 5] [--saida ...]`

- Lê a aba **Casos** e pega as linhas com `#` de 1 a `--top` (padrão 30) (**decisão do Nick**). Usa as colunas `#`, `Pontos`, `Processo` e `Devedor`.
- Devedor: tira o sufixo `[avalista/sócio]`. Pula `não identificado` e nomes com menos de 3 palavras depois de `normalizar`, a mesma regra de `casos._PALAVRAS_MINIMAS` *(escolha minha)*.
- O mesmo nome normalizado em mais de um caso vira **uma pessoa**, com todos os casos DJEN dela listados.

### 6.2 Busca por nome

- e-SAJ `cpopg/search.do` com `cbPesquisa=NMPARTE`, `dadosConsulta.valorConsulta=<nome>` e `cdForo=-1` (todos os foros). Conferido em 25/11: retorna sem captcha. Cada linha traz o número, o rótulo da participação (`Exectdo:`, `Reqdo:`, `Embargte:`…), o nome da parte, a classe, o assunto, a data e a vara. O total aparece como "N Processos encontrados", e as páginas seguem por `trocarPagina.do?paginaConsulta=N`.
- A busca é por trecho de nome: "Gencons Empreendimentos" também trouxe "Gencons Terras de Yucatan…". Por isso **só conta a linha cujo nome da parte, normalizado, é igual ao do devedor** *(escolha minha)*. As demais são descartadas e contadas à parte. Se o e-SAJ tiver a opção de nome completo, o construtor pode usá-la, mas o filtro continua.
- Teto de 10 páginas de lista por pessoa *(escolha minha)*. Passou disso, a pessoa recebe a marca "lista truncada" e o total informado pelo site.
- **Polo** a partir do rótulo: passivo (executado, réu, requerido, embargado, devedor), ativo (exequente, autor, requerente, embargante, credor) ou outro. O mapeamento vai numa tabela única, com teste.

### 6.3 Processos abertos

- Por pessoa, abre **no máximo `--max-abertos` (padrão 10)** processos em que ela é passiva, os mais recentes por data de distribuição (**decisão do Nick**). O processo do DJEN é sempre aberto, mesmo fora dos 10. Os outros entram só na contagem e na lista.
- Para cada um aberto: `pagina.extrair` (situação, classe, valor da ação, partes, movimentações). Se as movimentações carregam sob demanda, busca a página delas uma vez, como no aprofundamento.
- **Marcas** tiradas do texto das movimentações e da situação, sempre depois de `normalizar`:

| Marca | Exemplos de frase |
|---|---|
| acordo | "homologado o acordo", "homologação de acordo", "acordo homologado" |
| pagamento | "extinta a execução pelo pagamento", "satisfação da obrigação", "art. 924, II" |
| sem bens | "não foram encontrados bens", "art. 921", "suspensão… ausência de bens", Sisbajud/bloqueio negativo |
| penhora | "penhora", "auto de penhora" |
| arquivado | situação ou movimento "arquivado" |
| extinto | situação "extinto" sem marca de pagamento |
| ativo | situação "em andamento" ou ausente, sem arquivamento nem extinção |

As frases exatas dependem da primeira rodada real, como nos sinais do DJEN (08/11): o construtor guarda o HTML e ajusta os padrões olhando o que aparece. Uma movimentação de **pedido** ("petição de acordo") não é acordo. Só conta decisão ou certidão.

- Processo migrado para o eproc (`pagina.diagnostico` → `consultar_eproc`) recebe "conferir no eproc" e não ganha marcas.

### 6.4 Saída

Pasta `saida/historico/<AAAAMMDD_HHMMSS>/`, fora do git porque tem nomes:

- `pessoas.xlsx`
  - **Pessoas**, uma linha por devedor: `Pessoa`, `Casos DJEN (posição · pontos)`, `Processos no e-SAJ`, `Como passiva`, `Como ativa`, `Abertos`, `Acordos`, `Pagamentos`, `Sem bens`, `Penhoras`, `Ativos`, `Arquivados/extintos`, `Conferir no eproc`, `Mais antigo`, `Mais recente`, `Situação da busca`, `Link da busca`. Ordem: a do DJEN, pela melhor posição da pessoa.
  - **Processos**, uma linha por processo encontrado: `Pessoa`, `Processo`, `Polo`, `Rótulo no site`, `Classe`, `Assunto`, `Recebido em`, `Vara`, `Aberto?`, `Situação`, `Marcas`, `Movimento que gerou a marca`, `Link`.
  - **Como ler**: o que cada coluna conta e os avisos (homônimo, só 1º grau do e-SAJ, eproc fora, contagem só dos processos abertos).
- `pessoas/<slug>.json`: o que foi extraído por pessoa.
- `html/`: cada página baixada, para permitir `--reprocessar <pasta>` sem consultar o site de novo. Isso deixa ajustar os padrões da tabela acima sem refazer as consultas *(escolha minha, como no aprofundamento)*.

### 6.5 Ritmo e falhas

- Uma requisição por vez, `--intervalo` de 5 s por padrão (mínimo 3, do `Cliente`), sem retry automático.
- Estimativa: 30 pessoas × (1 a 3 páginas de lista + até 11 processos + movimentações) ≈ 300 a 500 requisições, **de 30 a 45 min**.
- **Captcha, HTTP 401/403/429 ou layout desconhecido na lista:** a rodada para, grava o que já tem (planilha parcial e JSON) e mostra quantas pessoas faltaram. Não tenta de novo nem contorna *(escolha minha, igual à etapa de pessoas)*.
- Erro num processo isolado (página fora do padrão, processo divergente): fica marcado naquele processo e a rodada segue.
- "Nenhum processo encontrado" é diferente de "busca não feita". A coluna `Situação da busca` diz qual foi.

## 7. Avisos que a planilha mostra

- **Homônimo:** o nome igual pode ser outra pessoa. Sem CPF não há como confirmar. Cada pessoa mostra quantos foros diferentes aparecem, porque nomes espalhados por muitas comarcas sugerem homônimo.
- As marcas valem só para os processos abertos. "0 acordos" quer dizer nenhum acordo nos abertos, não na vida da pessoa.
- Só e-SAJ 1º grau. Processos que estão no eproc ou em outros tribunais não aparecem.

## 8. Para quem construir

- TDD como no resto do projeto. Testes com HTML fictício (JOÃO EXEMPLO, EMPRESA EXEMPLO LTDA), montado a partir da estrutura real: `linkProcesso`, `tipoDeParticipacao`, `nomeParte`, `classeProcesso`, `dataLocalDistribuicaoProcesso`, `resultadoPaginacao`, `paginaConsulta`. Sem rede e sem nomes reais nos testes.
- Testes obrigatórios:
  - nome parecido (trecho) não conta;
  - nome com menos de 3 palavras é pulado;
  - mesmo devedor em 2 casos vira 1 pessoa;
  - teto de páginas gera "lista truncada";
  - abre no máximo 10 passivos, mais o do DJEN;
  - "petição de acordo" não marca acordo e "homologo o acordo" marca;
  - captcha na lista para a rodada e grava o parcial;
  - erro em um processo não para a rodada;
  - `--reprocessar` não faz nenhuma requisição;
  - eproc vira "conferir no eproc".
- Ajustar as frases das marcas na primeira rodada real (seção 6.3) e registrar os ajustes como 🐞, como no READING_SCORE.md.
- Atualizar o READING.md com a etapa nova.
