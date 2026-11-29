# Resultado do piloto — 29/11/2026

Piloto executado com fontes públicas reais. A seleção tem diversidade de classificação, tribunal e classe; não é amostra estatística do acervo. Arquivos em `saida/piloto_50_7a30ef4df3_2026-11-29/`.

| Fundo | Casos | Publicações DJEN distintas | Vínculo nominal | Vínculo pendente |
| --- | ---: | ---: | ---: | ---: |
| BlackPartners Miruna | 10 | 134 | 9 | 1 |
| Strategi Single Name NPL | 10 | 75 | 10 | 0 |
| SC1 (Smart Compass) | 10 | 103 | 10 | 0 |
| Alternative Assets I (BTG) | 10 | 106 | 10 | 0 |
| CF FIDC (Invista) | 10 | 156 | 9 | 1 |
| Total | 50 | 574 | 48 | 2 |

## Coleta e cobertura

Importação: 1.411 linhas de Acordos + 29 de A conferir + 223 de Tratativas = 1.663, todas aceitas após validação de CNJ. Aceitar uma linha não valida sua interpretação jurídica. Reimportar acrescentou zero linhas e o hash da entrada permaneceu intacto.

Descoberta de 22 a 28/11/2026: 18 requisições DJEN completaram sete consultas de variantes dos cinco fundos, com 1.352 itens recebidos antes de deduplicar. SC1 exigiu 12 páginas. Não são 1.352 novos processos nem acordos. A base resultante contém 2.794 CNJs candidatos, sendo 1.131 adicionais aos 1.663 importados; um CNJ tem vínculos candidatos com dois fundos. Os candidatos adicionais não receberam a conferência dos 50 casos.

Para os 50 selecionados houve mais 50 requisições por CNJ, sem filtro temporal; todas concluíram segundo o total informado pela API. As 574 publicações representam o que o DJEN disponibilizou, sem certificar completude histórica ou acesso aos autos.

| Detalhe do tribunal | Casos |
| --- | ---: |
| Capa e movimentos obtidos, histórico parcial | 10 |
| Tribunal/instância sem conector nesta versão | 36 |
| Não localizado no e-SAJ consultado | 3 |
| Número retornado divergente, detalhe rejeitado | 1 |
| Histórico de detalhe integral confirmado | 0 |

## Conferência e correções

Leitura assistida do trecho recebido e de até dois trechos externos selecionados por caso. As 50 notas estão na última coluna de Casos e em `CONFERENCIA_ASSISTIDA.md`. Não foi revisão humana nem leitura integral das publicações.

Resultado dessa leitura limitada: 16 compatíveis com o trecho, 12 divergências de contexto, 20 a conferir e 2 vínculos pendentes. Não é estimativa de precisão do classificador ou da planilha: há categorias diferentes e leitura parcial.

Problemas encontrados: instruções padronizadas confundidas com tratativas, audiência apenas agendada, pedidos sem decisão, referência a outro processo, cessão genérica e arquivamento futuro. Também havia homologação expressa nas formas “HOMOLOGA-SE” e “composição da demanda”, que a regra inicial não capturava.

As correções ganharam regressões e foram aplicadas ao cache sem novas consultas. A regra 3 produz 268 observações atuais nos 50 casos: 199 detectadas automaticamente e 69 a conferir. São observações com trechos, inclusive de fontes diferentes; não equivalem a 268 fatos, acordos ou títulos distintos. Nenhum evento recebeu confirmação humana automática.

## Verificação

- 766 testes passaram; 55 pertencem a `fundos_npl`.
- Reimportação real sem linhas novas e reprocessamento real sem duplicação; retomada, cancelamento e falhas exercitados com fontes sintéticas.
- Excel reaberto: quatro abas, 50 casos, dez por fundo, 50 notas, filtros e cabeçalhos fixos; textos externos permanecem strings.
- Respostas e origem preservadas localmente; dados reais fora do git.
- Inspeção visual tentada, mas host do navegador indisponível; conteúdo e estrutura conferidos por leitura dos arquivos.

Não houve coleta histórica ampla, instalação de agenda, serviço pago, envio a terceiros ou pesquisa de outros créditos dos devedores. Próximo avanço técnico: conectores dos tribunais presentes na seleção e ampliação da descoberta com limites e retomada.
