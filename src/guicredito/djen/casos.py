"""Consolidate publications, dated events and all debtor parties per CNJ.

The latest period act supplies presentation fields. Property stages are resolved
from the complete event sequence; settlement identities are checked in acordos.
The legacy avalista flag is retained for old consumers, not used as proof of role.
"""

import re
from dataclasses import replace
from collections.abc import Iterable

from guicredito.djen.modelos import (
    Bloco,
    Caso,
    Parte,
    Publicacao,
    ResumoPublicacao,
    Sinal,
    TipoCredor,
)
from guicredito.djen.partes import partes_do_cabecalho, tipo_credor
from guicredito.djen.sinais import PENHORAS_LEVANTAVEIS, detectar_sinais
from guicredito.djen.texto import ano_cnj, normalizar
from guicredito.djen.acordos import marcar_acordos  # re-export for existing consumers
from guicredito.djen.eventos import extrair_eventos
from guicredito.djen.fases import resolver_fase
from guicredito.djen.partes import construir_parte

_COMARCA = re.compile(r"comarca de\s+(.+)", re.IGNORECASE)
_MARCADOR = re.compile(
    r"processo principal|autos principais|autos de origem|processo de origem|"
    r"autos(?: de)? n|processo(?: de)? n",
    re.IGNORECASE,
)
_CNJ_TJSP = re.compile(r"\d{7}-\d{2}\.(\d{4})\.8\.26\.\d{4}")
_PRECEDENCIA = (
    TipoCredor.FUNDO,
    TipoCredor.BANCO,
    TipoCredor.EMPRESA,
    TipoCredor.PESSOA,
)


def comarca(orgao: str) -> str:
    achado = _COMARCA.search(orgao)
    if achado:
        nome = achado.group(1).strip()
        cortes = [i for i in (nome.find(" - "), nome.find(",")) if i >= 0]
        if cortes:
            nome = nome[: min(cortes)].strip()
        return nome
    return orgao


def anos_citados(texto: str) -> tuple[int, ...]:
    anos: list[int] = []
    vistos: set[int] = set()
    for marca in _MARCADOR.finditer(texto):
        trecho = texto[marca.end() : marca.end() + 50]
        for numero in _CNJ_TJSP.finditer(trecho):
            if numero.start() > 20:
                continue
            ano = int(numero.group(1))
            if ano not in vistos:
                vistos.add(ano)
                anos.append(ano)
    return tuple(anos)


def _sem_repetir(nomes: Iterable[str]) -> list[str]:
    vistos: set[str] = set()
    saida: list[str] = []
    for nome in nomes:
        chave = normalizar(nome)
        if chave in vistos:
            continue
        vistos.add(chave)
        saida.append(nome)
    return saida


def resumir(pub: Publicacao) -> ResumoPublicacao:
    credores_cab, devedores_cab = partes_do_cabecalho(pub.texto)
    credores = _sem_repetir(
        [d.nome for d in pub.destinatarios if d.polo == "A"] + credores_cab
    )
    nomes_devedores = _sem_repetir(
        [d.nome for d in pub.destinatarios if d.polo == "P"] + devedores_cab
    )
    return ResumoPublicacao(
        numero_processo=pub.numero_processo,
        data=pub.data,
        tipo=pub.tipo,
        orgao=pub.orgao,
        classe=pub.classe,
        link=pub.link,
        credores=tuple(credores),
        devedores=tuple(p for nome in nomes_devedores if (p := construir_parte(nome, pub.texto)) is not None),
        sinais=detectar_sinais(pub.texto),
        anos_citados=anos_citados(pub.texto),
        eventos=extrair_eventos(pub),
    )


def _mais_recente(itens: list[ResumoPublicacao]) -> ResumoPublicacao:
    atual = itens[0]
    for item in itens[1:]:
        if item.data >= atual.data:
            atual = item
    return atual


def _credor(nomes: list[str]) -> tuple[str | None, TipoCredor | None]:
    classificados = [(nome, tipo_credor(nome)) for nome in nomes]
    for tipo in _PRECEDENCIA:
        for nome, tipo_nome in classificados:
            if tipo_nome is tipo:
                return nome, tipo
    return None, None


def _em_ordem(itens: list[ResumoPublicacao]) -> list[ResumoPublicacao]:
    return [item for _, item in sorted(enumerate(itens), key=lambda par: (par[1].data, par[0]))]


def _sinais(itens: list[ResumoPublicacao]) -> tuple[Sinal, ...]:
    por_chave: dict[str, Sinal] = {}
    for item in _em_ordem(itens):
        chaves = {sinal.chave for sinal in item.sinais}
        if "penhora_levantada" in chaves:
            for chave in PENHORAS_LEVANTAVEIS:
                por_chave.pop(chave, None)
        for sinal in item.sinais:
            por_chave[sinal.chave] = sinal
    return tuple(por_chave.values())


def _acordo_vigente(itens: list[ResumoPublicacao]) -> bool:
    eventos = [e for i in itens for e in i.eventos if e.contexto == "acordo"]
    if eventos:
        nomes = {normalizar(p.nome) for i in itens for p in i.devedores}
        acordos = [e for e in eventos if e.chave == "acordo_homologado" and e.data_evento
                   and e.data_evento <= e.data_publicacao]
        if not acordos:
            return False
        acordo = max(acordos, key=lambda e: e.data_evento)
        if acordo.sujeito and acordo.sujeito != "*" and not nomes.issubset(set(acordo.sujeito.split("; "))):
            return False
        if len(nomes) > 1 and acordo.sujeito is None:
            return False
        return not any(e.chave == "acordo_descumprido" and
                       (e.data_evento or e.data_publicacao) >= acordo.data_evento for e in eventos)
    # Compatibility for callers that construct legacy summaries without events.
    vigente = False
    for item in _em_ordem(itens):
        chaves = {sinal.chave for sinal in item.sinais}
        if "acordo_descumprido" in chaves:
            vigente = False
        elif "acordo_homologado" in chaves:
            vigente = True
    return vigente


def _ano_divida(numero: str, itens: list[ResumoPublicacao]) -> int:
    ano_caso = ano_cnj(numero)
    if ano_caso is None:
        return 0
    candidatos = [ano_caso]
    for item in itens:
        for ano in item.anos_citados:
            if 1980 <= ano <= ano_caso:
                candidatos.append(ano)
    return min(candidatos)


def montar_casos(resumos: Iterable[ResumoPublicacao]) -> list[Caso]:
    grupos: dict[str, list[ResumoPublicacao]] = {}
    for resumo in resumos:
        grupos.setdefault(resumo.numero_processo, []).append(resumo)
    casos: list[Caso] = []
    for numero, itens in grupos.items():
        atual = _mais_recente(itens)
        nomes_credores = _sem_repetir(nome for item in itens for nome in item.credores)
        credor, tipo = _credor(nomes_credores)
        devedores: list[Parte] = []
        vistos: set[str] = set()
        for item in itens:
            for parte in item.devedores:
                chave = normalizar(parte.nome)
                if chave in vistos:
                    for indice, anterior in enumerate(devedores):
                        if normalizar(anterior.nome) == chave and not anterior.documento and parte.documento:
                            devedores[indice] = replace(anterior, documento=parte.documento)
                    continue
                vistos.add(chave)
                devedores.append(parte)
        pessoas = [parte.nome for parte in devedores if not parte.empresa]
        empresas = [parte for parte in devedores if parte.empresa]
        casos.append(
            Caso(
                numero_processo=numero,
                classe=atual.classe,
                orgao=atual.orgao,
                comarca=comarca(atual.orgao),
                link=atual.link,
                credor=credor,
                tipo_credor=tipo,
                devedor="; ".join(parte.nome for parte in devedores) or None,
                avalista=bool(pessoas) and bool(empresas),
                so_empresa=bool(empresas) and not pessoas,
                ano_divida=_ano_divida(numero, itens),
                sinais=_sinais(itens),
                ultima_data=atual.data,
                ultimo_tipo=atual.tipo,
                n_publicacoes=len(itens),
                acordo_vigente=_acordo_vigente(itens),
                eventos=tuple(e for item in _em_ordem(itens) for e in item.eventos),
                devedores=tuple(devedores),
                resumo_imovel=resolver_fase(tuple(e for item in itens for e in item.eventos)),
            )
        )
    return casos
