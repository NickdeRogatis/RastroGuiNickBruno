# Triagem conforme o novo resumo de reunião

Data do plano: 29/11/2026. Fonte dos requisitos: resumo fornecido pelo usuário nesta conversa; a data da reunião não foi informada. Status: proposta de implementação, sem alteração do comportamento do programa.

## Decisões e interpretações

| Tema | Requisito | Tratamento proposto |
|---|---|---|
| Localização | Começar pela cidade de São Paulo | Usar município do processo como primeiro recorte; confirmar separadamente endereço do devedor e localização do imóvel. Foro na capital não prova imóvel na capital. |
| Condomínio | Decisão atual: avisar, sem excluir | Sinalizar dívida condominial confirmada e vinculada ao imóvel-alvo. Mera menção não basta; vínculo incerto fica a conferir. Sem exclusão ou mudança de score por esse alerta. |
| RJ e falência | Decisão atual: avisar, sem excluir | Sinalizar recuperação judicial e falência separadamente, inclusive quando a evidência vem de processo relacionado com vínculo confirmado. Sem exclusão ou mudança de score por esses alertas. |
| Outros cortes | Segredo, companhias aéreas, buffet/festas, grandes empresas em qualquer polo | Aplicar com evidência e identidade da parte. Não excluir por citação incidental no texto. |
| Grandes empresas | Discutidas listas de 300 a 2 mil, tendência a mil | Propor lista inicial de mil grupos/empresas, com fonte, critério, versão, CNPJ e aliases revisados. Tamanho e fonte ainda não foram decididos. |
| Valores | Obter valor da causa no tribunal; sem teto | Nenhum teto e nenhum piso automático novo. R$ 400 mil é objetivo comercial; R$ 600 mil foi observação de uma rodada, não piso aprovado. Valor da causa, saldo da dívida e preço de compra são campos distintos. |
| Acordos | Últimos cinco anos; outro processo do devedor com imóvel é melhor | Registrar data do evento, identidade, processo de origem, imóvel e resultado. Cruzamento por nome sozinho é hipótese. |
| Imóvel | Preferir identificado, antes de avaliação/leilão | Separar fases e usar cronologia; não premiar avaliação ou leilão como hoje. |
| Outros sinais | Espólio/codevedor positivos; PJ neutra; muitos credores negativos | Retirar exclusão de devedor somente PJ; não confundir quantidade de publicações, processos e credores distintos. |
| Fundo comprador | Crédito já comprado tem baixa chance de revenda | Despriorizar compra confirmada; não assumir compra só porque uma parte contém “fundo”. Estudar aquisições de imóveis em trilha separada. |
| Rodada | Cobrir 20 dias | Propor 20 dias corridos até ontem, datas explícitas, registrando dias sem caderno. Não confundir com histórico de acordos de cinco anos. |
| Originação | Revisar 10–20 e preparar 40 casos para abordagem | Revisão humana primeiro; registrar credor, advogado e acompanhamento comercial. Preparação não dispara mensagens. |
| Site | Site simples para credibilidade | Frente separada; “Sol” é sugestão, não nome aprovado. |

## Regras de interpretação

- A decisão posterior de Nick substitui as propostas de exclusão por condomínio e RJ/falência. Detalhes em [Alertas sem exclusão](2026-11-29-alertas-condominio-rj-falencia-design.md). Demais regras não são alteradas por essa decisão.

- “Não havendo impugnação, homologa a avaliação” sinaliza proximidade de alienação, mesmo sendo condicional. “Requer avaliação” não prova avaliação realizada. Uma menção antiga não define sozinha a fase atual.
- O maior peso de avanço se refere ao acordo com imóvel em outro processo. No processo que se pretende adquirir, avaliação/leilão reduzem atratividade.
- Arquivamento recente é sinal contextual: distinguir satisfação/acordo, suspensão por falta de bens, arquivamento provisório e ordem futura. A reunião não definiu janela própria para “recente”; proposta inicial: cinco anos, com bônus apenas se houver motivo favorável confirmado.
- Pedido de substituição de garantia é indício, não prova de dois imóveis; só ganha bônus combinado se houver outro processo e evidência pertinente.
- “Sem registro de dívida condominial” não equivale a certidão de quitação. Marcar cobertura da pesquisa e deixar confirmação do imóvel como pendência de revisão.
- Acesso ao eproc, autenticação e abrangência dos portais precisam ser verificados na implementação. A fala sobre token não será transformada em premissa técnica nem em promessa de automação.
- Manter por compatibilidade os filtros anteriores de banco e idade mínima nesta primeira proposta, explicitando-os na saída. Reavaliá-los separadamente: o resumo não os revogou nem reafirmou. Não chamar a aproximação atual por ano de idade exata em meses.

## Resultado esperado

Uma rodada rastreável com candidatos, excluídos e pendentes; valor e partes provenientes do tribunal quando disponíveis; score explicado por evidências; cobertura das consultas declarada; revisão dos 10–20 melhores por dois revisores. Uma rodada parcial não será apresentada como busca integral dos últimos cinco anos nem como 20 dias completamente coletados.
