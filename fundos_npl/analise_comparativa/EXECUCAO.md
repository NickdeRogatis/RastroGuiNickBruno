# Execução — analise_comparativa/PLANO.md

Autorização: implementação solicitada, com subpasta em fundos_npl e planilha dos perfis. Execução local contínua.

- Ruling: aprovação da proposta e implementação já recebida; não reabrir confirmação de plano ou método. Implementação nesta pasta/branch existente, preservando alterações concorrentes.
- Ruling: ledger neste arquivo e commit final isolado, sem scripts que criam estado fora da pasta solicitada.
- Runtime Artifact Tool encontrado em `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules`; usá-lo para autoria e renderização.
- Pre-flight: análise produz JSON consumido pelo builder. Números e datas preservados no esquema; strings externas não são fórmulas. CLI não altera banco nem seleção.

## Progresso

- Task 1: complete — 19 testes de leitura/extração, primeiro RED e depois GREEN. Snapshot em memória via conexão SQLite somente leitura. Seleção de 50 pares validada; cancelamento e não alteração do arquivo testados.
- Task 2: complete — seis abas geradas, renderizadas e inspecionadas. Fórmulas por identidade do fundo, valores/datas tipados e links longos preservados. Excel reaberto e recálculo após reordenação testado.
- Task 3: complete — aceite técnico, leitura agregada e documentação concluídos. Entrega em commit exclusivo desta subpasta.

## Revisão final única e correções

Revisor independente `revisao_analise_comparativa`, somente leitura. Parecer sem achados críticos, quatro importantes e dois menores. Todos os achados foram reproduzidos ou confirmados e tratados nesta passagem:

1. Cessão: exigir relação textual explícita de adquirente/cessionário, incluindo denominação legal completa. Negativas, pedidos de sucessão de terceiro e mera proximidade não bastam. A data deve estar ligada à formalização da cessão; a data de acordo não é reutilizada. Passagens ambíguas continuam como menção para conferência.
2. URLs longos: os 18 endereços acima do limite de HYPERLINK permanecem em texto integral, sem erro no Excel.
3. Ordenação: contagem monetária, mediana, mínimo e máximo selecionam pelo nome do fundo, com grade auxiliar. Regressão importa o XLSX, troca linhas entre fundos e verifica o recálculo.
4. Tempo: 47 primeiras menções têm evidência própria com parte/documento/versão; três casos sem data exibem “Sem referência temporal”. Rótulos explicam disponibilização DJEN, preservando a data de ato separadamente.
5. Tribunais: a matriz inclui as 13 origens observadas, conciliando os 50 casos.
6. Pesquisa negativa: construção condicional “caso ... tenha restado infrutífera” não gera sinal afirmativo.

Regressões inicialmente RED: nove falhas materiais; depois adicionadas duas frases afirmativas reais para preservar relações explícitas com denominações legais longas. Resultado final: 30 testes locais GREEN. Não houve nova rodada de revisão independente.

## Aceite real

- `.venv/bin/python -m fundos_npl.analise_comparativa`: concluído, seis abas e prévias na pasta ignorada `saida/`.
- `.venv/bin/python -m pytest tests fundos_npl/tests fundos_npl/analise_comparativa/tests -q --tb=short`: **992 passed in 9.50s**.
- Reabertura independente com openpyxl somente leitura: 50 casos, dez por fundo; oito valores numéricos; 47 datas de referência; uma data candidata; nenhuma data de compra confirmada; 1.211 fórmulas; zero células de erro.
- 574 comunicações DJEN, 636 evidências externas atuais e 636 registros de suporte gerados. Relatos nominais de cessão em quatro casos, após retirar proximidade/atribuições insuficientes. As contagens não confirmam compras.
- SHA-256 do banco antes/depois: `963d63e3ba73c916521789e02573227a7d31926866c9423d697aa0fade23e85d`. Seleção antes/depois: `aacb501d4d0158ccee51d357d5e139ed22a229f5d8bdcc555b635d04812a8fa0`.
- Achados e limites em [RESULTADO.md](RESULTADO.md). Dados reais e runtime ignorados; alterações concorrentes fora da subpasta preservadas.
