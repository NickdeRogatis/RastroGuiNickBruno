# Score por fase do imóvel, acordo recente e partes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Priorizar imóvel identificado antes de avaliação/leilão e acordo recente em outro processo; acrescentar bônus fundamentados para espólio e codevedor.

**Architecture:** Evoluir o pacote `djen` existente, sem criar a camada completa de triagem do plano geral. Extrair eventos datados, consolidar fase e partes, cruzar acordos e só então pontuar. Separar evidências dos pontos e manter os consumidores de planilhas compatíveis.

**Tech Stack:** Python ≥3.12, dataclasses, biblioteca padrão, openpyxl, pytest; sem novas dependências.

**Spec:** [Decisões da reunião](../specs/2026-11-29-triagem-reuniao-design.md), com recorte e propostas detalhados abaixo. Este documento detalha e substitui a tarefa de score do [plano geral](2026-11-29-triagem-reuniao.md) para esta entrega; não executa as demais frentes.

**Estado adicional encontrado:** já existe `src/guicredito/historico/`, que consulta processos por nome e produz marcas de acordo/pagamento/penhora. `ProcessoPessoa` guarda marcas e trechos, mas não datas individuais dos eventos; `recebido_em` é distribuição, não data do acordo. Não duplicar essa busca nem usar suas contagens como bônus automático. A primeira entrega abaixo pontua os eventos disponíveis no DJEN; adaptar resultados consultados para eventos datados é uma extensão posterior. Há alterações locais em andamento nesse módulo e em `READING.md`; preservar e conciliar essas mudanças antes de executar este plano.

## Global Constraints

- Esta entrega é somente o plano. Pesos abaixo são proposta técnica inicial; não foram fixados numericamente na reunião.
- Preservar exclusão por acordo vigente no próprio caso e reentrada após descumprimento; preservar invalidação de penhora levantada por decisão. Essas proteções já existem no código atual.
- Não criar filtros de condomínio, RJ, grandes empresas, município nem conectores e-SAJ/eproc nesta entrega. Não executar rodada online de 20 dias.
- Score usa somente evidências disponíveis. Janela de cinco anos não implica que foram pesquisados cinco anos de histórico.
- Manter filtros de banco/idade. Como ajuste diretamente necessário à neutralidade de PJ, remover o corte automático de devedor somente PJ, preservando sua identificação.
- Manter testes offline com nomes fictícios; dados reais ficam fora do Git. Não sobrescrever planilhas, seleções ou revisões anteriores.

## Review Focus

1. Avaliação/leilão de carro ou referência a outro processo não deve penalizar imóvel do caso-alvo — tarefas 1 e 2.
2. Citação de acordo antigo em publicação recente não deve ganhar bônus de recência — tarefa 3.
3. Homônimos, espólio/inventariante e representante/parte não devem receber bônus por associação indevida — tarefas 3 e 4.
4. Cancelamento, levantamento e menções fora de ordem não podem ressuscitar automaticamente um imóvel como oportunidade — tarefa 2.
5. Mudança no ranking e novas colunas não podem ligar um lote antigo de pessoas a outro processo — tarefa 6.

## 1. Comportamento proposto

### Pontuação inicial

| Componente | Hoje | Proposta |
|---|---|---|
| Acordo em outro processo | +30 por nome; sem janela explícita | +20 confirmado e recente; +30 se menciona imóvel; +40 se há resultado patrimonial comprovado vinculado ao acordo. Só o maior nível. |
| Matrícula/imóvel identificado, ainda sem avaliação | Misturado com avaliação/penhora em +15 | +25 |
| Penhora de imóvel específica, antes da avaliação | +15, somável a outros sinais | +20; se também há identificação suficiente, usar +25, nunca +45 |
| Avaliação realizada ou homologação iminente | Pode ganhar +15 | 0 de bônus de imóvel e −20 por fase tardia |
| Leilão designado, realizado ou deserto | Leilão negativo ganha +20 | 0 de bônus de imóvel e −30 por fase tardia; não somar −20 e −30 |
| Espólio no polo devedor | Sem bônus próprio | +5 |
| Codevedor efetivo | Sem bônus próprio | +5 por caso, independentemente da quantidade |
| Devedor PJ | Caso só PJ é excluído | Neutro, apto a seguir para score |
| Penhora genérica/bem de família | +6 / +8 | 0; manter alerta, sem afirmar imóvel disponível |
| Bloqueio negativo, acordo frustrado e arquivo provisório | Até +15 de desgaste | 0; manter sinais visíveis |

Manter trânsito (+15 confirmado ou +10 por cumprimento, não ambos), veículo (+3), tipo de credor (+5, inclusive fundo nesta entrega) e descontos atuais. Compra por fundo e arquivamento favorável recente ficam para próxima etapa, pois precisam de contexto adicional. Nenhum desconto novo é inferido de simples silêncio do diário.

Fórmula: `max(0, acordo + imovel + transito + veiculo + credor + espolio + codevedor + descontos_legados + desconto_fase)`. `desgaste` permanece no modelo, com zero. Máximo teórico desta versão: **98**, sem descontos; não rotular como probabilidade de compra nem percentual.

### Fase e temporalidade

- “Traga a matrícula aos autos” vale identificação inicial somente se o contexto aponta imóvel concreto do devedor. Texto-padrão, hipótese e solicitação genérica de pesquisar imóveis valem zero.
- “Requer avaliação” não comprova avaliação realizada. “Juntado o laudo de avaliação do imóvel” é fase de avaliação.
- “Não havendo impugnação, homologa a avaliação” recebe a penalidade de fase tardia, com rótulo **avaliação aguardando homologação**, sem afirmar homologação consumada.
- Leilão deve estar relacionado a imóvel do caso. Menção genérica sem identificação do bem fica como alerta, sem penalidade automática.
- Reconstruir eventos por data e imóvel identificável (matrícula + cartório quando disponíveis). Matrículas de cartórios diferentes não são a mesma identidade. Ambiguidade de imóvel gera pendência.
- Menção posterior à matrícula não reverte avaliação/leilão anteriores. Cancelamento do leilão não apaga avaliação. Levantamento da penhora elimina o bônus associado ao imóvel atingido; não apaga penhora de outro imóvel identificado.
- Na primeira entrega, se qualquer imóvel do caso estiver comprovadamente em fase tardia, aplicar apenas a maior penalidade de fase e bloquear o bônus imobiliário do caso. Outro imóvel em estágio inicial aparece em alerta para revisão, sem compensação automática. Essa é uma proposta conservadora para casos com vários imóveis.
- Eventos incompatíveis na mesma data, sem ordem verificável, geram fase incerta e zero de bônus; conservar penalidade de fase tardia que esteja comprovada e não revogada. Nunca desempatar com ordem arbitrária de leitura do arquivo.

### Acordo recente e identidade

- Janela inclusiva de cinco anos de calendário até a data de referência da rodada, usando a **data da homologação/evento**, não ano do CNJ nem última publicação. Em 29/02, o limite de ano não bissexto será 28/02.
- Homologação constitutiva (“homologo o acordo”) sem data própria pode usar data da publicação como aproximação, identificada na saída. Referência retrospectiva (“acordo já homologado”) sem data não recebe bônus de recência.
- Acordo descumprido posteriormente não recebe bônus. Novo acordo posterior ao descumprimento pode receber, com sua própria data. Acordo do próprio CNJ nunca conta como histórico externo.
- Nome igual com três palavras continua útil para encontrar candidatos, mas **não confirma identidade**. Sem CPF/CNPJ correspondente ou vínculo revisado, guardar alerta, sem os +20/+30/+40.
- Para não depender de um conector novo, permitir arquivo opcional de vínculos revisados, referenciando os dois CNJs, devedor e evidências já disponíveis. O arquivo confirma identidade, não cria acordo nem imóvel ausente dos dados.
- “Imóvel no acordo” exige relação expressa com aquele acordo; simples menção a imóvel em outra decisão do processo não sobe o nível. Aquisição exige evidência de transferência/adjudicação, não apenas penhora ou homologação. A reunião permite pontuar penhora relacionada ao acordo como avanço, desde que comprovada.

### Espólio e codevedor

- Espólio conta quando integra o polo passivo; inventariante, herdeiro citado, espólio credor e terceiro não ganham bônus. Não converter nome do inventariante em devedor.
- Codevedor conta com dois ou mais devedores distintos identificados no polo passivo do caso, ou papel de coobrigação expressamente atribuído. Deduplicar aliases conhecidos e excluir representantes.
- O atual `avalista = PF + PJ` não é prova de aval nem de sociedade. Preservar leitura histórica do campo, mas deixar de usar essa inferência como justificativa ou rótulo na nova planilha.

## 2. Tarefas de implementação

### Tarefa 1 — Extrair eventos com origem e data

**Arquivos:** alterar `src/guicredito/djen/{modelos,sinais,casos}.py`; criar `src/guicredito/djen/eventos.py`; testes `tests/djen/test_eventos.py` e `tests/djen/test_sinais.py`.

**Interfaces:** definir `EventoScore(chave, processo, data_evento, data_publicacao, data_aproximada, imovel_id, sujeito, trecho, fonte, contexto)` em `modelos.py`; datas/identificadores ausentes aceitam `None`. `extrair_eventos(pub: Publicacao) -> tuple[EventoScore, ...]` em `eventos.py`. Acrescentar `eventos=()` a `ResumoPublicacao` e `Caso`, com valor padrão para compatibilidade.

- [ ] Escrever testes: matrícula específica → `imovel_identificado`; laudo juntado → `avaliacao_realizada`; fórmula condicional → `avaliacao_homologacao_pendente`; leilão de imóvel deserto → `leilao_deserto`. Verificar trecho, CNJ, data e link preservados.
- [ ] Testar pedido de avaliação, negação, texto-padrão, veículo e outro processo: nenhum evento imobiliário afirmativo indevido.
- [ ] Implementar extração reutilizando normalização e remoção de textos-padrão atuais. Conservar todas as ocorrências datadas; não usar apenas o último sinal por chave para resolver fase.
- [ ] Executar `.venv/bin/python -m pytest tests/djen/test_eventos.py tests/djen/test_sinais.py -q`: os novos testes falham antes e passam depois. Registrar commit da tarefa.

### Tarefa 2 — Resolver a fase imobiliária

**Arquivos:** criar `src/guicredito/djen/fases.py`; alterar `casos.py`; testes `tests/djen/test_fases.py` e `tests/djen/test_casos.py`.

**Interfaces:** `resolver_fase(eventos: tuple[EventoScore, ...]) -> ResumoImovel`; definir `ResumoImovel(fase, bonus, desconto, evidencias, pendencias)` em `modelos.py`. Acrescentar resumo opcional ao `Caso`. `fase` usa valores `sem_evidencia`, `identificado`, `penhorado`, `avaliacao`, `leilao`, `levantado`, `incerto`.

- [ ] Testar identificado `(25, 0)`, penhora específica `(20, 0)`, avaliação `(0, -20)` e leilão `(0, -30)` para `(bonus, desconto)`.
- [ ] Testar sequência matrícula → avaliação → matrícula: continua avaliação. Avaliação → leilão → cancelamento confirmado: não volta a identificado; preservar avaliação.
- [ ] Testar levantamento da penhora, posterior nova penhora expressa, dois imóveis distintos, matrícula sem cartório ambígua e atos contraditórios no mesmo dia.
- [ ] Implementar consolidação por evidência e regras da seção 1. Não eliminar registros usados para explicar uma fase anterior.
- [ ] Executar `.venv/bin/python -m pytest tests/djen/test_fases.py tests/djen/test_casos.py -q`; preservar regressões existentes de penhora levantada. Registrar commit.

### Tarefa 3 — Acordos recentes em outro processo

**Arquivos:** criar `src/guicredito/djen/acordos.py`; alterar `casos.py`, `pipeline.py` e `modelos.py`; testes `tests/djen/test_acordos.py`, `test_casos.py` e `test_pipeline.py`.

**Interfaces:** `marcar_acordos(casos: list[Caso], referencia: Iterable[Caso], *, data_referencia: date, vinculos: tuple[VinculoRevisado, ...] = ()) -> list[Caso]`; implementar em `acordos.py`, reexportar de `casos.py` durante migração. `VinculoRevisado(processo_alvo, processo_acordo, devedor_alvo, devedor_acordo, evidencia, revisado_em)` em `modelos.py`. `ler_vinculos(caminho: Path) -> tuple[VinculoRevisado, ...]` valida esquema/identidades; CLI opcional `--vinculos-acordos`.

- [ ] Testar limites exatos de cinco anos, 29/02, data futura, evento antigo republicado e evento sem data: só fatos elegíveis recebem bônus.
- [ ] Testar próprio processo e descumprimento posterior: zero; homologação nova posterior: elegível. Preservar retirada de `acordo_vigente` da seleção comercial.
- [ ] Testar homônimo apenas por nome: alerta e zero; vínculo revisado + acordo recente: 20; imóvel expressamente ligado: 30; resultado patrimonial comprovado: 40. Selecionar maior nível, sem somar vários acordos.
- [ ] Consolidar publicações do mesmo CNJ entre período e histórico **antes** de determinar vigência. Testar acordo no histórico com descumprimento no período.
- [ ] Implementar validação do arquivo opcional. Ele não pode confirmar vínculo com parte que não aparece no respectivo processo. Caso sem arquivo continua processável, com alertas de identidade.
- [ ] Executar `.venv/bin/python -m pytest tests/djen/test_acordos.py tests/djen/test_casos.py tests/djen/test_pipeline.py -q`; registrar commit.

### Tarefa 4 — Espólio, codevedor e neutralidade de PJ

**Arquivos:** alterar `src/guicredito/djen/{modelos,partes,casos,pipeline}.py`; testes `tests/djen/test_partes.py`, `test_casos.py`, `test_pipeline.py`.

**Interfaces:** estender `Parte` com `documento: str | None = None`, `papel: str | None = None`, `origem: str | None = None`; `Caso` recebe `devedores: tuple[Parte, ...] = ()`. `classificar_composicao(devedores: tuple[Parte, ...]) -> tuple[bool, bool]` em `partes.py`, retornando espólio/codevedor com as regras acima. Evidência textual acompanha as partes extraídas.

- [ ] Testar espólio devedor +5; espólio credor/inventariante citado +0; dois executados distintos +5; duplicata do mesmo devedor +0; representante não é codevedor.
- [ ] Preservar devedores PJ e nomes na apresentação; remover somente corte `so_empresa`. Não penalizar PJ identificada como “devedor não identificado”. Documentar contador legado `processos_so_empresa` como zero excluídos por essa regra, acrescentando contagem informativa de PJ quando necessário.
- [ ] Deixar de rotular mistura PF/PJ como “[avalista/sócio]”. Papel confirmado pode ser exibido; composição passiva não prova relação societária.
- [ ] Executar `.venv/bin/python -m pytest tests/djen/test_partes.py tests/djen/test_casos.py tests/djen/test_pipeline.py -q`; registrar commit.

### Tarefa 5 — Compor score e proteger ordem de preferência

**Arquivos:** alterar `src/guicredito/djen/{pontuacao,modelos,sinais}.py`; testes `tests/djen/test_pontuacao.py` e `test_sinais.py`.

**Interfaces:** manter `pontuar(caso: Caso) -> Pontuacao`; acrescentar `espolio=0`, `codevedor=0`, `versao="reuniao-2026-11-29-v2"` ao final de `Pontuacao`, preservando os oito argumentos posicionais existentes. `descontos` inclui fase tardia; fase e justificativa vêm de `ResumoImovel`. `ResumoRodada` recebe versão do score e cobertura histórica disponível.

- [ ] Trocar soma dos sinais imobiliários pelo resultado exclusivo de `resolver_fase`; elevar teto do acordo a 40. Sinais obsoletos não podem continuar somando por caminho alternativo.
- [ ] Zerar bônus de desgaste, bem de família e penhora genérica. Manter alertas e descontos legados. Conferir fórmula e máximo 98 com testes.
- [ ] Testar exemplos de cumprimento com credor empresa e nenhum outro sinal: identificado = 40; avaliado = 0; leilão = 0 (antes do piso, −5/−15). Com acordo patrimonial 40: identificado = 80, avaliado = 35, leilão = 25. Espólio e codevedor acrescentam 5 cada.
- [ ] Testar que soma de matrícula+penhora não duplica bônus; avaliação+leilão não duplica desconto; acordo no próprio processo não acrescenta histórico; total nunca negativo.
- [ ] Executar `.venv/bin/python -m pytest tests/djen/test_pontuacao.py tests/djen/test_sinais.py -q`; registrar commit.

### Tarefa 6 — Explicação na planilha, integração e validação

**Arquivos:** alterar `src/guicredito/djen/planilha.py`, `READING_SCORE.md`, `READING.md`, `COMANDOS_GUICREDITO.md`; testes `tests/djen/test_planilha.py`, `test_pipeline.py`, `tests/aprofundamento/test_aprofundamento.py`, `tests/pessoas/test_entrada.py`.

**Interfaces:** preservar colunas `#`, `Processo`, `Pontos` e contratos de seleção. Acrescentar colunas ao final: versão, fase do imóvel, pontos de acordo/imóvel/espólio/codevedor, descontos, data/CNJ do acordo e pendências. A aba Como ler contém todos os componentes e a cobertura da rodada.

- [ ] Mostrar rótulos coerentes com contribuição efetiva: imóvel avaliado não aparece como bônus de patrimônio. Explicar datas aproximadas e vínculo por nome pendente. Trecho principal deve vir de evidência que realmente pontuou; caso sem bônus usa justificativa/alerta.
- [ ] Remover afirmação “soma de 0 a 100”. Usar “score v2; máximo teórico 98, não é probabilidade”. Suspender faixas verde/amarelo de qualidade até calibração; ordenar numericamente e manter status/alertas legíveis.
- [ ] Testar a geração e consumo da nova planilha por aprofundamento e pessoas, bem como leitura de planilhas antigas. Arquivo de seleção anterior continua associado ao arquivo/ranking original; reordenação incompatível deve ser rejeitada.
- [ ] Executar `.venv/bin/python -m pytest -q`: todos passam. Antes de executar, consultar as instruções do ambiente para execução Python e comandos longos.
- [ ] Reprocessar um lote local fixo já disponível, em destino novo. Comparar ranking antigo/novo pelo CNJ; se não houver baseline salvo para o mesmo lote, registrar essa limitação e não inventar pontuação anterior.
- [ ] Preparar revisão de 10–20 casos: candidatos promovidos, rebaixados por avaliação/leilão e acordos pendentes de identidade. Registrar acertos/erros, ajustar pesos apenas com motivo e incrementar versão. Não depender dessa revisão para declarar testes técnicos concluídos, mas não declarar validação comercial sem ela.

## 3. Sequência e conclusão

Implementar 1 → 2 → 3 → 4 → 5 → 6. A fase imobiliária precisa de eventos; o score final precisa também de acordos e partes. Cada tarefa tem seus próprios testes, mas a mudança de comportamento deve ser entregue junto com integração e explicação da tarefa 6.

A entrega estará tecnicamente pronta quando imóveis avaliados/leiloados deixarem de ganhar bônus, acordos antigos ou não vinculados deixarem de receber pontuação plena, espólio/codevedor forem fundamentados nas partes, PJ puder receber score, e a planilha explicar cada contribuição. A revisão humana posterior calibra os pesos; não é necessária uma integração nova com tribunal para começar.
