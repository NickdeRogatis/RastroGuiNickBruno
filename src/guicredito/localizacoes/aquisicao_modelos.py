"""Contratos de seleção, aquisição e leitura, separados da localização extraída."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CasoSelecionado:
    cnj: str
    score: float
    posicao_original: int
    ordem_lote: int
    versao_score: str | None


@dataclass(frozen=True)
class SelecaoLote:
    id: str
    planilha: str
    sha256_planilha: str
    selecionado_em: str
    casos: tuple[CasoSelecionado, ...]
    observacoes: tuple[str, ...] = ()


@dataclass(frozen=True)
class DocumentoAdquirido:
    id: str
    cnj: str
    origem: str
    tipo: str
    caminho_bruto: str
    sha256_bruto: str
    url: str | None
    recurso_id: str
    vinculo_cnj: str
    data_documento: str | None
    coletado_em: str | None


@dataclass(frozen=True)
class ResultadoColeta:
    caso: CasoSelecionado
    estado: str
    documentos: tuple[DocumentoAdquirido, ...] = ()
    pendencias: tuple[str, ...] = ()
    interromper_portal: str | None = None
    recursos: tuple[dict, ...] = ()


@dataclass(frozen=True)
class TextoDocumental:
    documento: DocumentoAdquirido
    caminho_texto: str | None
    sha256_texto: str | None
    paginas: tuple[str, ...]
    estado_leitura: str
    motivo: str | None = None


@dataclass(frozen=True)
class Preparacao:
    manifesto: str
    documentos: tuple[TextoDocumental, ...]
    pendencias: tuple[str, ...]
