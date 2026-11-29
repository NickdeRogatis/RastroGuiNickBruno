# Rastreamento dos fundos NPL

Implementado e executado em 29/11/2026 nesta pasta independente. Importa a planilha, descobre casos no DJEN, coleta publicações por CNJ, consulta detalhes públicos TJSP/e-SAJ e entrega Excel/HTML com evidência e cobertura.

## Entrega do piloto

- [Planilha dos 50 casos](saida/piloto_50_7a30ef4df3_2026-11-29/rastreamento.xlsx)
- [Relatório HTML](saida/piloto_50_7a30ef4df3_2026-11-29/relatorio.html)
- [Resultado e limitações](RESULTADO_PILOTO.md)
- [Conferência assistida caso a caso](saida/piloto_50_7a30ef4df3_2026-11-29/CONFERENCIA_ASSISTIDA.md)

Foram importadas 1.663 linhas, sem pendências de importação. O piloto contém 10 casos de cada fundo: BlackPartners Miruna, Strategi Single Name NPL, SC1 (Smart Compass), Alternative Assets I (BTG) e CF FIDC (Invista).

As consultas DJEN concluíram para os 50 CNJs, com 574 publicações distintas. Há 48 vínculos nominais e 2 pendentes; nenhum documental. Dez casos receberam capa e movimentos parciais do e-SAJ. Os outros 40 têm motivo de pendência explícito. Consulta DJEN concluída não significa autos completos.

A última coluna de Casos contém conferência assistida de trechos dos 50 registros. Algumas classificações recebidas confundem pedido, audiência, condição futura ou acordo de outro processo com o fato pesquisado. As notas não constituem auditoria integral nem revisão humana.

## Operação

Execute na raiz do projeto com seu ambiente Python. Nesta instalação, o executável validado é `.venv/bin/python`. Agentes devem consultar `get_python_environment` antes de cada execução.

```sh
# Repetir o piloto: reaproveita DJEN concluído; pode tentar detalhes parciais novamente.
.venv/bin/python -m fundos_npl piloto --planilha /Users/nickderogatis/Desktop/Acordos_Fundos_NPL.xlsx --hoje 2026-11-29

# Importar sem rede.
.venv/bin/python -m fundos_npl importar --planilha /Users/nickderogatis/Desktop/Acordos_Fundos_NPL.xlsx

# Descobrir por nomes dos fundos no DJEN.
.venv/bin/python -m fundos_npl descobrir --inicio 2026-11-22 --fim 2026-11-28 --limite 500

# Rodada incremental e reconciliação dos últimos 90 dias quando vencida.
.venv/bin/python -m fundos_npl atualizar

# Reinterpretar somente o cache, sem rede.
.venv/bin/python -m fundos_npl reprocessar

# Exportar sem alterar o snapshot de comparação.
.venv/bin/python -m fundos_npl exportar
```

`descobrir` também aceita `--fonte esaj` para busca por CNPJ. Nesse modo, as datas exigidas pela interface não filtram a consulta: a fonte recebe somente o documento. `atualizar` usa até 500 requisições DJEN (100 para fundos, 400 para CNJs) e 100 detalhes, com retomada e revezamento. Há intervalo de cinco segundos por domínio, timeout de 30 segundos e suspensão diante de bloqueio. Não há agenda instalada nem promessa de cobertura de toda a base em uma rodada.

Para revisão fundamentada, copie o ID da aba Eventos:

```sh
.venv/bin/python -m fundos_npl revisar --evento ID --decisao a_conferir --motivo 'Referência a acordo em outro processo'
.venv/bin/python -m fundos_npl exportar
```

Decisões: `confirmado`, `invalidado` e `a_conferir`. A revisão acompanha evidência e trecho: mudança na regra preserva a decisão; conteúdo alterado exige nova conferência. `detectado` é apenas extração automática. As notas do piloto não confirmam eventos automaticamente.

## Dados e alcance

- `dados/rastreamento.sqlite`: registros, vínculos, evidências, consultas, tentativas e revisões.
- `dados/brutos/`: respostas por SHA-256; `dados/entrada/`: cópia da origem; `dados/validacao_fontes/`: sondagens.
- `saida/<rodada>/`: Excel com Resumo, Casos, Eventos e Cobertura, além de HTML. Exportação comum cobre a base toda; a pasta do piloto contém os 50 selecionados.
- `conferencia_assistida.json` na pasta da saída acrescenta notas à última coluna de Casos em nova exportação para essa pasta.

Dados reais e saídas são ignorados pelo git. Preserve `dados/` inteira, incluindo SQLite e respostas brutas, para retomar. O arquivo original do Desktop não foi alterado.

Os indicadores contam processos, não títulos ou acordos distintos. Outros participantes não são automaticamente devedores; valor da causa não é saldo; homologação não comprova pagamento; participação histórica não prova titularidade atual. Consolidar a mesma dívida entre processos relacionados ainda exige conferência.

DJEN: filtros e paginação verificados, sem certificação de cobertura nacional integral. Detalhe: TJSP/e-SAJ de primeiro grau; eproc, segundo grau e outros tribunais ficam pendentes. Não há login, serviço pago ou contorno de captcha. [Contratos das fontes](fontes.md).

## Validação

`pytest tests fundos_npl/tests -q --tb=short`: **766 testes passaram**, incluindo **55 desta frente**. Cobrem importação, retomada, cancelamento, paginação, limites, evidências, fila e regressões das ambiguidades do piloto. Excel final reaberto: quatro abas, 50 casos, dez por fundo, 50 notas, filtros, cabeçalhos fixos e ausência de fórmulas vindas das fontes. A inspeção visual foi tentada, mas o host do navegador estava indisponível.

Histórico amplo desde 01/01/2025, novos conectores, agenda e pesquisa de outros créditos dos devedores ficam para etapas posteriores. [Desenho](DESENHO.md), [plano](PLANO.md), [execução](EXECUCAO.md).
