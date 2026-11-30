# Localizações documentais

O módulo `guicredito.localizacoes` separa **local do processo**, **endereço informado da parte** e **local descrito do imóvel**. O comando `processar` usa documentos locais selecionados; `lote` seleciona os maiores scores da planilha, consulta fontes públicas por CNJ e executa a extração conforme a origem. Gera planilha e HTML próprios, sem alterar score, ranking ou arquivos de origem.

Endereço informado nos autos **não comprova residência atual**, propriedade ou disponibilidade do imóvel. Não há busca por nome/CPF, serviço de CEP, geocodificação ou contato com terceiros. Fontes externas produzem localização do processo e município/UF do imóvel; detalhes de endereço pessoal são extraídos somente dos documentos locais explicitamente fornecidos.

## Lote dos 30 maiores scores

Na raiz do projeto, execute com uma planilha que exista:

```bash
.venv/bin/python -m guicredito.localizacoes lote \
  --planilha saida/casos_djen_2026-11-12_a_2026-11-29.xlsx \
  --top 30 \
  --saida saida/localizacoes/top30_20261129
```

O comando lê a aba `Casos`, ordena por `Pontos` decrescente e desempata por posição `#` e CNJ. Seleciona até 30 processos distintos e mantém todos no relatório, mesmo sem consulta/documentos disponíveis. Não substitui um bloqueado pelo 31º. Fórmulas, scores inválidos e duplicatas conflitantes são recusados antes da rede. O caminho `ARQUIVO_DA_RODADA.xlsx` era apenas um exemplo; não é um arquivo criado pelo projeto.

Para completar a consulta pública com material que você já possui, acrescente `--documentos-fornecidos dados/localizacoes/entrada.json`. O manifesto tem o formato abaixo. No comando `lote`, também aceita PDF textual; `processar` continua usando TXT/JSON. Para habilitar o leitor PDF em outra instalação:

```bash
.venv/bin/python -m pip install -e '.[documentos]'
```

PDFs são lidos por página, com limite de 20 MB, 200 páginas e 60 segundos por conversão. PDF protegido, imagem ou arquivo sem texto fica pendente; não há OCR. O vínculo ao CNJ precisa estar no cabeçalho ou ser declarado pelo usuário após conferência. Documento com CNJ divergente é recusado.

As consultas são sequenciais, com intervalo mínimo de cinco segundos, orçamento de 300 requisições por lote e até oito documentos individuais por processo. Captcha, autenticação e bloqueio interrompem novas consultas; o restante aparece como pendente. O eproc ainda exige validação específica. Capa/movimentações disponíveis **não significam petição inicial ou pasta digital obtida**. O adaptador de links HTML/PDF tem testes simulados, mas downloads individuais no cliente real ficam desabilitados até comprovar uma rota pública. A disponibilidade observada está em [validação das fontes](docs/VALIDACAO_FONTES_LOCALIZACOES.md).

Repita o mesmo comando para reaproveitar as fontes íntegras. Falhas já registradas não são tentadas novamente automaticamente. Depois de conferir o impedimento, acrescente `--tentar-pendentes` para uma nova verificação pública e retomada. Não há contorno de acesso restrito. O orçamento permanece acumulado; trocar a planilha/seleção exige outra pasta.

Para reutilizar aquisições de um lote em outro, acrescente `--cache saida/localizacoes/LOTE_ANTERIOR/indice.json`. Os hashes, CNJs e caminhos são validados; fontes válidas são copiadas para a nova pasta. Arquivo de origem externa reapresentado como fornecido, quando reconhecido pelo hash bruto ou texto normalizado no lote/cache, mantém o escopo externo.

| Arquivo ou pasta do lote | Conteúdo |
|---|---|
| `relatorio.html` | Link para o relatório consolidado mais recente |
| `relatorios/<versão>/top30_localizacoes.xlsx` | Selecionados, score original, cobertura, localizações e pendências |
| `selecao.json` | Seleção congelada e hash da planilha |
| `estado.json` | Estado por caso/recurso, interrupção do portal e orçamento |
| `fontes/` e `textos/` | Originais e conversões com hashes separados |
| `indice.json` | Índice de aquisições reutilizáveis |
| `entradas/<versão>/` | Manifestos derivados para extração |
| `extracoes/<versão>/` | Ocorrências, fontes, revisões e relatório detalhado |

O caminho da extração ativa está em `estado.json`, no campo `extracao_atual`, e no link do relatório. Use esse caminho no `revisar --saida`, conforme a seção de revisão abaixo. Depois repita `lote` para atualizar o resumo. Acréscimo de documentos gera nova versão; revisões só são transferidas se ocorrência, fonte e entidade continuarem idênticas. Versões antigas permanecem disponíveis.

## Preparar a entrada

Guarde documentos e manifesto em `dados/localizacoes/`. Dados reais e relatórios ficam fora do Git. O comando offline `processar` aceita TXT UTF-8 e JSON com `{"texto": "..."}`; PDF/imagem gera pendência nesse comando. Para PDF textual, use `lote --documentos-fornecidos`. Não há OCR.

Exemplo de manifesto (substitua o CNJ fictício pelo número completo válido do seu caso):

```json
{
  "lote_id": "meu-lote-01",
  "entidades": [
    {"id": "devedor1", "processo": "0000001-10.2022.8.26.0100", "tipo": "devedor_pf", "nome": "Pessoa Fictícia"},
    {"id": "bem1", "processo": "0000001-10.2022.8.26.0100", "tipo": "imovel", "nome": "matrícula 123", "referencia": "1º CRI Fictício"}
  ],
  "documentos": [
    {"id": "inicial", "processo": "0000001-10.2022.8.26.0100", "tipo": "peticao_inicial", "caminho": "inicial.txt", "data_documento": "2022-03-15", "pagina_secao": "p. 1: qualificação"}
  ]
}
```

Tipos de entidade: `devedor_pf`, `devedor_pj`, `imovel`, `processo`, `outro`. O módulo cria a entidade processual automaticamente. IDs do manifesto são locais ao CNJ; nomes iguais em processos diferentes não são unidos. Para imóveis com matrícula repetida, forneça também o cartório na `referencia`. Identificação incompleta fica pendente.

Cada documento precisa de `id`, `processo`, `tipo` e `caminho` relativo à pasta do manifesto. Não são aceitos URLs, caminhos absolutos ou links que saiam dessa pasta. Datas usam `YYYY-MM-DD`; desconhecidas ficam ausentes ou `null`, nunca são substituídas pela importação.

Se o texto não identificar o processo principal (CNJ ausente ou presente apenas em citações), use `"vinculo_declarado": true` somente quando tiver conferido o vínculo. A declaração fica registrada e gera pendência de conferência. Um cabeçalho com CNJ divergente impede importar o documento, mesmo que o caso selecionado apareça citado no texto. JSON também pode informar o campo `processo` explicitamente. Não é necessário informar um endereço esperado.

## Texto reconhecido e limites

O extrator é conservador: reconhece qualificações com papel e nome completos, como `Executado: Pessoa Fictícia, residente na Rua Fictícia, 10, Campinas/SP.`; também distingue rótulos de advogado, inventariante, sede de PJ e `Imóvel: matrícula 123, 1º CRI Fictício, situado na ...`.

Pode continuar uma qualificação nas linhas seguintes do mesmo parágrafo. Um nome isolado perto de endereço não basta. Qualificação ambígua, dois sujeitos possíveis ou descrição não reconhecida fica sem atribuição. Textos com outra redação precisam de revisão ou transcrição explícita em novo documento, mantendo a fonte original. Não modifique a fonte para fabricar uma atribuição.

Municípios são extraídos de campos processuais explícitos e da forma `Município/UF` no endereço. Um rótulo como “Foro Central” ou “Regional II” permanece como rótulo, com município desconhecido. A coluna legada “Comarca” também deixou de converter esses rótulos automaticamente em São Paulo.

Logradouro, número, complemento, bairro e CEP só são preenchidos quando reconhecidos; o texto original permanece disponível. “s/n” e zeros iniciais do CEP são preservados. Resultados de diligência e datas citadas são registros do ato documental, não confirmação de residência atual.

## Processar e retomar

```bash
.venv/bin/python -m guicredito.localizacoes processar \
  --manifesto dados/localizacoes/entrada.json \
  --saida saida/localizacoes/lote_01
```

O comando prioriza a petição inicial na leitura, sem apagar documentos posteriores. Não aplica filtro geográfico.

| Arquivo | Conteúdo |
|---|---|
| `manifesto.json` | Seleção, fontes importadas, texto, hashes, datas e contagens |
| `ocorrencias.json` | Evidências com entidade, finalidade, componentes, trecho e página/seção |
| `revisoes.json` | Histórico de decisões documentais |
| `localizacoes.xlsx` | Abas Resumo, Ocorrências, Pendências e Como ler |
| `relatorio.html` | Mesmas informações para leitura local no navegador |

O resumo mostra município/UF por entidade. Endereços e trechos completos ficam no detalhe. Sem informação significa **não reconhecido no material disponível**, não inexistência de endereço. Divergências são preservadas, sem eleger o endereço mais recente como atual.

Repita o comando para retomar: a mesma seleção não duplica ocorrências e mantém revisões. Uma pasta pertencente a outro lote é recusada. Mudanças na seleção ou na definição das entidades (nome, tipo e referência) exigem uma nova pasta de saída. Mudança no texto ou em seus metadados permite reprocessar o lote, preservando revisões antigas como inativas.

Um único comando pode gravar cada lote por vez; outro recebe “lote em uso”. Os relatórios são preparados juntos antes da substituição. Se houver falha na publicação, a versão anterior é restaurada ou preservada em `.NOME_DO_LOTE.localizacoes.backup` para recuperação na próxima execução. Se o processo for encerrado abruptamente, confirme que não há comando ativo antes de remover a pasta vazia `.NOME_DO_LOTE.localizacoes.lock` e retomar. Não apague o backup.

## Revisar atribuição e transcrição

Crie um JSON separado com uma lista de revisões. Copie o ID de `ocorrencias.json` e o hash do respectivo documento em `manifesto.json`; não edite IDs na planilha.

```json
[
  {
    "ocorrencia_id": "ID da ocorrência exportada",
    "decisao": "atribuicao_confirmada",
    "motivo": "Nome, papel e transcrição conferidos no trecho da fonte.",
    "revisado_em": "2026-11-29T10:00:00-03:00",
    "sha256_documento": "SHA256 da fonte exportada"
  }
]
```

```bash
.venv/bin/python -m guicredito.localizacoes revisar \
  --saida saida/localizacoes/lote_01 \
  --revisoes dados/localizacoes/revisao.json
```

Decisões: `atribuicao_confirmada`, `atribuicao_incorreta` ou `a_conferir`. Todas exigem motivo e data/hora com fuso. A mais recente por data é aplicada. Atribuição incorreta sai do resumo e continua no detalhe. Não se apaga a evidência original. Para corrigir texto, forneça uma transcrição identificada como nova fonte e refaça a conferência.

Se a fonte mudar, a revisão não é reaplicada silenciosamente. Reprocesse e confira a nova ocorrência. Confirmação documental não confirma residência atual.

## Validação e pendências

Os testes usam pessoas, empresas e endereços fictícios; o teste de integração bloqueia a rede. Cobrem três cidades distintas, advogado/representante, nomes parecidos, cartórios distintos, diligências antigas, divergências, retomada, revisão, arquivos indisponíveis, HTML escapado e planilha sem fórmulas externas.

Na entrega de 29/11/2026, passaram 72 testes deste módulo e 838 no conjunto principal + fundos (783 + 55). A revisão independente gerou regressões adicionais para endereço profissional, CNJ citado, troca de entidade, duas diligências no mesmo parágrafo, declarações conjuntas sobre parte/imóvel e recuperação de falhas de gravação.

Na integração Top 30, passaram **141 testes de localizações e 32 de aprofundamento**. Cobrem seleção, aquisição simulada, HTML/PDF textual, origem, cache, bloqueios, revisão, concorrência e publicação. O piloto real consultou os 30 selecionados: 29 capas/movimentações, um não localizado e 19 municípios processuais reconhecidos; nenhum documento individual baixado ou localização de imóvel reconhecida. Planilha original e retomada sem rede foram conferidas.

Na execução final, `.venv/bin/python -m pytest tests fundos_npl/tests -q` passou com **952 testes** na árvore compartilhada. Falhas transitórias em outras frentes durante a implementação não persistiram nessa execução final.

```bash
.venv/bin/python -m pytest tests/localizacoes -q
.venv/bin/python -m pytest -q
```

Piloto fictício e evidências de execução: `saida/localizacoes/piloto_ficticio_20261129/`. O lote real autorizado usa `saida/localizacoes/top30_20261129/`; cobertura e limites estão em [validação das fontes](docs/VALIDACAO_FONTES_LOCALIZACOES.md). OCR, conexão ao eproc e filtro “somente capital” continuam pendentes em frentes separadas. Consultar o lote não aplica o filtro geográfico nem muda o score.
