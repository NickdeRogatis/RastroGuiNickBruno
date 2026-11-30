"""Resolve property stages without adding mutually exclusive signals."""
from collections import defaultdict

from .modelos import EventoScore, ResumoImovel

_AVALIACAO = {"avaliacao_realizada", "avaliacao_homologacao_pendente"}
_LEILAO = {"leilao_designado", "leilao_realizado", "leilao_deserto"}


def resolver_fase(eventos: tuple[EventoScore, ...]) -> ResumoImovel:
    fatos = tuple(e for e in eventos if e.contexto == "imovel")
    if not fatos:
        return ResumoImovel()
    ids = {e.imovel_id for e in fatos if e.imovel_id and not e.imovel_id.endswith(":?")}
    ids_genericos = ids | {e.imovel_id for e in fatos if e.imovel_id and e.imovel_id.endswith(":?")
                          and not any(i.rsplit(":", 1)[0] == e.imovel_id.rsplit(":", 1)[0] for i in ids)}
    grupos = defaultdict(list)
    pendencias = []
    ambiguidade = False
    for e in fatos:
        chave = e.imovel_id
        if chave and chave.endswith(":?"):
            candidatos = {i for i in ids if i.rsplit(":", 1)[0] == chave.rsplit(":", 1)[0]}
            if len(candidatos) == 1:
                chave = next(iter(candidatos))
            elif len(candidatos) > 1:
                ambiguidade = True
                pendencias.append("Matrícula sem cartório: identidade do imóvel ambígua.")
        if chave is None and len(ids_genericos) == 1:
            chave = next(iter(ids_genericos))
        elif chave is None and len(ids_genericos) > 1:
            ambiguidade = True
            pendencias.append("Evento sem identificação entre vários imóveis.")
        grupos[chave].append(e)

    estados = []
    for grupo in grupos.values():
        dias = defaultdict(set)
        for e in grupo:
            dias[e.data_evento or e.data_publicacao].add(e.chave)
        identificado = penhorado = avaliado = leilao = levantado = incerto = False
        for dia in sorted(dias):
            chaves = dias[dia]
            conflito = ("penhora_levantada" in chaves and "imovel_penhorado" in chaves) or (
                "leilao_cancelado" in chaves and bool(chaves & _LEILAO))
            if conflito:
                incerto = True
                pendencias.append("Atos incompatíveis na mesma data; conferir ordem nos autos.")
            if "penhora_levantada" in chaves:
                levantado = True
                identificado = penhorado = False
            elif "imovel_penhorado" in chaves:
                penhorado = True
                levantado = False
                incerto = False
            if "imovel_identificado" in chaves and not levantado:
                identificado = True
            if chaves & _AVALIACAO:
                avaliado = True
            if "leilao_cancelado" in chaves and not conflito:
                leilao = False
                if not avaliado:
                    incerto = True
                    pendencias.append("Leilão cancelado sem fase anterior comprovada.")
            if chaves & _LEILAO:
                leilao = True
            if conflito:
                incerto = True
        desconto = -30 if leilao else -20 if avaliado else 0
        bonus = 0 if desconto or levantado or incerto else 25 if identificado else 20 if penhorado else 0
        fase = ("incerto" if incerto else "leilao" if leilao else "avaliacao" if avaliado
                else "levantado" if levantado else "identificado" if identificado
                else "penhorado" if penhorado else "sem_evidencia")
        chaves_efetivas = _LEILAO if desconto == -30 else _AVALIACAO if desconto == -20 else (
            {"imovel_identificado"} if bonus == 25 else {"imovel_penhorado"} if bonus == 20 else set())
        efetivas = tuple(e for e in grupo if e.chave in chaves_efetivas)
        if bonus:
            levantamentos = [e.data_evento or e.data_publicacao for e in grupo if e.chave == "penhora_levantada"]
            if levantamentos:
                efetivas = tuple(e for e in efetivas if (e.data_evento or e.data_publicacao) > max(levantamentos))
        estados.append((fase, bonus, desconto, efetivas))
    desconto = min(e[2] for e in estados)
    if desconto:
        fase = "leilao" if desconto == -30 else "avaliacao"
        pontuadas = tuple(e for estado in estados if estado[2] == desconto for e in estado[3])
        if any(e[1] for e in estados):
            pendencias.append("Outro imóvel em fase inicial: revisar sem compensar fase tardia.")
        bonus = 0
    else:
        fase, bonus, _, pontuadas = max(estados, key=lambda e: e[1])
    if ambiguidade or any(e[0] == "incerto" for e in estados):
        fase, bonus = "incerto", 0
        if not desconto:
            pontuadas = ()
    return ResumoImovel(fase, bonus, desconto, fatos, tuple(dict.fromkeys(pendencias)), pontuadas)
