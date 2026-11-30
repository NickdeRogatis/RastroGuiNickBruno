# Alertas informativos: condomínio, recuperação judicial e falência

Os alertas **não excluem casos e não alteram pontos nem ranking**. Aplicam-se ao DJEN normal e ao modo `--mais-de-600-mil`. Os demais critérios de seleção continuam independentes.

## O que aparece nas próximas planilhas

Três colunas foram acrescentadas ao fim de **Casos**: **Dívida condominial no imóvel**, **Recuperação judicial** e **Falência**. As colunas anteriores mantêm suas posições. **Alertas** identifica a pessoa/empresa, seu polo e o imóvel, quando conhecido.

| Estado | Significado |
| --- | --- |
| Confirmado na fonte | Fato explícito e vínculo identificado até a data final da rodada; não é certidão atualizada. |
| Indício — conferir | Pedido, menção, identidade, imóvel ou cronologia ainda precisam de revisão. |
| Histórico — situação posterior registrada | Há quitação/encerramento posterior da mesma dívida/procedimento, com datas explícitas. |
| Sem informação nas fontes lidas | Nada pertinente foi identificado no material lido; não comprova ausência da situação. |

Quando há várias pessoas/imóveis, a coluna resume primeiro confirmado, depois conferir e depois histórico. Os estados individuais ficam em **Evidências dos alertas**, junto com etapa, caso-alvo, processo de origem, sujeito/polo, imóvel, datas do fato e da publicação, trecho, fonte e motivo do vínculo. **Como ler** contém a legenda e a cobertura real dos cadernos/importação.

As próximas execuções produzem uma nova planilha (`_rodada_2`, `_rodada_3` etc. se necessário), preservando arquivos anteriores e suas revisões. No modo financeiro, a retomada continua aproveitando capas e cache; o caminho da planilha mais recente é impresso ao final.

## Regras conservadoras

- Condomínio citado como endereço ou credor não basta. Confirmação exige dívida em aberto ligada ao imóvel-alvo. A extração automática reconhece matrícula + cartório no mesmo processo; múltiplas matrículas, matrícula sem cartório, alvo desconhecido ou outro processo exigem revisão. Identidades de unidade/condomínio/endereço podem ser importadas com vínculo revisado explícito.
- Pedido de RJ/falência permanece indício. A sigla `RJ` isolada não é usada. O extrator reconhece frases explícitas de decisão/situação; frases fora dos padrões ficam sem confirmação automática.
- Outro processo só confirma identidade por CPF/CNPJ íntegro com dígitos verificadores consistentes ou vínculo revisado documentado. Nome igual gera indício. A condição do credor, terceiro ou codevedor nunca se espalha para os outros devedores.
- A data da publicação não é usada automaticamente como data do fato. Encerramento sem datas comparáveis, negação ou conflito fica a conferir. Quitação de condomínio exige o mesmo `obrigacao_id`, imóvel, sujeito e processo; pagamento parcial/pedido de quitação não encerra a dívida.
- O extrator considera inclusive publicações de classes fora de cobrança. Isso fornece evidência, sem transformar o processo informativo em oportunidade comercial.
- Não há novas consultas online de alertas nem integração automática das páginas de histórico/aprofundamento nesta entrega. A cobertura é a dos cadernos efetivamente lidos e do JSON opcional. Regras de extração deliberadamente restritas podem deixar fatos sem classificação automática.

## Execução

Os comandos existentes já passam a incluir os alertas. Para importar evidências revisadas, acrescente a opção local em qualquer modalidade:

```bash
PYTHONPATH=src .venv/bin/python -m guicredito.djen --inicio 2026-11-12 --fim 2026-11-29 --evidencias-alertas dados/alertas_revisados.json

PYTHONPATH=src .venv/bin/python -m guicredito.djen --mais-de-600-mil --inicio 2026-11-12 --fim 2026-11-29 --somente-capas-locais --evidencias-alertas dados/alertas_revisados.json
```

A opção é facultativa. Sem ela, os alertas usam os cadernos da rodada e do histórico solicitado. A validação do JSON acontece antes da coleta. O cache derivado inclui versão do extrator e SHA-256 do JSON: mudar a revisão invalida o cache derivado, preservando cadernos/capas existentes.

## JSON versão 1 — exemplo inteiramente fictício

Este exemplo representa evidência de RJ em outro processo, ligada a uma parte da oportunidade por revisão documentada. Substitua os dados apenas após conferir a fonte. A parte-alvo precisa existir no caso, e a parte de origem precisa coincidir com o sujeito da evidência.

```json
{
  "versao": 1,
  "evidencias": [
    {
      "tipo": "recuperacao_judicial",
      "etapa": "decisao",
      "processo_origem": "00000026920208260001",
      "sujeito": "EMPRESA FICTICIA LTDA",
      "documento": null,
      "polo": "devedor",
      "imovel_id": null,
      "data_evento": "2026-11-18",
      "data_publicacao": "2026-11-20",
      "trecho": "Defiro o processamento da recuperação judicial de EMPRESA FICTICIA LTDA.",
      "fonte": "dados/exemplo_ficticio/decisao.txt, página 1",
      "obrigacao_id": null
    }
  ],
  "vinculos": [
    {
      "caso_alvo": "00000035420208260001",
      "processo_origem": "00000026920208260001",
      "sujeito_origem": "EMPRESA FICTICIA LTDA",
      "sujeito_alvo": "EMPRESA FICTICIA LTDA",
      "polo_alvo": "devedor",
      "imovel_id": null,
      "evidencia": "Exemplo fictício: identidade conferida em documento local, página 2.",
      "revisado_em": "2026-11-22"
    }
  ]
}
```

Campos obrigatórios de evidência: `tipo`, `etapa`, `processo_origem`, `sujeito`, `documento`, `polo`, `imovel_id`, `data_publicacao`, `trecho`, `fonte`. `data_evento` pode ser nula/omitida; `obrigacao_id` é opcional. Identidades desconhecidas ficam `null`. Não existe campo importável que force o estado final ou altere pontos.

Tipos: `condominio`, `recuperacao_judicial`, `falencia`. Etapas: `mencao`, `pedido`, `divida`/`quitacao` (condomínio), `decisao`/`situacao`/`encerramento` (RJ/falência), `negacao` (revisão). Reversão documentada usa `encerramento`, preservando o trecho original. Polos: `devedor`, `credor`, `terceiro` ou `null`; vínculo-alvo admite somente `devedor`/`credor`.

Os CNJs são textos de 20 dígitos, com ou sem máscara e verificador válido. Datas usam `AAAA-MM-DD`. Evidências posteriores ao fim do período não influenciam a rodada. Vínculos revisados depois dessa data também não são aplicados. Dados reais devem ficar em `dados/` ou `saida/`, fora do Git.

Para condomínio use, por exemplo, `imovel_id: "matricula:123:cartorio:1"` e `obrigacao_id: "cotas-2025-01-a-2025-06"`. Em outro processo, o vínculo precisa conter o mesmo imóvel da evidência e explicar por que ele é o imóvel-alvo. Identificador de imóvel sozinho não prova identidade entre processos.
