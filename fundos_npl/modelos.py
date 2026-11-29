from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Variante:
    texto: str
    origem: str
    ampla: bool = False
    validada: bool = True


@dataclass(frozen=True)
class Fundo:
    id: str
    nome: str
    cnpj: str
    variantes: tuple[Variante, ...]


@dataclass(frozen=True)
class Parte:
    nome: str
    documento: str | None = None
    papel: str | None = None


@dataclass(frozen=True)
class RegistroImportado:
    fundo_id: str
    processo_original: str
    cnj: str | None
    aba: str
    linha: int
    valores: dict
    hyperlinks: dict[str, str]
    pendencias: tuple[str, ...]


@dataclass(frozen=True)
class ResultadoImportacao:
    arquivo_sha256: str
    registros: tuple[RegistroImportado, ...]


@dataclass(frozen=True)
class Evidencia:
    fonte: str
    chave: str
    versao: str
    cnj: str | None
    dados: dict
    bruto_sha256: str
    coletada_em: str
    cancelada: bool = False


@dataclass(frozen=True)
class Consulta:
    chave: str
    fonte: str
    fundo_id: str | None
    parametros: dict
    inicio: date | None
    fim: date | None
    cursor: str | None
    estado: str
    motivo: str | None


@dataclass(frozen=True)
class Pagina:
    evidencias: tuple[Evidencia, ...]
    bruto: bytes
    proximo_cursor: str | None
    total: int | None
    estado: str
    motivo: str | None = None


@dataclass(frozen=True)
class Evento:
    id: str
    evidencia_chave: str
    evidencia_versao: str
    regra_versao: str
    cnj: str
    tipo: str
    data_ato: str | None
    data_publicacao: str | None
    trecho: str
    estado: str
