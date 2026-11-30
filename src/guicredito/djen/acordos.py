"""Recent settlements: evidence, identity and calendar window, never names alone."""
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from pathlib import Path

from .modelos import Bloco, Caso, Parte, Sinal, VinculoRevisado
from .texto import formatar_cnj, normalizar


def ler_vinculos(caminho: Path) -> tuple[VinculoRevisado, ...]:
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    campos = set(VinculoRevisado.__dataclass_fields__)
    if not isinstance(dados, list):
        raise ValueError("Vínculos devem ser uma lista de registros revisados.")
    resultado = []
    for dado in dados:
        if not isinstance(dado, dict) or set(dado) != campos or any(
            not isinstance(v, str) or not v.strip() for v in dado.values()
        ):
            raise ValueError("Vínculo exige CNJs, partes, evidência e data de revisão.")
        dado = dict(dado)
        for campo in ("processo_alvo", "processo_acordo"):
            valor = dado[campo].strip()
            if not re.fullmatch(r"\d{20}|\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}", valor):
                raise ValueError("CNJ inválido no vínculo.")
            dado[campo] = re.sub(r"\D", "", valor)
        dado["revisado_em"] = date.fromisoformat(dado["revisado_em"])
        resultado.append(VinculoRevisado(**dado))
    return tuple(resultado)


def _partes(caso):
    return caso.devedores or tuple(Parte(n, False) for n in (caso.devedor or "").split("; ") if n)


def _chave(parte):
    return normalizar(parte.nome)


def _documento(parte):
    d = re.sub(r"\D", "", parte.documento or "")
    return d if len(d) in (11, 14) and "*" not in (parte.documento or "") else None


def _participantes(caso, acordo):
    partes = _partes(caso)
    if acordo.sujeito == "*":
        return partes
    if acordo.sujeito:
        return tuple(p for p in partes if _chave(p) in acordo.sujeito.split("; "))
    return partes if len(partes) == 1 else ()


def _acordo(caso, referencia):
    eventos = [e for e in caso.eventos if e.contexto == "acordo" and e.data_publicacao <= referencia]
    homologacoes = [e for e in eventos if e.chave == "acordo_homologado" and e.data_evento and e.data_evento <= referencia]
    if not homologacoes:
        return None, ()
    acordo = max(homologacoes, key=lambda e: (e.data_evento, e.data_publicacao))
    if any(e.chave == "acordo_descumprido" and (e.data_evento or e.data_publicacao) >= acordo.data_evento for e in eventos):
        return None, ()
    try:
        inicio = referencia.replace(year=referencia.year - 5)
    except ValueError:
        inicio = referencia.replace(year=referencia.year - 5, day=28)
    if acordo.data_evento < inicio:
        return None, ()
    # Related property facts must refer to this settlement episode, not an older one.
    ligados = tuple(e for e in eventos if e.chave in {"acordo_com_imovel", "acordo_resultado_patrimonial"}
                    and e.data_publicacao >= acordo.data_publicacao)
    return acordo, ligados


def marcar_acordos(casos: list[Caso], referencia: Iterable[Caso], *,
                   data_referencia: date | None = None,
                   vinculos: tuple[VinculoRevisado, ...] = ()) -> list[Caso]:
    referencias = list(referencia)
    data_referencia = data_referencia or max((c.ultima_data for c in casos + referencias), default=date.today())
    por_numero = {c.numero_processo: c for c in referencias + casos}
    revisados = set()
    for v in vinculos:
        a, b = por_numero.get(v.processo_alvo), por_numero.get(v.processo_acordo)
        if a is None or b is None:
            raise ValueError("Processo do vínculo não consta dos dados desta rodada.")
        if normalizar(v.devedor_alvo) not in {_chave(p) for p in _partes(a)} or normalizar(v.devedor_acordo) not in {_chave(p) for p in _partes(b)}:
            raise ValueError("A parte do vínculo não consta no polo devedor do processo.")
        revisados.add((v.processo_alvo, v.processo_acordo, normalizar(v.devedor_alvo), normalizar(v.devedor_acordo)))

    indice = defaultdict(set)
    acordos = {}
    for origem in referencias:
        acordo, ligados = _acordo(origem, data_referencia)
        if acordo:
            acordos[origem.numero_processo] = (origem, acordo, ligados)
            for p in _partes(origem):
                if len(_chave(p).split()) >= 3:
                    indice[("nome", _chave(p))].add(origem.numero_processo)
                if _documento(p):
                    indice[("doc", _documento(p))].add(origem.numero_processo)
    marcados = []
    for caso in casos:
        sinais = tuple(s for s in caso.sinais if s.chave != "acordo_outro_processo")
        pendencias = list(caso.pendencias)
        melhor = None
        candidatos = set()
        for p in _partes(caso):
            candidatos.update(indice[("nome", _chave(p))])
            if _documento(p):
                candidatos.update(indice[("doc", _documento(p))])
        candidatos.update(v.processo_acordo for v in vinculos if v.processo_alvo == caso.numero_processo)
        for numero in sorted(candidatos):
            if numero == caso.numero_processo or caso.acordo_vigente or numero not in acordos:
                continue
            origem, acordo, ligados = acordos[numero]
            confirmado = any(
                (_documento(p) is not None and _documento(p) == _documento(q)) or
                (caso.numero_processo, numero, _chave(p), _chave(q)) in revisados
                for p in _partes(caso) for q in _participantes(origem, acordo)
            )
            if not confirmado:
                pendencias.append(f"Confirmar identidade do devedor no acordo do processo {formatar_cnj(numero)}.")
                continue
            chaves = {e.chave for e in ligados}
            pontos = 40 if "acordo_resultado_patrimonial" in chaves else 30 if "acordo_com_imovel" in chaves else 20
            candidato = (pontos, acordo.data_evento, numero, acordo, ligados)
            if melhor is None or candidato[:3] > melhor[:3]:
                melhor = candidato
        evidencias = ()
        if melhor:
            pontos, dia, numero, acordo, ligados = melhor
            aproximada = " (data aproximada pela publicação)" if acordo.data_aproximada else ""
            sinal = Sinal("acordo_outro_processo", Bloco.ACORDO, pontos, "acordo recente em outro processo",
                          f"Acordo em {dia:%d/%m/%Y}{aproximada}, processo {formatar_cnj(numero)}: {acordo.trecho}")
            sinais += (sinal,)
            evidencias = (acordo, *ligados)
        marcados.append(replace(caso, sinais=sinais, acordo_evidencias=evidencias,
                                pendencias=tuple(dict.fromkeys(pendencias))))
    return marcados
