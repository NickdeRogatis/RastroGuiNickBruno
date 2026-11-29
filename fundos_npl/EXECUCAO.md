# Execução — fundos_npl/PLANO.md

Implementação autorizada em 29/11/2026, incluindo piloto de 50 casos (10/fundo).

## Decisões de execução

- Ruling: trabalhar na pasta solicitada do checkout `feature/djen-casos`, sem trocar branch/worktree — o usuário determinou a pasta e há trabalho concorrente fora dela; somente `fundos_npl/` será editada.
- Ruling: manter este registro durável na própria pasta, em vez dos scripts de ledger que pressupõem títulos em inglês e commits intermediários — preserva retomada sem misturar o trabalho concorrente.
- Ruling: usar openpyxl no programa e nos testes, conforme stack expressamente aprovada no plano; não há edição do arquivo recebido.
- Interfaces: cadastro → importação → SQLite → conectores → eventos → relatório usam os modelos locais. Revisão humana será associada ao conteúdo estável, não somente à versão da regra.

## Progresso

- Acessos: DJEN `/api/v1/comunicacao`, filtros `nomeParte`, `numeroProcesso`, `dataDisponibilizacaoInicio/Fim`, `pagina` e `itensPorPagina` responderam JSON com status/count/items. Primeira consulta MIRUNA: 41 resultados na janela de 21–28/11/2026. Consulta por CNJ retornou 17 comunicações.
- e-SAJ: consulta pública `DOCPARTE` por CNPJ respondeu HTML e 185 resultados na sondagem Miruna. Detalhamento exercitado no piloto; últimos movimentos são explicitamente parciais.
- Sondagens preservadas em `dados/validacao_fontes/`; coleta em `dados/brutos/`; cópia da origem em `dados/entrada/`.

## Implementação e decisões finais

- Entregues cadastro/importação, SQLite, DJEN, e-SAJ, regras versionadas, comparação de rodadas, fila, revisão registrada, Excel/HTML e sete comandos CLI. Testes consolidados por comportamento, sem módulos vazios para reproduzir a lista inicial do plano.
- Ruling: não enumerar foros nem automatizar eproc sem contrato verificado. Alias redundante de Strategi já é abrangido pela variante validada; expansão não validada de CF não foi promovida a busca automática.
- Ruling: conferência do piloto é leitura assistida de trechos selecionados dos 50 casos. Não alegar revisão humana ou auditoria dos autos; notas separadas não promovem eventos.
- Ruling: preservar pasta e branch existentes, conforme autorização. Menu de integração da skill de conclusão não se aplica a merge/push, fora desta entrega. Nenhuma limpeza de trabalho concorrente.

## Revisão independente e correções

Uma revisão final por agente foi realizada conforme a skill de execução. Achados relevantes corrigidos com regressões:

- Falha e-SAJ não substitui capa válida; movimentos têm evidências próprias e não somem ao sair da página de últimos movimentos.
- Vínculos recalculados atomicamente com a página; cancelamento explícito rebaixa identidade. Versão v1 → v2 → v1 volta corretamente à cabeça atual.
- Bloqueio suspende a instância da fonte entre fases; captcha em AJAX não vira histórico completo.
- Assinaturas de páginas e subdivisões persistem para retomada. Total inconsistente e página repetida ficam parciais.
- Ciclo mensal de 90 dias congelado até concluir; fila reveza fundos, distingue tentativa de dados colhidos e adia falhas recentes.
- Cancelamentos e revisões mantêm histórico; exportação não consome snapshot. Relatório mostra consultas ausentes, tentativas, cronologia incerta e processos versus vínculos.
- Negativas, hipóteses e pedidos não viram confirmação. Regressões reais cobrem arquivamento/quitação futuros, cessão sem documento, teoria de penhora e formas de homologação.

## Aceite observado

- Piloto real: 50 casos, dez por fundo; 574 publicações DJEN; 48 vínculos nominais e dois pendentes.
- Detalhe: dez capas/históricos parciais, 36 sem conector, três não localizados e um número divergente. Zero históricos integrais declarados.
- Descoberta: 18 requisições / sete consultas de 22–28/11/2026; depois 50 requisições por CNJ. Histórico amplo não executado.
- Origem: 1.663 linhas reconciliadas, zero pendências de importação, hash intacto; reimportação acrescenta zero linhas. Reprocessamento da regra 3 não duplica eventos.
- Testes finais: `pytest tests fundos_npl/tests -q --tb=short` → **766 passed in 3.63s**, incluindo 55 locais.
- Excel reaberto e conferido estruturalmente. Inspeção visual impedida por host CUA indisponível; servidor somente local encerrado em seguida.
- Resultados em `RESULTADO_PILOTO.md`; notas, evidências, seleção e relatórios nas pastas ignoradas. Nenhum agendamento criado.
