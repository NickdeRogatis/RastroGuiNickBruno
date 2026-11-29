# Rastreamento dos cinco fundos NPL

Data: 29/11/2026. Desenho proposto para o plano solicitado pelo Nick. Nenhum coletor foi implementado ou executado nesta etapa.

## Objetivo e escopo

Criar uma base atualizável dos processos em que participam os cinco fundos da planilha. Descobrir casos, acompanhar movimentações, identificar acordos e preservar a evidência de cada informação. Este é o ponto de partida escolhido pelo Nick em 29/11: pesquisar os casos dos próprios fundos, numa frente separada.

Inclui pessoas físicas e empresas, todas as classes processuais encontradas e todos os papéis do fundo. O vínculo com o fundo pode estar confirmado ou pendente. A visão de cobranças será um filtro, não uma exclusão durante a coleta.

Buscar outros títulos dos devedores, atribuir score de investimento, calcular recuperação financeira, obter contatos e abordar credores ficam para outra etapa. Ainda não sabemos a finalidade comercial final. Isso não impede construir o rastreamento.

## Cadastro inicial

Nomes e documentos extraídos de `Resumo!A5:B9` e `Metodologia e fontes!B4:B6` de `/Users/nickderogatis/Desktop/Acordos_Fundos_NPL.xlsx`. São dados recebidos, não uma certificação cadastral atual.

| Identificador | Fundo na planilha | CNPJ | Termos iniciais de descoberta |
| --- | --- | --- | --- |
| miruna | BlackPartners Miruna | 17.093.144/0001-32 | BLACKPARTNERS MIRUNA; MIRUNA; BACKPARTNERS MIRUNA |
| strategi | Strategi Single Name NPL | 44.076.714/0001-59 | STRATEGI SINGLE NAME; STRATEGI SINGLE NAME NPL |
| sc1 | SC1 (Smart Compass) | 55.469.182/0001-36 | SC1 FUNDO DE INVESTIMENTO |
| alternative_assets_i | Alternative Assets I (BTG) | 24.194.675/0001-87 | ALTERNATIVE ASSETS I |
| invista_cf | CF FIDC (Invista) | 23.200.289/0001-98 | INVISTA CF; CF FUNDO DE INVESTIMENTO EM DIREITOS CREDITORIOS |

A última variante de CF é uma expansão a validar no piloto. Os demais termos são nomes ou buscas descritos no arquivo. Manter a origem de cada variante. Armazenar CNPJ como texto de 14 dígitos, preservando a apresentação original. Não procurar apenas `CF`, `SC1`, `BTG` ou `Smart Compass` e tratar os resultados como vínculos confirmados. `ALTERNATIVE ASSETS I` não pode capturar `II`, `III` etc. como se fossem o fundo I.

Correspondência de CNPJ em uma parte estruturada confirma o vínculo cadastral do fundo naquela fonte. Nome completo ou variante específica em parte estruturada sustenta vínculo nominal, distinguido do documental. Menção no texto ou termo amplo gera candidato a conferir. CNPJ explícito conflitante impede confirmação por nome.

## O que a planilha fornece

| Aba | Linhas de dados |
| --- | ---: |
| Acordos | 1.411 |
| A conferir | 29 |
| Tratativas | 223 |
| Total | 1.663 |

As 1.663 linhas têm números de processo distintos na representação recebida e 1.663 pares fundo/processo. A importação ainda verificará normalização e dígitos verificadores. Linhas inválidas serão preservadas como pendências. A planilha contém uma seleção por sinais de acordo e negociação, não o acervo completo dos fundos. Os totais de Jusbrasil, DJEN e e-SAJ no resumo são históricos, têm coberturas diferentes e não devem ser somados.

Na coluna Tribunal das três abas há 1.018 registros TJSP, 265 TJSC e 153 TJPR. Esses três somam 1.436 dos 1.663 registros. A ordem proposta para detalhamento é TJSP, TJSC e TJPR; a descoberta no DJEN deve alcançar os tribunais disponibilizados pela fonte.

Importar também trechos, datas, observações e hyperlinks reais das células. A classificação recebida deve continuar identificada como `planilha_recebida`; não vira automaticamente classificação confirmada pelo novo rastreador. Nunca inferir o devedor a partir de toda a coluna `Outras partes`.

## Abordagem

Foram consideradas: apenas importar a planilha; consultar cada tribunal desde o início; ou combinar a base recebida, descoberta no DJEN e detalhamento por tribunal. A proposta é a terceira. Aproveita casos conhecidos para comparação e acrescenta descoberta própria sem exigir todos os conectores antes de uma primeira entrega.

```mermaid
flowchart LR
    F[Cinco fundos e suas variantes] --> D[Descoberta no DJEN]
    F --> T[Busca por documento nos tribunais compatíveis]
    P[Planilha recebida] --> B[Base de processos e vínculos]
    D --> B
    T --> B
    B --> C[Consulta de capa e movimentações]
    C --> E[Eventos com fonte e trecho]
    E --> R[Relatório de casos e mudanças]
    C --> L[Pendências e cobertura]
    L --> R
```

### 1. Verificar os acessos antes da coleta em escala

Fazer consultas pequenas e registrar campos, paginação, limites, datas disponíveis e exemplos de resposta. O endereço e o contrato da busca de comunicações do DJEN precisam ser verificados; o projeto atual só implementa download de cadernos por tribunal/data. Não presumir que a pesquisa por CNPJ está disponível no DJEN. A documentação oficial consultada descreve pesquisa por nome da parte ou número do processo [S1].

O TJSP documenta consulta pública unificada por número e acesso a e-SAJ/eproc [S2]. Isso não comprova que pesquisas por parte ou coleta automática funcionem sem restrições. Validar separadamente descoberta por CNPJ, consulta por número e leitura de movimentações. Se uma capacidade não funcionar, registrá-la como indisponível e continuar com as fontes compatíveis.

### 2. Carregar a base conhecida e descobrir casos

- Importar as três abas, com referência à linha original e hash do arquivo.
- Pesquisar cada variante aprovada do fundo no DJEN. Quando suportado, complementar com CNPJ nos portais dos tribunais.
- Período inicial proposto: **01/01/2025 até o dia anterior à execução**. Preservar os casos mais antigos recebidos na planilha. O histórico anterior será uma carga adicional com início explícito, sem interpretar um mês vazio como fim de cobertura.
- Dividir a busca histórica em meses e, ao atingir um limite documentado ou detectado, subdividir em dias. Se mesmo um dia não puder ser esgotado, marcar o intervalo como parcial. Nunca declarar uma lista completa por ter atingido um teto interno.
- Para cada intervalo, completar todas as páginas ou registrar o que faltou. Para fonte sem total, exigir o fim de paginação definido no contrato validado.
- A busca por fundo identifica casos candidatos. Para casos já conhecidos, consultar também por número quando a fonte permitir; assim uma publicação sem o nome do fundo não fica dependente da busca nominal.

Se a busca direcionada no DJEN não estiver disponível, avaliar os cadernos por tribunal/data já suportados pelo projeto. Essa alternativa terá cobertura explicitamente limitada aos tribunais e dias processados, sem alegar descoberta nacional completa. Não iniciar download nacional de cadernos históricos como fallback automático.

### 3. Detalhar os processos

Na primeira versão, implementar o detalhamento público do TJSP/e-SAJ e o reconhecimento de encaminhamento ao eproc. Consulta automática ao eproc só entra quando o piloto validar acesso e estrutura; até lá, mostrar `conferir_eproc` com link oficial. TJSC/TJPR permanecem cobertos pelas publicações coletadas até ganharem conectores próprios.

Registrar órgão, classe, assunto, partes com papéis, valor disponível e sua natureza, situação informada, movimentações e data da consulta. Separar tribunal da publicação, tribunal de origem do número CNJ e instância da consulta. Uma publicação do STJ pode citar número originário de outro tribunal: isso não é uma chave nova de dívida nem autorização para encaminhar tudo ao e-SAJ.

Relacionar execução, embargos e recursos apenas quando houver referência explícita. Número CNJ identifica processo, não título ou acordo. Os relatórios contarão processos e vínculos, sem somar valores como se todos fossem dívidas independentes.

### 4. Extrair eventos com evidência

Tipos iniciais: `tratativa`, `acordo_noticiado`, `acordo_homologado`, `suspensao_por_acordo`, `pagamento_parcial`, `quitacao_confirmada`, `descumprimento`, `penhora`, `pesquisa_patrimonial_negativa`, `cessao`, `arquivamento`, `extincao` e `outro`.

Cada evento tem data do ato quando explícita, data de publicação/coleta separadas, trecho original, fonte, identificador da evidência e versão da regra. Hipóteses, negativas, citações de jurisprudência e atos de terceiros não viram eventos confirmados deste processo. Referência a um artigo, isoladamente, não comprova pagamento ou ausência de bens. Um pedido e a decisão que o examina precisam ser distinguidos dentro do texto; a mera palavra `pedido` não elimina uma decisão real.

Preservar a sequência dos eventos. Um acordo anterior não apaga um descumprimento posterior. Datas ausentes ou ordens conflitantes produzem pendência, sem inventar cronologia. Arquivamento não significa pagamento e ausência de evento de encerramento não significa processo ativo. Situação desconhecida permanece desconhecida.

Manter trilha das correções humanas e das versões do classificador. A confirmação humana é uma anotação, não edição do documento original. Para o mesmo conteúdo, a revisão prevalece sobre uma reexecução ou mudança da regra e só outra revisão explícita a substitui. Conteúdo alterado exige nova conferência; não herda a aprovação nem a rejeição anteriores. O cancelamento explícito retira a evidência da visão atual mesmo que tivesse confirmação humana, preservando a revisão no histórico.

O modelo guarda ocorrências por evidência: a mesma homologação pode ter observações na planilha, no DJEN e no tribunal. A aba Eventos distingue essas observações. Só relacionar como o mesmo ato quando houver referência explícita ou coincidência de CNJ, tipo, data do ato e trecho normalizado; sem isso, manter a relação indeterminada. O resumo conta **processos distintos com cada tipo de evento**, não quantidade de acordos distintos. Os destaques são agrupados por processo e tipo, com todas as evidências novas listadas, para não produzir três alertas para o mesmo caso. Nova evidência de tipo já conhecido não significa automaticamente um novo acordo.

### 5. Acompanhar alterações

Rotina proposta, ainda não agendada: descoberta e verificação de publicações uma vez por dia, até D-1, com sobreposição de 7 dias corridos; revisão mensal dos 90 dias anteriores para retificações. Tratar o restante do histórico como passível de atualização fora dessa janela, não como imutável.

Cada par fonte/fundo/consulta tem seu próprio avanço e histórico de intervalos concluídos. Não avançar sobre intervalo falho ou truncado. Reexecuções não duplicam processos, publicações ou eventos. Se a fonte fornecer ID e versão, usar ambos. Se um ID mudar de conteúdo, guardar nova versão e recomputar os eventos. Cancelamento explícito invalida seus eventos derivados, preservando o histórico. A simples ausência em uma busca futura não apaga registros.

Reconsultar capas em uma fila diária, sem prometer revisão semanal de todo o acervo. Padrão proposto: no máximo 100 consultas de detalhe por execução. Reservar 50 vagas aos casos consultáveis com maior tempo desde a última consulta bem-sucedida, incluindo nunca consultados; as demais 50 priorizam publicação nova. Se uma fila não consumir sua reserva, a outra aproveita. Usar revezamento entre fundos nos empates e uma só consulta de detalhe por CNJ por rodada. Falhas de acesso são suspensas por fonte, e conectores ainda ausentes ficam fora da fila executável, em pendências. O relatório mostra o atraso individual. Esse teto não limita a lista de casos descobertos.

A descoberta tem orçamento inicial de 500 requisições DJEN por execução, com revezamento entre fundos e consultas por CNJ, retomando cursores interrompidos. Ao atingir o orçamento, salvar a fila como parcial. A frequência diária é de execução, não garantia de esgotar o acervo diariamente. Nenhum checkpoint global pode esconder uma consulta atrasada.

Uma requisição por vez por fonte, intervalo inicial de 5 segundos e sem retry automático na primeira versão. Timeout de 30 segundos. HTTP 401/403/429, captcha ou layout desconhecido suspendem aquela fonte e salvam o parcial. Não contornar desafios nem transportar sessão autenticada do navegador. Outras fontes independentes continuam. A próxima execução pode retomar as pendências.

## Dados e entregas

Base local SQLite e respostas originais versionadas por hash em `fundos_npl/dados/`, ignoradas pelo git. Cada evidência aponta para seu arquivo, URL/consulta e horário. Excel em `fundos_npl/saida/<rodada>/rastreamento.xlsx`, também ignorado.

| Entidade | Identidade e conteúdo essencial |
| --- | --- |
| Fundo | CNPJ, nome recebido, variantes e origem de cada variante |
| Processo | CNJ normalizado; entrada inválida permanece como pendência de origem |
| Vínculo | Fundo + processo, papel, evidência, confirmação documental/nominal/pendente |
| Publicação/observação | Fonte + ID ou hash estável, versões, datas, bruto, origem da importação |
| Evento | Evidência + versão da regra + tipo + trecho; confirmações e correções separadas |
| Consulta | Fonte, chave de consulta, intervalo, cursor, contagem, estado e motivo de interrupção |
| Relação processual | Dois processos + tipo + evidência que justifica a relação |

Excel com quatro abas: **Resumo** (por fundo e mudanças da rodada), **Casos** (uma linha por vínculo fundo/processo e pendências filtráveis), **Eventos** (evidências e histórico) e **Cobertura** (consultas concluídas, parciais e não realizadas). Cada caso distingue `última publicação`, `última consulta bem-sucedida` e `última tentativa`. O mesmo processo ligado a dois fundos aparece em dois vínculos, mas conta uma vez no total de processos distintos.

Os destaques da rodada são `processo_descoberto`, `novo_vinculo`, `nova_publicacao`, `evidencia_de_evento`, `retificacao` e `mudanca_de_situacao`. `evidencia_de_evento` agrupa processo e tipo, distinguindo primeira detecção de evidência adicional; não afirma um fato judicial novo só porque apareceu outra fonte. Descoberto hoje não significa ajuizado hoje. Importação inicial é identificada como carga inicial; não deve aparecer como centenas de novos acontecimentos judiciais.

## Piloto e critérios de sucesso

1. Importar e reconciliar as 1.663 linhas com aceitas + pendências, sem perda de origem.
2. Verificar a descoberta dos cinco fundos em um intervalo de 7 dias e a paginação em uma janela de volume maior.
3. Selecionar 10 registros por fundo da planilha, total de 50, ordenando por data recente e diversificando situação, classe e tribunal. Se uma categoria não existir, completar com a seguinte. A amostra inclui casos fora do TJSP para verificar a representação de cobertura parcial, não para prometer consulta de todos os portais.
4. Conferir identidade do fundo e evidências dos eventos nesses 50. Corrigir e reprocessar falsos positivos antes de ampliar. Medir concordâncias e divergências por tipo; não transformar a amostra em garantia de acurácia nacional.
5. Repetir a mesma rodada: nenhum processo, vínculo ou evento duplicado. Simular publicação corrigida e cancelada: histórico preservado e situação recalculada.
6. Interromper e retomar uma coleta: nada perdido, intervalos incompletos visíveis. Cada caso sem detalhe mostra exatamente o que falta.

## Arquitetura e reaproveitamento

Python >=3.12, `sqlite3`, `urllib`, `json`, `hashlib`, `openpyxl>=3.1`, `certifi` e `pytest>=8`, seguindo o projeto. Usar o SDK configurado no PyCharm para executar comandos. Código novo planejado em `fundos_npl/`, testes em `fundos_npl/tests/`. Nenhuma alteração no score ou nos comandos atuais. Não instalar dependências nesta etapa.

Podemos usar normalização textual e leitores de páginas como referência, isolados atrás dos novos conectores. Não chamar `djen.pipeline.rodar`: ele exclui empresas, acordos vigentes e outros casos que aqui queremos rastrear. Não reutilizar diretamente o validador CNJ de `aprofundamento`, limitado ao TJSP, nem a regra de histórico que presume atividade na falta de situação.

## Fontes verificadas nesta etapa

- **[S1]** [TJSC — Consulta de publicações no DJEN](https://www.tjsc.jus.br/web/processo-eletronico-eproc/-/consulta-de-publicacoes-no-diario-de-justica-eletronico-nacional-djen): documenta os filtros de consulta, incluindo nome da parte e número do processo. Não especifica contrato de API ou limites para coleta.
- **[S2]** [TJSP — Como consultar processos, manual de 26/01/2026](https://www.tjsp.jus.br/Download/EPROC/ManuaisPublicoExterno/1.5-EPROC-ADV-EXTERNO-TJSP-Como-consultar-processos_26.01.2026.pdf), pp. 3–4: consulta unificada sem login por número, com encaminhamento aos dois sistemas. As funções posteriores para advogado não foram presumidas públicas.
- **[S3]** [TJSP — Portal eproc](https://www.tjsp.jus.br/eproc): referência para migração e cronograma, a rever ao implementar cada conector.
- **[S4]** [CNJ — API pública do DataJud](https://www.cnj.jus.br/sistemas/datajud/api-publica/): fonte opcional futura de metadados e movimentações, não escolhida como mecanismo de descoberta por CNPJ. A página apareceu na busca, mas a abertura direta retornou 403 nesta sessão; o contrato não foi validado.

O trabalho desta etapa foi leitura da planilha, inspeção do código e consulta à documentação. Não foi testado o acesso automatizado aos processos dos fundos. O primeiro marco da implementação verifica essas capacidades com amostra pequena, sem depender de um endpoint presumido.
