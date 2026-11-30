from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.aprofundamento.pagina import extrair, extrair_movimentacoes
from .aquisicao_modelos import DocumentoAdquirido, TextoDocumental
from .coleta import destino_documento, diagnostico_acesso
from .entrada import CNJ
from .modelos import identificador


class _TextoHTML(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.partes, self.oculto = [], 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.oculto += 1
        elif not self.oculto and tag in {"p", "div", "br", "tr", "h1", "h2", "h3", "li"}:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.oculto = max(0, self.oculto - 1)
        elif not self.oculto and tag in {"p", "div", "tr", "li"}:
            self.partes.append("\n")
        elif not self.oculto and tag in {"td", "th"}:
            self.partes.append(" | ")

    def handle_data(self, data):
        if not self.oculto:
            self.partes.append(data)

    def texto(self):
        return "\n".join(linha.strip() for linha in "".join(self.partes).splitlines() if linha.strip())


def baixar_documento(recurso: dict, cliente, destino: Path) -> DocumentoAdquirido:
    cnj, url = recurso["cnj"], recurso["url"]
    if not destino_documento(url, cnj):
        raise FalhaConsulta("destino_invalido", "Link documental sem vínculo CNJ válido")
    bruto, mime, final = cliente.get_bytes(url)
    if not destino_documento(final, cnj):
        raise FalhaConsulta("redirecionamento_manual", "Documento redirecionado para destino inesperado")
    if len(bruto) > 20_000_000:
        raise FalhaConsulta("limite_atingido", "Documento excede 20 MB")
    if not bruto.startswith(b"%PDF"):
        impedimento = diagnostico_acesso(bruto.decode("utf-8", errors="replace"))
        if impedimento:
            raise FalhaConsulta(impedimento, f"Documento {impedimento}")
        if mime != "text/html":
            raise FalhaConsulta("formato_nao_suportado", "Resposta não é PDF nem HTML")
    id_ = identificador(cnj, recurso["recurso_id"], "tribunal_publico")
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / (id_ + (".pdf" if bruto.startswith(b"%PDF") else ".html"))
    caminho.write_bytes(bruto)
    return DocumentoAdquirido(id_, cnj, "tribunal_publico", recurso["tipo"], str(caminho.resolve()), sha256(bruto).hexdigest(), final, recurso["recurso_id"], "link_cnj_explicito", None, datetime.now(timezone.utc).isoformat())


def converter_documento(documento: DocumentoAdquirido, destino: Path) -> TextoDocumental:
    def pendente(estado, motivo=None):
        return TextoDocumental(documento, None, None, (), estado, motivo)
    caminho = Path(documento.caminho_bruto)
    if not caminho.is_file():
        return pendente("evidencia_invalida", "Arquivo ausente")
    if caminho.stat().st_size > 20_000_000:
        return pendente("limite_atingido")
    bruto = caminho.read_bytes()
    if sha256(bruto).hexdigest() != documento.sha256_bruto:
        return pendente("evidencia_invalida", "Hash da fonte mudou")
    if bruto.startswith(b"%PDF"):
        with TemporaryDirectory(prefix="localizacoes-pdf-") as temp:
            resultado = Path(temp) / "resultado.json"
            try:
                retorno = subprocess.run([sys.executable, "-m", "guicredito.localizacoes.pdf_texto", str(caminho), str(resultado)], timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if retorno.returncode or not resultado.is_file():
                    return pendente("limite_atingido", "Worker PDF não concluiu")
                dados = json.loads(resultado.read_text(encoding="utf-8"))
            except subprocess.TimeoutExpired:
                return pendente("limite_atingido", "Conversão excedeu 60 segundos")
            if dados["estado"] != "texto_disponivel":
                return pendente(dados["estado"], dados.get("motivo"))
            paginas = tuple(dados["paginas"])
    else:
        try:
            texto = bruto.decode("utf-8-sig")
        except UnicodeError:
            return pendente("formato_nao_suportado", "Texto não está em UTF-8")
        impedimento = diagnostico_acesso(texto) if "<" in texto else None
        if impedimento in {"captcha", "bloqueado", "acesso_restrito"}:
            return pendente(impedimento)
        if caminho.suffix.lower() == ".pdf":
            return pendente("formato_nao_suportado", "Arquivo PDF sem assinatura PDF")
        if documento.tipo in {"capa", "movimentacoes"} and documento.origem == "tribunal_publico":
            if documento.tipo == "capa":
                dados = extrair(texto, documento.cnj)
                if dados["status"] not in {"coletado", "coletado_parcial"}:
                    return pendente("cnj_divergente" if dados["status"] == "processo_divergente" else "formato_nao_suportado")
                texto = "\n".join(f"Órgão: {v}" for k, v in dados["campos"].items() if k == "foro" and v)
            else:
                dados = extrair_movimentacoes(texto)
                texto = "\n\n".join(" | ".join(row) for row in dados.get("movimentacoes_linhas", []))
        elif caminho.suffix.lower() == ".json":
            try:
                dados = json.loads(texto)
                texto = dados["texto"]
                if not isinstance(texto, str):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                return pendente("formato_nao_suportado", "JSON precisa conter texto")
        elif caminho.suffix.lower() in {".html", ".htm"} or "<html" in texto.lower():
            texto = _TextoHTML(texto).texto()
        elif caminho.suffix.lower() != ".txt":
            return pendente("formato_nao_suportado")
        paginas = (texto,)
    conteudo = "\n".join(paginas)
    cabecalhos = re.findall(r"^\s*(?:processo(?:\s+(?:digital|judicial|n[uú]mero))?|autos)\s*(?:n[.º°o]*\s*)?[:.-]?\s*(" + CNJ.pattern + r")", conteudo, re.I | re.M)
    if any(re.sub(r"\D", "", n) != documento.cnj for n in cabecalhos):
        return pendente("cnj_divergente")
    if bruto.startswith(b"%PDF") and documento.vinculo_cnj in {"cabecalho", "declarado_usuario"}:
        numeros = {re.sub(r"\D", "", n) for n in CNJ.findall(conteudo)}
        if numeros and documento.cnj not in numeros:
            return pendente("cnj_divergente")
        principal = cabecalhos or re.search(r"^\s*" + re.escape(documento.cnj) + r"\s*$", conteudo, re.M)
        if not principal and documento.vinculo_cnj != "declarado_usuario":
            return pendente("cnj_nao_comprovado", "PDF sem processo principal identificado; conferir e declarar vínculo no manifesto")
    if not any(p.strip() for p in paginas):
        return pendente("sem_texto")
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    texto_path = destino / (identificador(documento.id, documento.sha256_bruto) + ".json")
    texto_path.write_text(json.dumps({"paginas": paginas}, ensure_ascii=False), encoding="utf-8")
    return TextoDocumental(documento, str(texto_path.resolve()), sha256(texto_path.read_bytes()).hexdigest(), paginas, "texto_disponivel")
