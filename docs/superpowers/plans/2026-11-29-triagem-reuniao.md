# Adequação da triagem à reunião — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Selecionar oportunidades na cidade de São Paulo com os novos cortes, dados do tribunal e score alinhado à possibilidade de acordo e patrimônio identificado.

**Architecture:** Reaproveitar `djen` para descoberta, `aprofundamento` para consultas e `pessoas` para revisão. Acrescentar uma camada de triagem que integra evidências, decide elegibilidade e recalcula o ranking antes do corte final, preservando o score anterior e os arquivos originais.

**Tech Stack:** Python ≥3.12, dataclasses, Decimal, SQLite da biblioteca padrão, openpyxl e pytest. Sem nova dependência na primeira entrega.

**Spec:** [Decisões e interpretações](../specs/2026-11-29-triagem-reuniao-design.md). Esta proposta sucede as regras conflitantes do plano de 22/11; não altera documentos históricos.

## Global Constraints

- Foco inicial em processos da cidade de São Paulo; sem teto de valor.
- Dívida condominial, recuperação judicial e falência geram avisos, sem exclusão ou alteração de score por esses avisos. Decisão posterior de Nick detalhada no [plano de alertas](2026-11-29-alertas-condominio-rj-falencia.md).
- Pesos numéricos, janela de arquivamento, lista de mil empresas e interpretação de 20 dias abaixo são propostas, não decisões textuais da reunião.
- Dado ausente é desconhecido, não zero nem ausência de dívida. Toda decisão guarda motivo, fonte, data e trecho.
- Preservar dados anteriores e vínculo por CNJ; nomes, CPF/CNPJ, páginas e documentos reais ficam em `dados/` ou `saida/`, fora do Git.
- Testes com dados fictícios e sem rede; consultas reais somente na validação operacional. Este trabalho entrega o plano, não executa a coleta ou a abordagem.

## Review Focus

1. Homônimos e partes com vários polos não podem transferir acordos ou exclusões para pessoa errada — tarefas 1, 2 e 4.
2. Texto negado, hipotético ou citação de terceiro não prova condomínio, RJ, falência ou avaliação concluída — tarefas 2 e 5.
3. Uma publicação recente sobre evento antigo não renova a janela de cinco anos — tarefa 4.
4. eproc indisponível, captcha, ausência de valor e paginação incompleta não podem virar caso plenamente validado — tarefas 3 e 6.
5. Reordenar casos não pode ligar contatos/evidências a outro processo nem invalidar seleções antigas — tarefas 6 e 7.

## Diagnóstico do código atual

| Componente | O que existe | Mudança necessária |
|---|---|---|
| `djen/pipeline.py` | Cinco dias úteis por padrão; cortes de banco, só PJ e idade; limite antes de consultas | Rodada de 20 dias, permitir PJ, novos cortes e enriquecimento antes do ranking final |
| `djen/casos.py` | Escolhe um credor por precedência; guarda devedores PF; cruza acordo por nome com ≥3 palavras | Preservar todos os polos/identificadores, datas e evidências; reduzir falsos cruzamentos |
| `djen/casos.py:comarca` | Qualquer órgão com “regional” pode virar São Paulo | Mapeamento explícito de foros/municípios; desconhecido não vira capital |
| `djen/sinais.py` e `pontuacao.py` | Leilão negativo +20, imóvel penhorado/avaliado +15, desgaste até +15, fundo +5 | Distinguir fases, remover incentivos contrários à reunião, incorporar novos sinais |
| `aprofundamento/pagina.py` | Extrai valor da causa textual, partes e movimentações do e-SAJ | Normalizar valor, integrar no ranking, acrescentar caminho eproc validado |
| `aprofundamento/fluxo.py` | Seleção de até dez; evidências, cache e importação HTML; preserva score | Reutilizar consultas em lotes retomáveis e revisão de até 20, preservando rastreabilidade |
| `pessoas/entrada.py` | Confere posição/score da seleção e identifica partes | Compatibilizar seleção nova sem alterar vínculo dos lotes antigos |

Não foi localizado conector eproc implementado. O extrator e-SAJ existe, mas sua compatibilidade online não foi verificada nesta análise. `RastroCursor/` é uma implementação separada; este plano usa o pacote ativo em `src/guicredito/`.

## Ordem de entrega

1. **P0 — próxima rodada:** modelo de evidências, filtros, valor da causa, score por fase, planilha e revisão. Histórico eproc/manual pode entrar como cobertura parcial explícita.
2. **P1 — qualificação:** ampliar histórico de cinco anos, contar credores, analisar petições e consolidar endereços/resultados de acordos.
3. **P2 — frentes independentes:** referências de fundos e site/originação. Têm entregas próprias e não devem bloquear a triagem.

## Tarefa 1 — Preservar partes e criar contratos de triagem

**Arquivos:** alterar `src/guicredito/djen/{modelos,casos,partes}.py`; criar `src/guicredito/triagem/{__init__,modelos}.py`; testes em `tests/djen/test_casos.py` e `tests/triagem/test_modelos.py`.

**Interfaces propostas:** `ParteProcessual(nome, documento, tipo, polo, papel)`; `Evidencia(chave, processo, sujeito_id, imovel_id, data_evento, data_publicacao, fonte, trecho, confianca)`; `CasoEnriquecido(caso, partes, evidencias, valor_causa, status_consulta, cobertura)`; `DecisaoElegibilidade(status, motivos, pendencias)`. Identificadores ausentes aceitam `None`; dinheiro usa `Decimal | None`. `status` é `elegivel`, `excluido` ou `pendente`.

- [ ] Testar caso exclusivamente PJ preservando nome/CNPJ; dois credores incluindo grande empresa; espólio distinto do inventariante; PF+PJ não implica automaticamente avalista ou codevedor.
- [ ] Implementar coleção completa de partes no `Caso`, mantendo campos de apresentação antigos durante migração. Avalista/codevedor exigem papel documentado.
- [ ] Adicionar data e origem às evidências sem descartar ocorrências antigas pela chave do sinal. Separar evidência factual do peso do score.
- [ ] Verificar: `.venv/bin/python -m pytest tests/djen/test_casos.py tests/triagem/test_modelos.py -q`; todos passam. Registrar mudança em commit próprio ao executar o plano.

## Tarefa 2 — Elegibilidade e novos filtros

**Arquivos:** criar `src/guicredito/triagem/{elegibilidade,empresas,geografia}.py` e `config/triagem.toml`; alterar `djen/pipeline.py`; testes `tests/triagem/test_elegibilidade.py` e `tests/djen/test_pipeline.py`.

**Interface:** `avaliar_elegibilidade(caso: CasoEnriquecido, politica: PoliticaTriagem) -> DecisaoElegibilidade`. Definir `PoliticaTriagem` em `triagem/modelos.py`, carregada do TOML: município, versão da lista empresarial, critérios ativos e pesos. Cadastro empresarial local versionado em `dados/referencias/empresas.csv`, com CNPJ, nome, aliases, grupo, fonte, data e critério; fixture fictícia no Git.

- [ ] Testar exclusão por segredo, setor excluído e grande empresa em qualquer polo; `motivos` deve registrar todas as regras aplicáveis. Condomínio confirmado e RJ/falência pertinente apenas geram alertas e preservam elegibilidade, pontos e posição, conforme o plano específico.
- [ ] Testar que “sem dívida condominial”, “condomínio” como endereço, RJ de terceiro, nome empresarial parecido e menção a companhia aérea não causam exclusão. Incerteza relevante gera pendência.
- [ ] Remover o corte `so_empresa`. Aplicar regra de município usando mapeamento verificável; testar São Paulo, Campinas e foro “regional” de outro município. Localização ignorada fica pendente.
- [ ] Curar lista das maiores empresas com critério explícito; começar por nomes citados na reunião, marcando cobertura inicial incompleta. Expandir para mil somente após escolha da fonte e revisão de aliases/grupos. CNPJ exato tem precedência; nome aproximado exige conferência.
- [ ] Manter excluídos com motivos para auditoria. Crédito comprado por fundo é sinal negativo, não novo corte obrigatório.
- [ ] Verificar: `.venv/bin/python -m pytest tests/triagem/test_elegibilidade.py tests/djen/test_pipeline.py -q`; todos passam.

## Tarefa 3 — Valor da causa e consulta ao tribunal antes do ranking final

**Arquivos:** reaproveitar `src/guicredito/aprofundamento/{cliente,pagina,fluxo}.py`; criar `src/guicredito/triagem/{tribunais,eproc,cache}.py`; testes `tests/triagem/test_tribunais.py` e `tests/aprofundamento/test_aprofundamento.py`.

**Interfaces:** `consultar_processo(numero: str, provedor: str) -> ResultadoTribunal`; `parse_valor(texto: str | None) -> Decimal | None`. Definir `ResultadoTribunal` em `triagem/modelos.py`: CNJ, valor/texto original, partes, movimentos, provedor, status, data e evidências. Cache por CNJ/provedor/versão do extrator, com data preservada e atualização explícita.

- [ ] Testar `R$ 1.234.567,89 -> Decimal('1234567.89')`, vazio `-> None`, texto inválido como pendência, CNJ divergente rejeitado e valor acima de R$ 600 mil sem exclusão por teto.
- [ ] Adaptar resultado e-SAJ existente; reusar armazenamento/hash e diagnóstico. Não escrever outro extrator e-SAJ equivalente.
- [ ] Validar consulta pública eproc com documentação oficial vigente e uma amostra acessível; documentar campos, chave/autenticação e limites observados. Escolher provedor por evidência/encaminhamento, não apenas pelo ano do CNJ.
- [ ] Implementar adaptador eproc apenas para o caminho validado. Se depender de intervenção, registrar `acesso_manual_necessario` e permitir importação identificada; não interpretar falha como segredo ou falta de bens.
- [ ] Executar consultas em lotes retomáveis, com interrupção nos bloqueios já reconhecidos. Enriquecer sobreviventes dos cortes baratos; orçamento/limite de consultas deve deixar demais casos pendentes, não silenciosamente descartados.
- [ ] Verificar: `.venv/bin/python -m pytest tests/aprofundamento tests/triagem/test_tribunais.py -q`; testes passam. Registrar separadamente resultado do piloto online, sem alegar que testes de fixture comprovam acesso real.

## Tarefa 4 — Histórico do devedor, acordos e endereço

**Arquivos:** criar `src/guicredito/triagem/{historico,documentos}.py`; alterar `djen/casos.py`; testes `tests/triagem/test_historico.py` e `test_documentos.py`.

**Interfaces:** `resumir_historico(caso: CasoEnriquecido, eventos: list[Evidencia], referencia: date) -> ResumoHistorico`; `extrair_enderecos(texto: str, origem: str) -> list[EnderecoEvidenciado]`. Definir ambos os tipos de retorno em `triagem/modelos.py`, incluindo cobertura, confiança e pendências.

- [ ] Testar acordo em outro CNJ dentro de cinco anos, limite exato de calendário, evento antigo republicado, próprio processo, data ignorada e homônimos. CPF/CNPJ confirmado ou revisão de identidade permite bônus pleno; nome sozinho gera candidato a vínculo.
- [ ] Indexar eventos obtidos do tribunal, arquivos já coletados e importações. Não baixar cinco anos de diários indiscriminadamente nem interpretar `--historico 20` como pesquisa de cinco anos.
- [ ] Separar processos encontrados e credores distintos, deduplicando identidade e registrando cobertura/paginação. Trinta publicações de um credor não são trinta credores. Contagem incompleta é limite inferior.
- [ ] Registrar acordo com imóvel, penhora, transferência/aquisição e estágio efetivamente comprovado; não inferir aquisição só de homologação.
- [ ] Priorizar petição inicial acessível para endereço do devedor; registrar página/documento, data e papel. Distinguir endereço do devedor, advogado, credor e imóvel dado em garantia. No primeiro ciclo, aceitar texto extraído/importado com referência; PDF/OCR automatizado é extensão posterior.
- [ ] Verificar: `.venv/bin/python -m pytest tests/triagem/test_historico.py tests/triagem/test_documentos.py -q`; todos passam.

## Tarefa 5 — Score por evidência e fase do imóvel

**Arquivos:** alterar `src/guicredito/djen/{sinais,pontuacao,modelos}.py`; criar `src/guicredito/triagem/pontuacao.py`; testes `tests/triagem/test_pontuacao.py` e `tests/djen/test_sinais.py`.

**Interface:** `pontuar_enriquecido(caso: CasoEnriquecido, historico: ResumoHistorico, politica: PoliticaTriagem) -> ScoreExplicado`. Retorno em `triagem/modelos.py`: versão, total, componentes e evidências. Excluídos não participam do ranking; pendentes podem ter score preliminar, identificado como tal.

Pesos iniciais propostos para calibração, sem pretensão de prever probabilidade de compra:

| Componente | Proposta |
|---|---|
| Acordo confirmado em outro processo nos últimos cinco anos | 20; com imóvel citado, 30; com penhora/aquisição comprovada no contexto do acordo, 40. Usar apenas o maior nível. |
| Imóvel no processo-alvo | Identificado/matrícula solicitada, 25; penhora específica sem avaliação, 20; genérica, 0. Usar fase atual comprovada, sem soma de níveis. |
| Avaliação e alienação | Avaliação realizada/homologada ou fórmula de homologação condicional: −20; leilão designado/realizado/deserto: −30. Sem bônus positivo de imóvel simultâneo; cancelamento posterior exige reavaliação da fase. |
| Trânsito | Manter 15 confirmado ou 10 para cumprimento, sem acumular. |
| Espólio e codevedor | +5 cada, somente como partes/papéis confirmados. PJ: 0. |
| Substituição de garantia | +5 se houver outro processo pertinente confirmado; sozinha, alerta. |
| Arquivamento recente | +3 apenas associado a solução/acordo confirmado; falta de bens não ganha pontos. |
| Muitos credores | −20 para pelo menos 30 credores distintos confirmados; limiar é proposta a calibrar. |
| Crédito comprado por fundo | −20 com cessão/aquisição confirmada. Ser fundo, por si só: 0. |

Manter inicialmente veículo +3 e descontos legados de ausência de bens/prescrição/devedor não identificado e demais descontos atuais, todos discriminados e sujeitos à calibração. Remover bônus por bloqueio negativo, acordo frustrado e arquivamento provisório sem solução. Manter credor pessoa/empresa +5 por compatibilidade. Total mínimo zero; cores/faixas precisam acompanhar a nova distribuição, sem assumir que 75 continua sendo corte válido.

- [ ] Testar ordem: acordo com imóvel em outro processo > acordo sem imóvel; imóvel identificado antes de avaliação > avaliado > leilão, mantendo demais fatos iguais.
- [ ] Testar cronologia e frases “traga a matrícula”, “não havendo impugnação, homologa a avaliação”, “requer avaliação”, “leilão cancelado”; evitar soma de sinais de fases incompatíveis e de bônus repetidos.
- [ ] Testar PJ neutra, espólio/codevedor reais, 30 credores distintos, fundo sem compra e substituição de garantia isolada.
- [ ] Implementar score versionado e explicável; preservar pontuação antiga como baseline. A função antiga continua disponível para leitura de lotes históricos.
- [ ] Verificar: `.venv/bin/python -m pytest tests/djen/test_sinais.py tests/triagem/test_pontuacao.py -q`; todos passam.

## Tarefa 6 — Rodada de 20 dias e planilha integrada

**Arquivos:** criar `src/guicredito/triagem/{pipeline,__main__}.py`; alterar `djen/{pipeline,planilha}.py`, `aprofundamento/{fluxo,__main__}.py`, `pessoas/entrada.py`; atualizar `README.md`, `READING_SCORE.md`, `READING_APROFUNDAMENTO.md`, `COMANDOS_GUICREDITO.md`; testes `tests/triagem/test_pipeline.py`, `tests/djen/test_planilha.py`, `tests/pessoas/test_entrada.py`.

**Interface:** `rodar_triagem(inicio: date, fim: date, politica: PoliticaTriagem, pasta_saida: Path) -> Path`, exposta por `python -m guicredito.triagem --inicio AAAA-MM-DD --fim AAAA-MM-DD`. Extrair descoberta sem corte final de `djen/pipeline.py`, preservando o comando antigo.

- [ ] Testar 20 dias corridos inclusivos, sem confundir fins de semana/dias sem caderno com coleta realizada; corte final apenas após enriquecimento e score. Duplicatas de CNJ viram um caso.
- [ ] Gerar abas **Casos**, **Pendências**, **Excluídos**, **Publicações** e **Como ler**. Incluir valor/origem/data/status, município/endereço e confiança, fase do imóvel, condomínio, partes, histórico/cobertura, motivos de corte e parcelas do score.
- [ ] Registrar contagens exclusivas por status e contagens por motivo separadamente para não somar duas vezes processos com vários cortes.
- [ ] Permitir seleção/revisão de até 20 sem aumentar automaticamente concorrência no tribunal. Preservar `#`, `Processo`, `Pontos` e seleção por CNJ; novos lotes identificam versão do ranking, antigos continuam válidos.
- [ ] Testar integração de `pessoas`: após reordenação, não reaproveitar posição antiga como identidade; incompatibilidade de lote deve ser detectada, nunca remapeada silenciosamente.
- [ ] Verificar suíte completa: `.venv/bin/python -m pytest -q`; todos passam. Rodar piloto pequeno para validar acesso, depois janela completa com retomada.

Exemplo de janela, **se a execução fosse em 29/11/2026**: 09/11/2026 a 28/11/2026. Ajustar as datas ao dia real de execução. Publicar percentuais de casos com valor, consulta concluída, identidade confirmada e endereço; pendências e dias sem caderno continuam visíveis.

## Tarefa 7 — Revisão e calibração dos resultados

**Arquivos:** criar `docs/operacao/revisao-triagem.md`; criar `src/guicredito/triagem/revisao.py` e `tests/triagem/test_revisao.py`. Revisões nominais ficam em `saida/revisao/`.

**Interface:** `exportar_revisao(casos: list[dict], destino: Path) -> Path`; linhas ligadas por CNJ e versão do score, campos independentes para revisor 1 e 2, conclusão, motivo, evidência e correção sugerida.

- [ ] Entregar os mesmos 10–20 melhores aos dois revisores, além de pequena amostra de excluídos/pendentes para verificar falsos cortes.
- [ ] Incluir leitura dirigida do caso de substituição de garantia e dos embargos com confissão anulada. Localizar CNJs nos dados existentes; se não houver identificação suficiente, solicitar os números nessa etapa. Embargos podem ser evidência de caso relacionado mesmo não entrando na descoberta de cobranças.
- [ ] Comparar ranking antigo/novo, concordância entre revisores, proporção aproveitável e principais falsos positivos. Não converter as taxas informais “2 em 5”/“1 em 50” em meta ou previsão.
- [ ] Ajustar pesos a partir dos erros documentados, incrementando versão. Testar importação por CNJ e rejeição de feedback de versão incompatível: `.venv/bin/python -m pytest tests/triagem/test_revisao.py -q`.
- [ ] Formar lista comercial de até 40 casos revisados, sem preencher a cota com casos excluídos ou pendências críticas.

## Frente separada A — Referências de fundos

**Entrega:** protocolo em `docs/operacao/referencias-fundos.md` e base local em `dados/referencias/fundos.csv`. Não depende da nova pontuação para começar.

- [ ] Identificar qual publicação foi chamada de “diário de fundos”, sua fonte e disponibilidade; não assumir que já existe um feed integrado.
- [ ] Registrar fundo, documento/data, processo quando disponível, imóvel, matrícula/localização, estágio, preço se divulgado, compra de crédito versus compra do imóvel e motivo explicitamente declarado. Motivo inferido deve ser rotulado como hipótese; desconhecido permanece vazio.
- [ ] Conferir manualmente um piloto de dez aquisições documentadas e produzir padrões úteis para busca. Só depois propor novos sinais; evitar aprender apenas com vencedores sem casos comparáveis descartados.

## Frente separada B — Site e originação

**Entrega:** briefing em `docs/operacao/site-originacao.md`; implementação do site em projeto próprio após definição de nome e conteúdo. Não há frontend comercial no pacote examinado.

- [ ] Preparar estrutura simples: apresentação, compra de créditos, etapas da análise, equipe/empresa, escritório e canais oficiais. Usar nome provisório em rascunho; confirmar identidade, domínio e contatos antes de publicar.
- [ ] Reaproveitar o módulo `pessoas` para credor/advogado; manter score de oportunidade separado de dados de contato. Criar acompanhamento por CNJ: selecionado, revisado, contato validado, contatado, reunião, proposta, encerrado.
- [ ] Preparar roteiro de WhatsApp/ligação e reunião para os até 40 casos. Registrar retorno e motivo de recusa; não implementar disparo automático nesta entrega.
- [ ] Manter 10% e 15% como referências negociais, não regra automática nem promessa pública. Site e identidade devem ser revisados com dados reais antes da publicação.

## Critério de conclusão

O software estará alinhado quando os cortes aprovados forem explicáveis, PJ puder participar, o ranking não premiar chegada tardia ao leilão, valores e consultas pendentes estiverem visíveis, e a rodada de 20 dias puder ser revisada por CNJ. A validação comercial só termina com a leitura dos dois revisores; consulta indisponível ou cobertura histórica parcial precisam constar no resultado.

Decisões pendentes de negócio não impedem iniciar a base técnica: piso de valor (nenhum novo por padrão), dias corridos versus úteis (proposta: corridos), fonte/tamanho da lista empresarial (proposta: mil), alcance geográfico do imóvel, revisão dos filtros legados e nome da empresa.
