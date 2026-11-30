"""Consulta por CNJ e descoberta conservadora de recursos públicos explícitos."""
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.aprofundamento.fluxo import consultar_caso, PARAR
from guicredito.aprofundamento.pagina import Arvore, No, diagnostico, extrair
from guicredito.aprofundamento.cnj import normalizar
from .aquisicao_modelos import CasoSelecionado, DocumentoAdquirido, ResultadoColeta
from .modelos import identificador


def diagnostico_acesso(html: str) -> str | None:
    arvore = Arvore(html)
    # A capa pública inclui esse modal oculto para a pasta digital restrita.
    # Sua presença não bloqueia os dados processuais já exibidos.
    tem_capa = any(n.attrs.get("id") in {"numeroProcesso", "containerDadosPrincipaisProcesso"} for n in arvore.raiz.todos())
    if tem_capa:
        for no in list(arvore.raiz.todos()):
            no.filhos = [f for f in no.filhos if not (isinstance(f, No) and f.attrs.get("id") == "popupSenha" and re.search(r"display\s*:\s*none", f.attrs.get("style", ""), re.I))]
    if any(n.tag == "input" and n.attrs.get("type", "").lower() == "password" for n in arvore.raiz.todos()):
        return "acesso_restrito"
    texto = arvore.raiz.texto().casefold()
    if any(p in texto for p in ("informe a senha do processo", "necessário autenticar", "autenticação necessária")):
        return "acesso_restrito"
    return diagnostico(html)


def destino_documento(url: str, cnj: str) -> bool:
    p = urlsplit(url)
    # Só arquivos diretos explicitamente ligados ao CNJ; nenhuma rota de ação/token.
    if p.scheme != "https" or p.netloc != "esaj.tjsp.jus.br" or not p.path.startswith("/cpopg/"):
        return False
    if not p.path.lower().endswith((".pdf", ".html", ".htm")) or ".." in p.path or "%" in p.path:
        return False
    params = parse_qs(p.query)
    if set(params) - {"numeroProcesso", "documento", "idDocumento"} or len(params.get("numeroProcesso", [])) != 1:
        return False
    try:
        return normalizar(params["numeroProcesso"][0]) == cnj
    except ValueError:
        return False


def descobrir_documentos(html: str, cnj: str, url: str) -> tuple[dict, ...]:
    if extrair(html, cnj).get("status") not in {"coletado", "coletado_parcial"}:
        return ()
    encontrados = {}
    for no in Arvore(html).raiz.todos():
        if no.tag != "a" or not re.search(r"documento|decis[aã]o|senten[cç]a|certid[aã]o", no.texto(), re.I):
            continue
        destino = urljoin(url, no.attrs.get("href", ""))
        if destino_documento(destino, cnj):
            encontrados[destino] = {"url": destino, "cnj": cnj, "tipo": "documento_publico", "recurso_id": identificador(cnj, destino), "pagina_pai": url, "sha256_pagina_pai": sha256(html.encode()).hexdigest()}
    return tuple(encontrados.values())


class _ConsultaVerificada:
    def __init__(self, cliente):
        self.cliente = cliente

    def get(self, url):
        html = self.cliente.get(url)
        if diagnostico_acesso(html) == "acesso_restrito":
            raise FalhaConsulta("acesso_restrito", "Consulta exige autenticação ou senha do processo")
        return html


def coletar_caso(caso: CasoSelecionado, cliente, destino: Path) -> ResultadoColeta:
    destino = Path(destino)
    r = consultar_caso({"numero_processo": caso.cnj, "pontuacao_original": caso.score, "posicao_original": caso.posicao_original}, _ConsultaVerificada(cliente), destino)
    estado = r["status"]
    interromper = r.get("interromper_lote") or (estado if estado in PARAR | {"acesso_restrito", "limite_atingido"} else None)
    if estado not in {"coletado", "coletado_parcial"}:
        estado = {"consultar_eproc": "eproc_pendente_validacao", "processo_divergente": "cnj_divergente"}.get(estado, estado)
        return ResultadoColeta(caso, estado, pendencias=(estado,), interromper_portal=interromper)
    evidencias = r.get("evidencias", [])
    capa = next((e for e in reversed(evidencias) if e["arquivo"] != "movimentacoes.html.txt"), None)
    documentos, recursos, pendencias = [], (), []
    if capa:
        caminho = destino / capa["arquivo"]
        html = caminho.read_text(encoding="utf-8")
        documentos.append(DocumentoAdquirido(identificador(caso.cnj, "capa"), caso.cnj, "tribunal_publico", "capa", str(caminho.resolve()), capa["sha256"], r["url_pagina"], "capa", "cabecalho", None, r["consultado_em"]))
        recursos = descobrir_documentos(html, caso.cnj, r["url_pagina"])
    if r.get("movimentacoes_linhas"):
        mov = next((e for e in evidencias if e["arquivo"] == "movimentacoes.html.txt"), capa)
        documentos.append(DocumentoAdquirido(identificador(caso.cnj, "movimentacoes"), caso.cnj, "tribunal_publico", "movimentacoes", str((destino / mov["arquivo"]).resolve()), mov["sha256"], r.get("url_movimentacoes", r["url_pagina"]), "movimentacoes", "pagina_pai", None, r["consultado_em"]))
    if not recursos:
        pendencias.append("Capa/movimentações acessíveis; nenhum link de documento individual público suportado foi identificado.")
    if r.get("referencia_eproc"):
        pendencias.append("Há referência ao eproc; cobertura nesse sistema pendente de validação.")
    if interromper:
        pendencias.append(interromper)
    final = "parcial" if interromper or estado == "coletado_parcial" else ("coletado" if recursos else "sem_documentos_publicos")
    return ResultadoColeta(caso, final, tuple(documentos), tuple(pendencias), interromper, recursos)
