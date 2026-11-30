# Alertas de condomínio, recuperação judicial e falência

Decisão de Nick em 29/11/2026: manter oportunidades e avisar sobre essas situações. Este documento substitui exclusivamente as propostas anteriores de exclusão por condomínio e RJ/falência. Status: implementado localmente e validado por testes offline. Uso, schema e limites da extração estão em [READING_ALERTAS.md](../../../READING_ALERTAS.md).

## Comportamento desejado

- Nenhum desses alertas exclui um caso, reduz pontos ou muda sua posição. Os demais filtros existentes continuam independentes.
- Exibir três colunas filtráveis em **Casos**: **Dívida condominial no imóvel**, **Recuperação judicial** e **Falência**. Repetir o resumo na coluna **Alertas**, com referência ao sujeito ou imóvel atingido.
- Cada coluna pode mostrar **Confirmado na fonte**, **Indício — conferir**, **Histórico — situação posterior registrada** ou **Sem informação nas fontes lidas**. “Confirmado na fonte” descreve a evidência disponível até a data da rodada, não uma certidão atualizada nem uma conclusão jurídica.
- **Como ler** explica os quatro estados, seus limites e que os avisos não mudam o score.
- Guardar a evidência em uma aba **Evidências dos alertas**, com tipo, estado, caso-alvo, pessoa/empresa e polo, imóvel, processo de origem, data do fato, data da publicação, trecho, fonte e motivo do vínculo. Sem evidência não há confirmação.

## Condomínio

Usar o rótulo factual “Dívida condominial no imóvel”, em vez de caracterizar genericamente a pessoa como “não paga condomínio”.

Confirmar apenas quando o material identifica dívida condominial em aberto e permite vinculá-la ao imóvel-alvo. Guardar matrícula + cartório, ou unidade + condomínio + endereço inequívocos, ou vínculo revisado documentado. Número de matrícula isolado ou endereço parcial não basta.

Condomínio citado como endereço, nome do credor, possibilidade futura de cobrança ou citação incidental não confirma dívida. Pedido/alegação sem suporte suficiente e cobrança condominial sem imóvel identificado ficam como indício a conferir. Dívida de outro imóvel não marca o imóvel-alvo. Se houver vários imóveis e nenhum alvo definido, registrar o imóvel da evidência e deixar a aplicação à oportunidade pendente.

Pagamento/quitação posterior da mesma dívida retira a indicação de dívida atual e preserva o registro histórico. Não confundir pagamento parcial, acordo parcelado ou suspensão com quitação integral. Fatos contraditórios ou de data incerta ficam a conferir.

## Recuperação judicial e falência

Manter flags separadas. “RJ” isolado pode significar Rio de Janeiro; exigir contexto processual, classe e sujeito. Pedido de recuperação/falência não equivale automaticamente a situação confirmada: registrar a etapa e distinguir pedido, decisão, encerramento e reversão.

Uma referência clara à situação processual do sujeito ou decisão identificada pode sustentar confirmação. Menção negada, hipotética ou relativa a terceiro não é confirmação da situação do devedor. Se a parte atingida for o credor ou codevedor, mostrar esse papel explicitamente; nunca propagar a condição para as outras partes.

Aceitar informação de outro processo quando houver identidade confirmada por documento íntegro e consistente ou revisão documentada das partes/vínculo. Nome igual, mesmo grupo econômico, sócio ou advogado comum não basta. Uma referência a CNJ identifica o processo a conferir, mas não confirma sozinha identidade e pertinência.

Preservar eventos anteriores; encerramento ou reversão explicitamente ligado ao mesmo procedimento gera histórico, não aviso de situação atual. Não inferir término apenas por arquivamento, passagem de tempo ou falta de publicações.

## Fontes e limites da primeira entrega

Analisar os cadernos DJEN já disponíveis, incluindo publicações informativas de classes que não passam pelo filtro de cobrança, e evidências locais revisadas em JSON. Processos informativos de RJ/falência não se tornam automaticamente novas oportunidades comerciais.

A primeira entrega não inicia buscas adicionais, amplia a coleta no tribunal nem promete histórico completo. Processos relacionados citados mas indisponíveis ficam a conferir. Um adaptador automático das páginas do aprofundamento/histórico pode ser uma entrega posterior; não é requisito para consumir evidência local revisada.

Cobertura explícita: intervalo dos cadernos e fontes importadas. “Sem informação” não significa ausência de dívida, RJ ou falência. Não regenerar nem sobrescrever planilhas já usadas em seleções; produzir nova rodada quando a implementação for executada.
