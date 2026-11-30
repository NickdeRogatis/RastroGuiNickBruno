# Localização do processo, endereço nos autos e localização do imóvel

Data: 29/11/2026. Status: implementação, testes, revisão independente e piloto fictício concluídos; validação com documentos reais pendente. Origem: checkpoint da reunião e solicitação do usuário para planejar a distinção das três localizações. Operação: [READING_LOCALIZACOES.md](../../../READING_LOCALIZACOES.md).

## Objetivo e alcance

Organizar os endereços já presentes nos documentos que o usuário fornece ao projeto, relacionando cada ocorrência ao processo, à parte ou ao imóvel correto. A saída deve permitir entender o que o documento informa, quando informou e quais dúvidas permanecem.

**Endereço informado nos autos não comprova residência atual.** O produto não deve transformar petição inicial, diligência ou cadastro de empresa em afirmação sobre onde uma pessoa mora hoje.

Esta entrega não implementa busca externa para localizar residência particular, pesquisa por nome/CPF em outras fontes, geolocalização, contato com terceiros ou enriquecimento de endereços. Trabalha somente com documentos locais selecionados e fornecidos pelo usuário. A ausência do documento produz uma pendência; não dispara nova coleta.

## Três informações independentes

| Informação | Significado | O que não permite concluir |
|---|---|---|
| Localização do processo | Tribunal, foro/comarca, município/UF expressos na fonte | Que o devedor ou o imóvel estejam naquele município |
| Endereço da parte informado no documento | Endereço expressamente atribuído ao devedor, com finalidade e data | Que ainda seja sua residência; que pertença ao devedor |
| Localização do imóvel descrito | Endereço atribuído ao bem mencionado, ligado à matrícula/cartório quando presentes | Que o devedor resida no imóvel; que seja proprietário ou que o bem esteja disponível |

Endereços de credor, advogado, fórum, inventariante ou terceiro permanecem classificados como tais. Representação processual não transfere endereço de uma pessoa para outra. Para PJ, distinguir sede, estabelecimento e endereço de correspondência; não chamar de residência.

## Fontes já fornecidas

- Petição inicial em texto: começar pela qualificação das partes, preservando página/seção e data.
- Documentos posteriores fornecidos: registrar alterações declaradas e resultados de diligência sem apagar os registros anteriores.
- Publicações, capas e movimentações salvas e selecionadas pelo usuário: usar somente campos explícitos. Capa sem endereço não comprova inexistência de endereço.
- Documento de imóvel fornecido: classificar sua descrição separadamente da qualificação pessoal das partes.
- Primeira versão aceita texto e JSON de evidências. PDF sem texto disponível fica pendente de transcrição/importação; extração PDF/OCR será uma extensão específica, não uma capacidade presumida.

## Regras de evidência

1. Cada ocorrência tem CNJ, entidade, finalidade, texto original, componentes disponíveis, documento, hash, página/seção, trecho e data do documento. Data de importação é separada.
2. Sem atribuição explícita, o resultado é `sem_atribuicao` e exige revisão. Não escolher a pessoa cujo nome esteja apenas mais perto.
3. Não unir pessoas de processos diferentes por nome. Identidade nesta entrega é local ao CNJ e às partes fornecidas.
4. “Diligência positiva” registra o resultado daquele ato, não residência atual. “Mudou-se”, “desconhecido” e “não localizado” ficam vinculados ao endereço daquele ato, sem inventar novo endereço.
5. Documento recente que cita endereço antigo mantém ambas as datas quando disponíveis. Data desconhecida não recebe a data de importação como substituta.
6. Endereços divergentes são exibidos com suas fontes. Não eleger automaticamente um “endereço atual”. Revisão confirma atribuição e transcrição do documento, não situação física atual.
7. CEP, número e complemento são texto. Não completar município a partir da comarca; não completar endereço por serviço externo.
8. Dois imóveis com matrícula igual em cartórios diferentes continuam separados. Identificação incompleta do imóvel permanece pendente.
9. Não alterar score, posição, elegibilidade ou aplicar filtro “capital” nesta entrega. Os três recortes geográficos precisam estar distinguíveis antes de definir um filtro.

## Exemplo fictício de saída

| Processo | Local do processo | Parte devedora: município informado | Imóvel: município descrito | Situação |
|---|---|---|---|---|
| Caso fictício A | São Paulo/SP | Campinas/SP, petição de 2022 | Santos/SP, documento de 2024 | Três locais distintos; residência atual não determinada |
| Caso fictício B | Não determinado | Não informado no material | São Paulo/SP, matrícula fornecida | Falta informação documental sobre a parte |

## Critério de conclusão

É possível classificar e revisar os três tipos de localização numa seleção de documentos fornecidos, com origem e data, preservando divergências e sem atribuir residência atual. Um relatório vazio explica o que não foi encontrado ou não pôde ser interpretado. Os checkpoints de distinção e registro documental podem ser concluídos; busca de residência atual não faz parte da entrega.
