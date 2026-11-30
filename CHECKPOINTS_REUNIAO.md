# Checkpoints das decisões da reunião

Última atualização: **29/11/2026**. Base: resumo da reunião fornecido na conversa e estado do projeto conferido nesta data.

Este é o checklist central do projeto. Ao concluir uma entrega, atualizar os itens correspondentes neste arquivo e registrar data e evidência no histórico abaixo.

## Como acompanhar

- `[x]` = concluído no alcance descrito, com evidência disponível.
- `[ ]` = ainda há trabalho. Um módulo existir não significa que toda a decisão foi atendida.
- Itens parciais estão separados entre a parte pronta e o complemento pendente.
- Código e revisão humana são checkpoints diferentes. Testes passando não substituem a avaliação comercial dos casos.
- Ao concluir: trocar `[ ]` por `[x]`, acrescentar a evidência e atualizar a data deste documento. Se uma verificação revelar que o requisito deixou de ser atendido, reabrir o item e explicar no histórico.

## 1. Score e sinais de oportunidade

- [x] Priorizar imóvel identificado antes de avaliação ou leilão.
- [x] Retirar bônus por avaliação e leilão negativo; aplicar penalidade de fase tardia sem duplicar descontos.
- [x] Respeitar cronologia, cancelamento do leilão e levantamento da penhora.
- [x] Aplicar janela de cinco anos para acordo em outro processo, com identidade confirmada e data do evento.
- [x] Aumentar o peso quando o acordo envolve imóvel ou resultado patrimonial comprovado, conforme as evidências disponíveis.
- [x] Dar bônus a espólio no polo devedor, sem confundir inventariante com devedor.
- [x] Dar bônus a codevedor confirmado, sem duplicar partes ou contar representantes.
- [x] Permitir devedor somente PJ, sem bônus específico nem exclusão automática por ser PJ.
- [x] Mostrar fase, versão, componentes do score, origem do acordo e pendências na planilha.
- [x] Validar tecnicamente o score v2: 711 testes passaram na entrega; revisão independente produziu correções com testes de regressão.
- [ ] Contar credores distintos do devedor, registrar cobertura da pesquisa e reduzir o score quando houver muitos credores.
- [ ] Distinguir arquivamento recente favorável de arquivamento por ausência de bens, provisório ou apenas futuro; pontuar conforme contexto.
- [ ] Detectar substituição de garantia e relacioná-la a outros imóveis/processos antes de conceder bônus.
- [ ] Identificar aquisição/cessão do crédito a um fundo e reduzir a prioridade quando confirmada.
- [ ] Calibrar os pesos com a revisão humana dos casos; registrar a versão e o motivo de cada ajuste.

Evidências: [regras do score](READING_SCORE.md), [plano executado](docs/superpowers/plans/2026-11-29-score-fase-acordo-partes.md), testes em `tests/djen/` e `tests/dg_mais_de_600_mil/`.

## 2. Filtros de seleção

- [ ] Restringir a seleção inicial a processos da cidade de São Paulo, com identificação confiável do município.
- [x] Distinguir localização do processo, endereço do devedor informado no documento e localização descrita do imóvel. Implementado no módulo local, com fontes independentes; validado com testes e piloto fictício.
- [x] Preparar e implementar o [plano de separação das localizações documentais](docs/superpowers/plans/2026-11-29-localizacoes-documentais.md), com fonte, data e limite explícito: endereço nos autos não comprova residência atual. [Guia operacional](READING_LOCALIZACOES.md).
- [ ] Excluir oportunidades com dívida de condomínio confirmada e vinculada ao imóvel-alvo; mera menção a condomínio não basta.
- [ ] Excluir casos pertinentes a recuperação judicial e falência, inclusive quando a informação vier de processo relacionado.
- [ ] Excluir processos em segredo de justiça confirmado; falha de consulta não equivale a segredo.
- [ ] Excluir casos ligados a companhias aéreas, com identificação da parte e do setor.
- [ ] Excluir casos ligados a buffet e festas, com identificação da parte e do setor.
- [ ] Definir fonte, critério e tamanho da lista de grandes empresas; cerca de mil foi uma proposta, não número fechado.
- [ ] Aplicar o corte de grandes empresas em qualquer polo, considerando CNPJ, nomes e grupos revisados.
- [ ] Registrar os motivos dos cortes e separar excluídos de consultas pendentes, permitindo conferir falsos descartes.
- [x] Manter ausência de teto máximo para o valor dos créditos analisados.

Observação: o modo opcional “acima de R$ 600 mil” tem um piso específico. O resumo da reunião não aprovou R$ 400 mil ou R$ 600 mil como piso geral. Filtros legados de banco e idade continuam ativos e não foram redefinidos nesta reunião.

## 3. Tribunal, histórico e endereço

- [x] Disponibilizar consulta e extração do valor da causa no e-SAJ, com fonte, data e evidência, nos módulos existentes.
- [x] Disponibilizar modo financeiro separado para casos acima de R$ 600 mil, com consultas pendentes explícitas e retomada.
- [ ] Integrar valor da causa e partes do tribunal à triagem geral, sem depender do modo financeiro separado.
- [ ] Validar o caminho de consulta pública ao eproc e documentar o que está acessível sem certificado/chave.
- [ ] Implementar o caminho eproc validado ou importação assistida, mantendo pendências explícitas quando o acesso não for possível.
- [x] Disponibilizar pesquisa de histórico por nome no e-SAJ, com resultados e limitações de cobertura.
- [ ] Integrar os eventos datados e a identidade confirmada desse histórico ao score principal.
- [ ] Ampliar a pesquisa de acordos anteriores; não confundir a janela de pontuação de cinco anos com cinco anos efetivamente pesquisados.
- [x] Priorizar a qualificação da petição inicial fornecida em TXT/JSON para extrair o endereço atribuído ao devedor. Capacidade validada em material fictício; obtenção automática de petições não está incluída.
- [x] Registrar endereço com fonte, hash, página/seção e datas disponíveis, distinguindo devedor, advogado/representante e imóvel. Datas desconhecidas permanecem explícitas; divergências e revisões são preservadas.
- [x] Suportar PDF textual no comando `localizacoes lote`, com origem, CNJ, páginas e hashes; PDF protegido/sem texto permanece pendente.
- [ ] Suportar OCR para PDF digitalizado/imagem; atualmente exige transcrição fornecida.
- [ ] Revisar os processos com acordo para confirmar se houve penhora, transferência ou aquisição de imóvel; homologação sozinha não prova aquisição.

Referências: [modo financeiro](src/guicredito/dg_mais_de_600_mil/README.md), [aprofundamento](READING_APROFUNDAMENTO.md), código em `src/guicredito/historico/`.

### Implementação das localizações documentais

- [x] Importar TXT/JSON explicitamente selecionados, validar CNJ, registrar hash e separar identidades por processo. 13 testes da entrada passaram.
- [x] Extrair localização processual sem supor que “Foro Central” ou “Regional” significa São Paulo. 36 testes de localização e casos passaram.
- [x] Separar endereços de partes, representantes e imóveis, com atribuição explícita e pendências. 16 testes de extração passaram, incluindo dois devedores, inventariante e cartórios distintos.
- [x] Preservar histórico/divergências e revisão vinculada à fonte. 11 testes de consolidação/revisão passaram; mudança do hash invalida aplicação da revisão antiga.
- [x] Disponibilizar CLI, planilha e HTML separados, com retomada e sem consultas externas. Validação final: 72 testes do módulo; 838 no conjunto principal + fundos (783 + 55). Revisão independente levou a correções de atribuição, CNJ, cronologia, identidade e gravação com testes de regressão.
- [x] Validar piloto fictício e documentar operação e limitações. 3 documentos legíveis, 13 ocorrências, 2 sem atribuição, 1 entidade sem ocorrência; revisão automatizada de dados fictícios, não revisão humana de autos reais. [Guia](READING_LOCALIZACOES.md) e [relatório local](saida/localizacoes/piloto_ficticio_20261129/relatorio.html).
- [ ] Validar piloto com documentos reais selecionados pelo usuário.

### Integração dos 30 maiores scores com documentos

- [x] Preparar o [plano de integração Top 30](docs/superpowers/plans/2026-11-29-top30-documentos-localizacoes.md), com seleção por score, aquisição rastreável, extração conforme origem e retomada. Implementação disponível pelo comando `lote`.
- [x] Selecionar automaticamente até 30 CNJs distintos de uma planilha indicada, preservando score e posição originais. Validação de seleção e integração com 35 candidatos fictícios passou; não repõe bloqueados pelo 31º.
- [x] Integrar consulta individual ao e-SAJ, com capa/movimentações e pendências de acesso. Primeira validação real: duas capas/movimentações e um não localizado. [Evidência de cobertura](docs/VALIDACAO_FONTES_LOCALIZACOES.md).
- [ ] Comprovar e habilitar download de documentos individuais em uma rota pública real. Adaptador testado com simulações; nenhum endpoint documental comprovado até agora, portanto download individual no cliente real permanece desabilitado. Eproc continua pendente de validação específica.
- [x] Converter HTML/PDF textual, preservar origem/hash/data e registrar PDF sem texto ou documento restrito como pendência. Limites de tamanho, páginas e tempo testados.
- [x] Gerar o manifesto e executar a extração conforme a origem: fontes externas para dados processuais/localização geral do imóvel; endereços pessoais detalhados apenas em documentos fornecidos. Cache e PDFs preservam origem externa.
- [x] Implementar retomada por documento e versões de extração sem perder revisões válidas. Cache validado por hash, CNJ e página pai; bloqueio persistente e falhas de publicação testados.
- [x] Gerar relatório dos 30 selecionados, incluindo cobertura, pendências e próxima ação; validar com testes e piloto real progressivo. Resultado: 29 capas/movimentações, um não localizado, 19 municípios processuais e zero documentos individuais/localizações de imóvel. [Relatório](saida/localizacoes/top30_20261129/relatorio.html). Validação final: 952 testes passaram no conjunto principal + fundos, incluindo 141 de localizações e 32 de aprofundamento.

## 4. Referências de fundos compradores

- [x] Criar módulo separado para rastrear processos de fundos, com evidências e cobertura.
- [x] Documentar piloto de 50 casos de cinco fundos. A conferência assistida de trechos não equivale a revisão humana integral.
- [ ] Identificar a fonte mencionada como “diário de fundos” e definir como usá-la no levantamento de aquisições.
- [ ] Confirmar quais casos resultaram em compra de crédito e quais resultaram em aquisição do próprio imóvel.
- [ ] Levantar imóveis adquiridos, datas, estágio processual e valores quando disponíveis.
- [ ] Registrar os motivos declarados da compra, distinguindo informação documental de hipótese.
- [ ] Validar padrões úteis e incorporá-los à busca de novas oportunidades.

Evidências: [módulo de fundos](fundos_npl/README.md), [resultado e limitações do piloto](fundos_npl/RESULTADO_PILOTO.md).

## 5. Rodada completa e revisão dos casos

- [x] Comparar scores antigo e novo numa amostra local de 3.000 publicações de cobrança, correspondentes a 2.416 processos.
- [x] Preparar 20 casos para revisão, com comparação de pontuação e campos para os dois revisores.
- [ ] Revisor 1 analisar os 10–20 casos e registrar acertos, erros e justificativas.
- [ ] Revisor 2 analisar os mesmos casos e registrar acertos, erros e justificativas.
- [ ] Consolidar divergências entre revisores e aplicar correções fundamentadas.
- [ ] Identificar o CNJ e concluir a leitura dirigida do caso de substituição de garantia citado na reunião.
- [ ] Identificar o CNJ e concluir a leitura dirigida dos embargos com confissão de dívida anulada.
- [ ] Definir a janela exata da rodada de 20 dias: datas e dias corridos ou úteis.
- [ ] Executar a rodada completa com os novos filtros, score e valor da causa quando acessível.
- [ ] Publicar o resultado com cobertura, dias sem dados, valores ausentes e consultas pendentes.

Evidência local: [comparação e revisão dos 20 casos](saida/validacao_score_v2_20261129/comparacao_e_revisao.xlsx). Essa amostra não cumpre a rodada integral de 20 dias. As planilhas nominais ficam fora do Git; o link depende dos arquivos locais.

## 6. Originação e credibilidade

- [x] Disponibilizar estrutura para identificar e revisar credores e seus advogados no módulo de pessoas.
- [ ] Selecionar até 40 oportunidades revisadas para abordagem, sem completar a cota com casos excluídos ou pendências críticas.
- [ ] Validar os contatos do credor e do advogado para os casos selecionados.
- [ ] Preparar roteiro de WhatsApp, ligação e reunião, com registro de respostas, propostas e motivos de recusa.
- [ ] Executar a abordagem comercial e acompanhar o resultado de cada caso.
- [ ] Definir nome da empresa; “Sol” permanece uma sugestão.
- [ ] Definir identidade, domínio, WhatsApp corporativo e informações do escritório.
- [ ] Criar e revisar o site institucional simples com dados reais da empresa.
- [ ] Publicar o site e verificar os canais de contato.

Referência: [módulo de pessoas](READING_PESSOAS.md). Ter estrutura de pesquisa não significa ter contatos validados ou uma campanha executada. Os percentuais de compra discutidos são referências negociais, não preços automáticos.

## Próxima sequência recomendada

1. Filtros de São Paulo, condomínio, RJ/falência, segredo, setores excluídos e grandes empresas.
2. Integração de valor da causa e histórico; tratamento do eproc e endereço.
3. Sinais restantes: credores distintos, arquivamento, substituição de garantia e crédito comprado por fundo.
4. Rodada de 20 dias, revisão dos melhores e calibração.
5. Lista comercial e abordagem. Pesquisa de fundos e site podem avançar em paralelo às etapas técnicas.

## Histórico de atualização

| Data | Entrega ou atualização | Evidência / observação |
|---|---|---|
| 29/11/2026 | Score v2 implementado e testado | 711 testes passaram na entrega; regras em `READING_SCORE.md`. |
| 29/11/2026 | Comparação local e preparação da revisão | Amostra de 3.000 publicações; 20 casos preparados. Revisão humana pendente. |
| 29/11/2026 | Piloto da frente de fundos registrado | 50 casos de cinco fundos, conforme `fundos_npl/RESULTADO_PILOTO.md`; cobertura parcial. |
| 29/11/2026 | Checklist central criado | Itens prontos, parciais e pendentes separados; situação inicial conforme código e documentos disponíveis. |
| 29/11/2026 | Plano de localizações documentais criado | Separar processo, endereço informado da parte e imóvel em documentos fornecidos. Não inclui busca externa de residência particular; implementação ainda pendente. |
| 29/11/2026 | Localizações documentais implementadas e revisadas | CLI offline, TXT/JSON, planilha/HTML, fonte/data/hash, revisão e retomada. 838 testes passaram; 72 do módulo. Piloto fictício: 3 documentos legíveis, 13 ocorrências, 2 sem atribuição. Validação real, PDF/OCR e filtro capital continuam pendentes. |
| 29/11/2026 | Plano de integração Top 30 documentado | Seleção automática por score, consulta por CNJ, documentos públicos acessíveis/importados, conversão e relatório com retomada. Comando `lote` ainda não implementado; capa coletada não equivale a petição obtida. |
| 29/11/2026 | Lote Top 30 implementado e validado | CLI, cache rastreável, HTML/PDF textual, origem preservada, versões/revisões e relatórios. 952 testes passaram na árvore compartilhada; 173 de localizações + aprofundamento. Revisão independente gerou correções com regressões. Piloto real: 30 selecionados, 29 capas/movimentações, um não localizado, 19 municípios processuais; nenhum documento individual ou localização de imóvel. Download individual real, eproc e OCR continuam pendentes. |
