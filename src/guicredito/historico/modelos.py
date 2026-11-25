"""The records this step passes around. No decisions live here.

``entrada`` builds a ``Devedor`` per person from the DJEN workbook.
``busca`` turns one e-SAJ result row into a ``LinhaLista``. ``fluxo``
turns rows (and opened cases) into ``ProcessoPessoa`` and gathers them in
one ``Pessoa``, which ``planilha`` writes as one row.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class CasoDjen:
    posicao: int  # the "#" column of the DJEN workbook
    pontos: int
    processo: str  # 20 digits


@dataclass(frozen=True)
class Devedor:
    nome: str
    chave: str  # texto.normalizar(nome): what names are compared by
    casos: tuple[CasoDjen, ...]


@dataclass(frozen=True)
class LinhaLista:
    processo: str
    rotulo: str  # as the site shows it: "Exectdo:", "Reqte"...
    nome_parte: str
    classe: str
    assunto: str
    recebido_em: date | None
    vara: str
    foro: str
    url: str


@dataclass(frozen=True)
class ProcessoPessoa:
    processo: str
    origem: str  # "lista" (name search) or "djen" (the DJEN case, not in the list)
    polo: str  # "passivo", "ativo" or "outro"
    rotulo: str
    classe: str
    assunto: str
    recebido_em: date | None
    vara: str
    foro: str
    url: str
    aberto: bool
    status: str  # "nao_aberto", "coletado", "conferir_eproc", or the error status
    situacao: str | None
    marcas: tuple[str, ...]
    trechos: tuple[str, ...]


@dataclass(frozen=True)
class Pessoa:
    devedor: Devedor
    situacao_busca: str  # "consultada", "nenhum_processo", "nao_consultada" or a stop status
    url_busca: str
    total_site: int | None
    truncada: bool
    descartadas: int  # rows with a similar but different name
    processos: tuple[ProcessoPessoa, ...]
