# Validação de fontes para o lote de localizações

29/11/2026. Verificação inicial usando a planilha `casos_djen_2026-11-12_a_2026-11-29.xlsx`, autorizada pelo usuário.

- Os dois primeiros casos retornaram capa e primeira página de movimentações pelo cliente HTTP do projeto.
- O terceiro retornou `nao_localizado` nessa consulta.
- Não foram observados links de documentos individuais nos três resultados. Isso não prova inexistência de documentos nos autos.
- Evidências locais: `saida/localizacoes/validacao_acesso_top3_20261129/`. A primeira tentativa no ambiente restrito falhou por rede; a consulta com acesso de rede funcionou.
- O caminho de pasta digital autenticada/eproc não foi validado nem automatizado.

A [ajuda oficial do e-SAJ](https://esaj.tjsp.jus.br/WebHelp/id_consultando_processos_de_1_grau.htm) distingue dados processuais e acesso aos autos/documentos, que pode exigir senha/perfil. A implementação não tenta contornar essa condição.

O adaptador reconhece somente links diretos HTML/PDF no domínio e diretório públicos, com CNJ explícito correspondente e rótulo documental, encontrados na página validada. Não inventa endpoints, interpreta JavaScript ou usa tokens. Essa capacidade é testada com fixtures; nenhum download de documento individual foi comprovado neste piloto inicial. A lista `ClienteLote.ROTAS_DOCUMENTAIS_VALIDADAS` permanece vazia: o cliente real registra `rota_documental_nao_validada` e não inicia downloads individuais até comprovar uma rota pública. Outros formatos de link permanecem pendentes, inclusive visualizadores dinâmicos.

Na primeira execução do novo comando, um modal oculto `popupSenha` presente na capa pública foi interpretado incorretamente como restrição de acesso à capa. A comparação com a evidência da consulta avulsa permitiu corrigir o detector, com teste de regressão. Formulário de autenticação ativo continua bloqueando; o modal restrito não é aberto nem enviado. A tentativa inicial e seu relatório permanecem no histórico do lote.

## Resultado do piloto de 30 casos

Comando executado com a planilha autorizada e saída `saida/localizacoes/top30_20261129/`:

- 30 CNJs selecionados pelo score, sem substituição e sem alterar a planilha original.
- 29 casos com capa e primeira página de movimentações; um não localizado nessa consulta.
- 58 fontes lidas (29 capas + 29 conjuntos de movimentações), **zero documentos individuais baixados**.
- 19 casos com município do processo explicitamente reconhecido; zero localizações de imóvel reconhecidas. Não se inferiu São Paulo de foro central/regional.
- Nenhum endereço residencial pesquisado ou extraído das fontes externas.
- 62 requisições acumuladas, incluindo a tentativa inicial interrompida por falso positivo; a retomada local foi verificada com cliente que proíbe rede e não gerou novas requisições.
- Hash da planilha original preservado e relatório com 30 linhas de casos conferido.

Evidências locais: [relatório](../saida/localizacoes/top30_20261129/relatorio.html), [validação resumida](../saida/localizacoes/top30_20261129/validacao_piloto.json), `selecao.json`, `estado.json` e fontes dentro da pasta do lote. Os dados reais ficam fora do Git.

O formato explícito `Foro de [município]` encontrado nas capas foi incorporado com teste; o reprocessamento usou somente o cache. Datas de publicação/movimentação não foram convertidas automaticamente em data do documento. Falta de localização significa ausência de evidência reconhecida no material acessível, não inexistência de endereço ou imóvel.
