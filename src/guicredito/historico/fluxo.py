"""Search each debtor by name, open their cases, stop on the first block.

``pesquisar`` handles one person: list pages (up to ``max_paginas``), the
exact-name filter, then opens up to ``max_abertos`` cases where the person
is the passive side, newest first, plus the DJEN case. Each case is opened
with ``aprofundamento.fluxo.consultar_caso``, the same code the deepening
step uses. ``rodar`` goes person by person and writes what it has, also
when a captcha or block stops it. ``reprocessar`` runs again from the
saved pages, with no request to the site.
"""

import json
import re
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.aprofundamento.fluxo import consultar_caso, gravar_json
from guicredito.aprofundamento.pagina import Arvore, extrair
from guicredito.djen.texto import normalizar
from guicredito.historico.busca import filtrar, ler_lista, polo, url_busca
from guicredito.historico.cache import ClienteArquivo
from guicredito.historico.marcas import marcar
from guicredito.historico.modelos import CasoDjen, Devedor, LinhaLista, Pessoa, ProcessoPessoa

PARAR = {"captcha", "bloqueado", "indisponivel", "erro_rede", "erro_http", "redirecionamento_manual", "layout_nao_reconhecido"}
_PARAR_PROCESSO = {"captcha", "bloqueado", "indisponivel", "erro_rede", "redirecionamento_manual"}
_LIDOS = {"coletado", "coletado_parcial"}


class _Parada(Exception):
    def __init__(self, status):
        self.status = status


class _SemLista(_Parada):
    """No usable list (nothing found, or a name too common): the DJEN case is still opened."""


def _data(texto: str | None) -> date | None:
    m = re.search(r"\d{2}/\d{2}/\d{4}", texto or "")
    if not m:
        return None
    try:
        return datetime.strptime(m[0], "%d/%m/%Y").date()
    except ValueError:
        return None


def _linha_da_pagina(html: str, chave: str, url: str) -> LinhaLista | None:
    """The site skipped the list and opened the only case: keep it if the debtor is a party."""
    raiz = Arvore(html).raiz
    alvo = next((n for n in raiz.todos() if n.attrs.get("id") == "numeroProcesso"), None)
    numero = re.sub(r"\D", "", alvo.texto()) if alvo else ""
    if len(numero) != 20:
        return None
    dados = extrair(html, numero)
    for linha in dados.get("partes_linhas", []):
        if len(linha) >= 2 and normalizar(linha[1]).startswith(chave):
            c = dados.get("campos", {})
            return LinhaLista(numero, linha[0], linha[1], c.get("classe") or "", c.get("assunto") or "",
                              _data(c.get("distribuicao_texto")), c.get("vara") or "", c.get("foro") or "", url)
    return None


def _buscar(devedor: Devedor, cliente, max_paginas: int):
    linhas: list[LinhaLista] = []
    total = None
    truncada = False
    pagina = 1
    while True:
        url = url_busca(devedor.nome, pagina)
        try:
            html = cliente.get(url)
        except FalhaConsulta as e:
            raise _Parada(e.status) from e
        lista = ler_lista(html)
        if lista.status in PARAR:
            raise _Parada(lista.status)
        if lista.status in {"nao_localizado", "muitos_processos"}:
            raise _SemLista(lista.status)
        if lista.status == "pagina_de_processo":
            unica = _linha_da_pagina(html, devedor.chave, url)
            return ([unica] if unica else []), 1, (0 if unica else 1), False
        total = lista.total if total is None else total
        linhas.extend(lista.linhas)
        if not lista.proxima:
            break
        if pagina >= max_paginas:
            truncada = True
            break
        pagina += 1
    iguais, descartadas = filtrar(linhas, devedor.chave)
    return iguais, total, descartadas, truncada


def _situacao(resultado: dict, pasta: Path) -> str | None:
    situacao = (resultado.get("campos") or {}).get("situacao_texto")
    if situacao:
        return situacao
    # e-SAJ shows a status tag only for cases that are not running (Extinto, Arquivado...).
    for evidencia in resultado.get("evidencias", []):
        arquivo = pasta / evidencia["arquivo"]
        if arquivo.exists():
            raiz = Arvore(arquivo.read_text(encoding="utf-8")).raiz
            tag = next((n for n in raiz.todos() if n.attrs.get("id") == "labelSituacaoProcesso"), None)
            if tag and tag.texto():
                return tag.texto()
    return None


def _abrir(base: ProcessoPessoa, cliente, pasta: Path) -> ProcessoPessoa:
    destino = pasta / "processos" / base.processo
    r = consultar_caso({"numero_processo": base.processo}, cliente, destino)
    status = r.get("status", "erro")
    interromper = r.get("interromper_lote")
    if status in _PARAR_PROCESSO or interromper in {"captcha", "bloqueado"}:
        raise _Parada(interromper if interromper in {"captcha", "bloqueado"} else status)
    if status == "consultar_eproc":
        return _com(base, aberto=False, status="conferir_eproc")
    if status not in _LIDOS:
        return _com(base, aberto=False, status=status)
    situacao = _situacao(r, destino)
    marcas, trechos = marcar(situacao, r.get("movimentacoes_linhas") or [])
    campos = r.get("campos") or {}
    return _com(base, aberto=True, status="coletado", situacao=situacao, marcas=marcas, trechos=trechos,
                classe=base.classe or campos.get("classe") or "", assunto=base.assunto or campos.get("assunto") or "",
                vara=base.vara or campos.get("vara") or "", foro=base.foro or campos.get("foro") or "",
                recebido_em=base.recebido_em or _data(campos.get("distribuicao_texto")))


def _com(base: ProcessoPessoa, **mudancas) -> ProcessoPessoa:
    from dataclasses import replace
    return replace(base, **mudancas)


def _de_linha(l: LinhaLista) -> ProcessoPessoa:
    return ProcessoPessoa(l.processo, "lista", polo(l.rotulo), l.rotulo, l.classe, l.assunto, l.recebido_em,
                          l.vara, l.foro, l.url, False, "nao_aberto", None, (), ())


def _do_djen(caso: CasoDjen) -> ProcessoPessoa:
    return ProcessoPessoa(caso.processo, "djen", "passivo", "", "", "", None, "", "", "", False, "nao_aberto", None, (), ())


def pesquisar(devedor: Devedor, cliente, pasta: Path, max_abertos: int, max_paginas: int) -> Pessoa:
    url = url_busca(devedor.nome)
    sem_lista = None
    try:
        linhas, total, descartadas, truncada = _buscar(devedor, cliente, max_paginas)
    except _SemLista as s:
        linhas, total, descartadas, truncada, sem_lista = [], (0 if s.status == "nao_localizado" else None), 0, False, s.status
    except _Parada as p:
        return Pessoa(devedor, p.status, url, None, False, 0, ())
    processos = [_de_linha(l) for l in linhas]
    vistos = {p.processo for p in processos}
    processos += [_do_djen(c) for c in devedor.casos if c.processo not in vistos]
    djen = {c.processo for c in devedor.casos}
    passivos = sorted((p for p in processos if p.polo == "passivo" and p.processo not in djen),
                      key=lambda p: (p.recebido_em is None, -(p.recebido_em or date.min).toordinal()))
    abrir = djen | {p.processo for p in passivos[:max_abertos]}
    situacao = "consultada" if linhas else ("muitos_processos" if sem_lista == "muitos_processos" else "nenhum_processo")
    feitos: list[ProcessoPessoa] = []
    for i, p in enumerate(processos):
        if p.processo not in abrir:
            feitos.append(p)
            continue
        try:
            feitos.append(_abrir(p, cliente, pasta))
        except _Parada as parada:
            return Pessoa(devedor, parada.status, url, total, truncada, descartadas, tuple(feitos + processos[i:]))
    return Pessoa(devedor, situacao, url, total, truncada, descartadas, tuple(feitos))


def _json(valor):
    return valor.isoformat() if isinstance(valor, date) else str(valor)


def rodar(devedores: list[Devedor], cliente, saida: Path, max_abertos: int = 10, max_paginas: int = 10,
          escrever=None) -> list[Pessoa]:
    saida = Path(saida)
    gravar_json(saida / "entrada.json", {"max_abertos": max_abertos, "max_paginas": max_paginas,
                                         "devedores": [asdict(d) for d in devedores]})
    pessoas: list[Pessoa] = []
    parado = False
    for ordem, d in enumerate(devedores, start=1):
        if parado:
            pessoas.append(Pessoa(d, "nao_consultada", url_busca(d.nome), None, False, 0, ()))
            continue
        pessoa = pesquisar(d, cliente, saida, max_abertos, max_paginas)
        pessoas.append(pessoa)
        (saida / "pessoas").mkdir(parents=True, exist_ok=True)
        (saida / "pessoas" / f"{ordem:02d}.json").write_text(
            json.dumps(asdict(pessoa), ensure_ascii=False, indent=2, default=_json), encoding="utf-8")
        parado = pessoa.situacao_busca in PARAR
    if escrever is None:
        from guicredito.historico.planilha import escrever
    escrever(saida / "pessoas.xlsx", pessoas)
    return pessoas


def reprocessar(saida: Path, escrever=None) -> list[Pessoa]:
    saida = Path(saida)
    entrada = json.loads((saida / "entrada.json").read_text(encoding="utf-8"))
    devedores = [Devedor(d["nome"], d["chave"], tuple(CasoDjen(**c) for c in d["casos"])) for d in entrada["devedores"]]
    return rodar(devedores, ClienteArquivo(saida), saida, entrada["max_abertos"], entrada["max_paginas"], escrever)
