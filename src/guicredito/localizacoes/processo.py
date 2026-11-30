"""O município do processo nunca completa endereço de parte ou imóvel."""

import re

from guicredito.djen.texto import normalizar
from .modelos import DocumentoLocal, OcorrenciaLocal, identificador

_CAMPO = re.compile(r"^\s*(?:tribunal\b|foro\b|comarca\b|[óo]rg[aã]o\s*:|munic[ií]pio do processo\s*:)", re.I)
_COMARCA = re.compile(r"\b(?:comarca de|foro de|munic[ií]pio do processo\s*:)\s*([^\n,;]+)", re.I)
_UF = r"(?:AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)"


def municipio_uf(texto: str) -> tuple[str | None, str | None]:
    """Reconhece somente cidade/UF explícita, sem consultar ou completar dados."""
    match = re.search(rf"(?:^|[,;|]| - )\s*([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ '’-]+?)\s*/\s*({_UF})\b", texto, re.I)
    if not match:
        return None, None
    cidade = match[1].strip()
    if re.search(r"\b(?:ou|e|regional|central|comarca|foro|rua|avenida)\b", normalizar(cidade)):
        return None, None
    return cidade, match[2].upper()


def extrair_local_processo(documento: DocumentoLocal) -> tuple[OcorrenciaLocal, ...]:
    locais = []
    for posicao, linha in enumerate(documento.texto.splitlines()):
        if not _CAMPO.search(linha):
            continue
        cidade, uf = None, None
        comarca = _COMARCA.search(linha)
        if comarca:
            nome = comarca[1].split(" - ")[0].strip().rstrip(".")
            cidade, uf = municipio_uf(nome)
            if cidade is None and re.fullmatch(r"[A-Za-zÀ-ÿ '’-]+", nome) and not re.search(r"\b(?:ou|e|regional|central)\b", normalizar(nome)):
                cidade = nome
        elif re.match(r"\s*foro(?: de)?\s*:", linha, re.I):
            cidade, uf = municipio_uf(linha.split(":", 1)[1])
        locais.append(OcorrenciaLocal(
            id=identificador(documento.evidencia_id, "processo", posicao),
            processo=documento.processo, entidade_id=identificador(documento.processo, "processo"),
            categoria="local_processo", finalidade="foro", endereco_original=linha.strip(),
            documento_id=documento.id, trecho=linha, municipio=cidade, uf=uf,
            pagina_secao=f"{documento.pagina_secao or 'Texto'}; linha {posicao + 1}",
        ))
    return tuple(locais)
