# Score v2 — 29/11/2026

Versão: `reuniao-2026-11-29-v2`. O score ordena candidatos; não representa probabilidade de compra. Máximo teórico 98 e mínimo zero. As faixas antigas de cor foram suspensas até calibração humana.

| Componente | Pontos |
|---|---:|
| Acordo em outro CNJ, identidade confirmada, nos últimos cinco anos | 20 |
| Mesmo acordo com imóvel expressamente vinculado | 30 |
| Mesmo acordo com resultado patrimonial comprovado | 40 |
| Imóvel identificado antes da avaliação | 25 |
| Penhora específica sem avaliação | 20 |
| Avaliação realizada ou aguardando homologação | −20 e nenhum bônus imobiliário |
| Leilão designado, realizado ou deserto | −30 e nenhum bônus imobiliário |
| Espólio no polo devedor | 5 |
| Codevedor confirmado | 5 por caso |
| Trânsito em julgado confirmado / cumprimento sem confirmação | 15 / 10 |
| Veículo | 3 |
| Credor pessoa, empresa ou fundo | 5 |

Usar somente o maior nível de acordo e de imóvel. Avaliação e leilão não acumulam descontos. Os descontos legados continuam: superendividamento, falta de bens e prescrição −10 cada; Defensoria e gratuidade do devedor −5 cada; devedor não identificado −15.

Desgaste, penhora genérica e bem de família não dão pontos. PJ participa sem bônus específico. Mistura PF/PJ não é prova de aval ou sociedade. Inventariante/representante não é codevedor. Bancos, acordo vigente no próprio caso e idade abaixo do limite legado continuam excluídos; a idade usa ano, não meses exatos.

## Como a evidência chega ao score

1. `eventos.py` extrai fatos com CNJ, data, fonte e trecho. Pedidos, hipóteses e negações não confirmam fase.
2. `fases.py` consolida cronologia e identidade do imóvel. Uma menção posterior à matrícula não apaga avaliação/leilão; cancelamento do leilão preserva avaliação; levantamento retira bônus da penhora atingida.
3. `acordos.py` verifica data e identidade. Nome igual apenas cria pendência. CPF/CNPJ presente ou vínculo revisado confirma identidade. Acordo posteriormente descumprido não pontua; novo acordo pode pontuar pela nova data.
4. `partes.py` identifica espólio/codevedor a partir do polo passivo. `pontuacao.py` compõe o resultado.
5. `planilha.py` exporta fase, versão, parcelas do score, data/CNJ do acordo e pendências. As colunas `#`, `Processo` e `Pontos` continuam disponíveis para aprofundamento e pessoas.

A data de referência é o fim do período solicitado. A janela de cinco anos é inclusiva; em 29/02, o limite de ano não bissexto é 28/02. “Homologo o acordo” pode usar a publicação como data aproximada, identificada na saída. Referência retrospectiva sem data não recebe bônus de recência. `--historico N` continua significando N dias úteis extras de diários; não garante pesquisa de cinco anos.

Vários imóveis: a fase tardia comprovada de qualquer um bloqueia o bônus imobiliário do caso. Outro imóvel em fase inicial fica para revisão. Ambiguidades de matrícula/cartório e atos incompatíveis no mesmo dia geram pendência, sem bônus automático.

## Vínculos revisados

Arquivo JSON opcional, local, fora do Git. Não contém senha nem exige novo provedor. O registro confirma a identidade entre partes já encontradas nos dois CNJs; não cria acordo ou imóvel.

```json
[
  {
    "processo_alvo": "10000021820228260002",
    "processo_acordo": "10000011820238260001",
    "devedor_alvo": "JOÃO EXEMPLO DA SILVA",
    "devedor_acordo": "JOÃO EXEMPLO DA SILVA",
    "evidencia": "Identidade conferida nas capas, documentos locais de referência",
    "revisado_em": "2026-11-29"
  }
]
```

Números e nomes acima são fictícios. A revisão pode ocorrer depois do período histórico. O arquivo inteiro deve corresponder aos processos/partes da rodada; registros incompatíveis são rejeitados.

```bash
.venv/bin/python -m guicredito.djen --inicio 2026-11-12 --fim 2026-11-23 --vinculos-acordos dados/vinculos-revisados.json
```

Ao repetir uma rodada, a planilha anterior é preservada e a nova recebe sufixo `_rodada_2`, `_rodada_3`, etc. Seleções anteriores devem continuar apontando para a planilha de origem. O modo opcional `--mais-de-600-mil` também usa score v2; preserva suas colunas financeiras e invalida o cache antigo de score. Seus fluxos de retomada continuam próprios. O JSON de vínculos desta CLI aplica-se ao modo DJEN normal.

O módulo `historico` por nome continua independente; suas marcas não recebem bônus automaticamente sem evento datado e identidade confirmada. Nenhuma integração nova com tribunal ou regra geral de exclusão foi acrescentada nesta entrega.

## Validação

```bash
.venv/bin/python -m pytest -q
```

Testes de eventos, fases, acordos, composição, score, pipeline, planilha e retomada do modo financeiro ficam em `tests/djen/` e `tests/dg_mais_de_600_mil/`. A aprovação comercial requer leitura humana de 10–20 casos, especialmente promovidos, rebaixados e com identidade pendente.
