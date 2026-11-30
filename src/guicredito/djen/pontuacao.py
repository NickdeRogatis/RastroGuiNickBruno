"""Score v2: recent verified settlement, exclusive property stage, debtor composition.

Legacy signals remain visible but property and wear points are no longer summed.
A late property stage contributes one discount; total is floored at zero.
"""

from collections.abc import Iterable

from guicredito.djen.modelos import Bloco, Caso, CasoPontuado, Pontuacao, TipoCredor
from guicredito.djen.partes import eh_cumprimento, classificar_composicao

PONTOS_CREDOR = {
    TipoCredor.FUNDO: 5,
    TipoCredor.PESSOA: 5,
    TipoCredor.EMPRESA: 5,
}
TETO_BLOCO = {
    Bloco.ACORDO: 40,
    Bloco.IMOVEL: 25,
    Bloco.TRANSITO: 15,
    Bloco.DESGASTE: 0,
    Bloco.VEICULO: 3,
}
PONTOS_CUMPRIMENTO = 10
DESCONTO_SEM_DEVEDOR = 15


def _soma_bloco(caso: Caso, bloco: Bloco) -> int:
    soma = sum(sinal.pontos for sinal in caso.sinais if sinal.bloco is bloco)
    teto = TETO_BLOCO.get(bloco)
    if teto is None:
        return soma
    return min(soma, teto)


def recente(caso: Caso, ano_atual: int) -> bool:
    return caso.ano_divida != 0 and ano_atual - caso.ano_divida < 1


def pontuar(caso: Caso) -> Pontuacao:
    acordo = min(40, max((s.pontos for s in caso.sinais if s.chave == "acordo_outro_processo"), default=0))
    imovel = caso.resumo_imovel.bonus
    transito = _soma_bloco(caso, Bloco.TRANSITO)
    if transito == 0 and eh_cumprimento(caso.classe):
        transito = PONTOS_CUMPRIMENTO
    desgaste = 0
    veiculo = _soma_bloco(caso, Bloco.VEICULO)
    credor = PONTOS_CREDOR.get(caso.tipo_credor, 0) if caso.tipo_credor is not None else 0
    descontos = _soma_bloco(caso, Bloco.DESCONTO) + caso.resumo_imovel.desconto
    if caso.devedor is None and not caso.devedores:
        descontos -= DESCONTO_SEM_DEVEDOR
    espolio, codevedor = (5 * int(v) for v in classificar_composicao(caso.devedores))
    total = max(0, acordo + imovel + transito + veiculo + credor + descontos + espolio + codevedor)
    return Pontuacao(acordo, imovel, transito, desgaste, veiculo, credor, descontos, total, espolio, codevedor)


def ordenar(casos: Iterable[CasoPontuado], limite: int) -> list[CasoPontuado]:
    return sorted(
        casos,
        key=lambda item: (-item.pontos.total, item.caso.ano_divida, item.caso.numero_processo),
    )[:limite]
