"""Marks read from an opened case: settlement, payment, no assets...

Each movement row is ``[data, ..., descrição]``. Patterns run on
``texto.normalizar`` of the row. A row that is a filing (petição, pedido,
requerimento, juntada) never marks anything: asking for a settlement is
not a settlement. Only a ruling or a certificate counts.
"""

import re

from guicredito.djen.texto import normalizar

MARCAS = ("acordo", "pagamento", "sem_bens", "penhora", "arquivado", "extinto", "ativo")

_PETICAO = re.compile(r"\b(?:peticao|pedido|requer\w*|juntada)\b")
_PADROES = {
    "acordo": re.compile(
        r"homologo\w*,?(?: por sentenca,?)? (?:o |os )?(?:presente )?acordo"
        r"|homologad[oa] (?:o acordo|a transacao)|homologacao d[eoa] (?:acordo|transacao)"
        r"|acordo (?:ja )?homologado"
    ),
    "pagamento": re.compile(
        r"extint\w*.{0,60}(?:pagamento|satisfacao)|satisfacao da obrigacao"
        r"|art\.? ?924,? (?:inc\.? )?ii\b|quitacao"
    ),
    "sem_bens": re.compile(
        r"nao (?:foram )?(?:encontrad|localizad)\w* bens|ausencia de bens|art\.? ?921"
        r"|(?:bloqueio|sisbajud|bacenjud|renajud).{0,40}(?:negativ|infrutifer)|resultado negativo"
    ),
    "penhora": re.compile(r"\bpenhora\b|penhorad[oa]"),
    "arquivado": re.compile(r"arquivad|remetid\w* ao arquivo|arquivamento"),
    "extinto": re.compile(r"\bextint[oa]\b|extincao d[oa] (?:processo|execucao|feito)"),
}


def marcar(situacao: str | None, movimentos: list[list[str]]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    achados: dict[str, str | None] = {}
    sit = normalizar(situacao or "")
    if _PADROES["arquivado"].search(sit):
        achados["arquivado"] = None
    for linha in movimentos:
        texto = normalizar(" ".join(linha))
        if _PETICAO.search(texto):
            continue
        original = " ".join(c.strip() for c in linha[1:] if c and c.strip())
        for marca, padrao in _PADROES.items():
            if marca not in achados and padrao.search(texto):
                achados[marca] = original
    if "extint" in sit:
        achados.setdefault("extinto", None)
    if "pagamento" in achados:
        achados.pop("extinto", None)  # paid is the more useful reading of "extinto"
    if not ({"arquivado", "extinto", "pagamento"} & achados.keys()) and sit in {"", "em andamento"}:
        achados["ativo"] = None
    marcas = tuple(m for m in MARCAS if m in achados)
    trechos = tuple(achados[m] for m in marcas if achados[m])
    return marcas, trechos
