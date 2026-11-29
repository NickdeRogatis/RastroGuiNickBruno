"""e-SAJ name search: build the URL and read the result list.

Checked on 25/11/2026: ``search.do`` with ``cbPesquisa=NMPARTE`` and
``cdForo=-1`` searches every court of first instance with no captcha.
The site matches part of a name, so ``filtrar`` keeps only rows whose
party name is the same as the debtor's after ``normalizar``.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urlencode, urljoin

from guicredito.aprofundamento.cnj import BASE
from guicredito.aprofundamento.pagina import Arvore, diagnostico
from guicredito.djen.texto import normalizar
from guicredito.historico.modelos import LinhaLista

_PASSIVO = ("exectd", "executad", "reqd", "requerid", "embargd", "embargad", "devedor", "impugnad")
_ATIVO = ("exeqt", "exequente", "autor", "reqt", "requerente", "embargt", "embargant", "credor", "impugnant")
_CNJ = re.compile(r"\d{7}-\d{2}\.\d{4}\.8\.26\.\d{4}")
_TOTAL = re.compile(r"(\d[\d.]*)\s+processos? encontrados?", re.IGNORECASE)


@dataclass(frozen=True)
class Lista:
    status: str  # "ok", "nao_localizado", "captcha", "bloqueado", "indisponivel", "pagina_de_processo", "layout_nao_reconhecido"
    total: int | None
    linhas: tuple[LinhaLista, ...]
    proxima: bool


def url_busca(nome: str, pagina: int = 1) -> str:
    params = {"conversationId": "", "cbPesquisa": "NMPARTE", "dadosConsulta.valorConsulta": nome, "cdForo": "-1"}
    if pagina == 1:
        return BASE + "search.do?" + urlencode(params)
    return BASE + "trocarPagina.do?" + urlencode({"paginaConsulta": pagina, **params})


def polo(rotulo: str) -> str:
    r = normalizar(rotulo).strip(" :.")
    if r in {"re", "reu"} or r.startswith(_PASSIVO):
        return "passivo"
    if r.startswith(_ATIVO):
        return "ativo"
    return "outro"


def filtrar(linhas, chave: str) -> tuple[list[LinhaLista], int]:
    iguais = [l for l in linhas if normalizar(l.nome_parte) == chave]
    return iguais, len(linhas) - len(iguais)


def _classes(no) -> set[str]:
    return set(no.attrs.get("class", "").split())


def _primeiro(no, classe: str):
    return next((n for n in no.todos() if classe in _classes(n)), None)


def _texto(no, classe: str) -> str:
    achado = _primeiro(no, classe)
    return achado.texto() if achado else ""


def _data_e_vara(texto: str) -> tuple[date | None, str]:
    data, _, vara = texto.partition(" - ")
    try:
        return datetime.strptime(data.strip(), "%d/%m/%Y").date(), vara.strip()
    except ValueError:
        return None, texto.strip()


def impedimento(html: str) -> str | None:
    """``pagina.diagnostico`` plus the e-SAJ soft refusal seen in the 25/11 run."""
    texto = normalizar(Arvore(html).raiz.texto())
    if "nao foi possivel executar esta operacao" in texto:
        return "indisponivel"
    if "foram encontrados muitos processos" in texto:
        return "muitos_processos"  # a name too common: the site refuses to list it
    return diagnostico(html)


def ler_lista(html: str) -> Lista:
    impedimento_ = impedimento(html)
    if impedimento_ in {"captcha", "bloqueado", "indisponivel", "nao_localizado", "muitos_processos"}:
        return Lista(impedimento_, 0 if impedimento_ == "nao_localizado" else None, (), False)
    raiz = Arvore(html).raiz
    linhas: list[LinhaLista] = []
    foro = ""
    for no in raiz.todos():
        if no.tag == "h2" and "foroDosProcessos" in _classes(no):
            foro = no.texto()
        elif no.tag == "li" and (link := _primeiro(no, "linkProcesso")) is not None:
            numero = _CNJ.search(link.texto())
            if numero is None:
                continue
            recebido, vara = _data_e_vara(_texto(no, "dataLocalDistribuicaoProcesso"))
            linhas.append(LinhaLista(
                processo=re.sub(r"\D", "", numero[0]),
                rotulo=_texto(no, "tipoDeParticipacao"),
                nome_parte=_texto(no, "nomeParte"),
                classe=_texto(no, "classeProcesso"),
                assunto=_texto(no, "assuntoPrincipalProcesso"),
                recebido_em=recebido,
                vara=vara,
                foro=foro,
                url=urljoin(BASE, link.attrs.get("href", "")),
            ))
    if not linhas:
        if any(n.attrs.get("id") == "numeroProcesso" for n in raiz.todos()):
            return Lista("pagina_de_processo", 1, (), False)
        return Lista("layout_nao_reconhecido", None, (), False)
    total = _TOTAL.search(raiz.texto())
    proxima = any("unj-pagination__next" in _classes(n) for n in raiz.todos())
    return Lista("ok", int(total[1].replace(".", "")) if total else None, tuple(linhas), proxima)
