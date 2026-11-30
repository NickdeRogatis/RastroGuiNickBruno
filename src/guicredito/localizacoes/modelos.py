from dataclasses import dataclass, field
from hashlib import sha256
import json


def identificador(*partes: object) -> str:
    return sha256(json.dumps(partes, ensure_ascii=False).encode()).hexdigest()[:24]


@dataclass(frozen=True)
class EntidadeLocal:
    id: str
    processo: str
    tipo: str
    nome: str
    referencia: str | None = None


@dataclass(frozen=True)
class DocumentoLocal:
    id: str
    processo: str
    tipo: str
    texto: str
    caminho: str
    sha256: str
    data_documento: str | None = None
    pagina_secao: str | None = None
    vinculo_declarado: bool = False
    origem: str = "fornecido_usuario"
    fonte_original: dict | None = None
    localizacoes_publicas: list[dict] = field(default_factory=list)

    @property
    def evidencia_id(self) -> str:
        """Inclui metadados que influenciam interpretação e revisão da evidência."""
        return identificador(self.id, self.sha256, self.tipo, self.data_documento, self.pagina_secao, self.vinculo_declarado, self.origem, self.fonte_original, self.localizacoes_publicas)


@dataclass(frozen=True)
class OcorrenciaLocal:
    id: str
    processo: str
    entidade_id: str | None
    categoria: str
    finalidade: str
    endereco_original: str
    documento_id: str
    trecho: str
    logradouro: str | None = None
    numero: str | None = None
    complemento: str | None = None
    bairro: str | None = None
    cep: str | None = None
    municipio: str | None = None
    uf: str | None = None
    data_evento: str | None = None
    resultado_diligencia: str | None = None
    pagina_secao: str | None = None


@dataclass(frozen=True)
class PendenciaLocal:
    processo: str
    documento_id: str | None
    motivo: str


@dataclass(frozen=True)
class LoteLocal:
    lote_id: str
    entidades: tuple[EntidadeLocal, ...]
    documentos: tuple[DocumentoLocal, ...]
    pendencias: tuple[PendenciaLocal, ...]


@dataclass(frozen=True)
class ResumoLocal:
    entidade_id: str | None
    ocorrencia_ids: tuple[str, ...]
    situacao: str
    pendencias: tuple[str, ...] = ()


@dataclass(frozen=True)
class RevisaoLocal:
    ocorrencia_id: str
    decisao: str
    motivo: str
    revisado_em: str
    sha256_documento: str
