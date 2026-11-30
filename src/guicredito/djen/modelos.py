"""The records the other files pass to each other. No decisions live here.

``leitura`` builds a ``Publicacao`` for one act in the gazette.
``fonte`` builds a ``CadernoInfo`` for one downloaded zip. ``casos.resumir``
turns a publication into a ``ResumoPublicacao`` (parties, signals, cited
years). ``casos.montar_casos`` folds those into one ``Caso`` per process
number. ``pontuacao`` wraps a case in ``CasoPontuado``. ``pipeline`` fills
a ``ResumoRodada`` with the counts printed at the end, and ``planilha``
reads that to write the Como ler sheet.

``TipoCredor`` and ``Bloco`` are the labels ``partes``, ``sinais`` and
``pontuacao`` share, so a bank found in one file is the same bank scored
in another.
"""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class TipoCredor(StrEnum):
    BANCO = "Banco"
    FUNDO = "Fundo"
    PESSOA = "Pessoa"
    EMPRESA = "Empresa"


class Bloco(StrEnum):
    """Which part of the score a ``Sinal`` counts toward.

    ``sinais.CATALOGO`` gives every signal one block. ``pontuacao`` adds up
    the points of each block separately, up to that block's cap, and
    ``planilha`` uses the block to choose the column the label goes in.
    """

    ACORDO = "acordo"  # verified recent settlement (max 40)
    IMOVEL = "imovel"  # legacy real-estate labels; events resolve score
    TRANSITO = "transito"  # final judgment (max 15)
    DESGASTE = "desgaste"  # wear labels only; no positive points
    VEICULO = "veiculo"  # car (max 3)
    DESCONTO = "desconto"  # negative points, no cap (no assets, Defensoria...)
    ALERTA = "alerta"  # 0 points, shown only as a warning


@dataclass(frozen=True)
class Destinatario:
    nome: str
    polo: str


@dataclass(frozen=True)
class Publicacao:
    id: int
    data: date
    tipo: str
    orgao: str
    numero_processo: str
    classe: str
    texto: str
    link: str
    destinatarios: tuple[Destinatario, ...]


@dataclass(frozen=True)
class CadernoInfo:
    sigla: str
    data: date
    versao: int
    total_comunicacoes: int
    numero_paginas: int
    tamanho_bytes: int
    hash: str
    url: str


@dataclass(frozen=True)
class Sinal:
    chave: str
    bloco: Bloco
    pontos: int
    rotulo: str
    trecho: str


@dataclass(frozen=True)
class Parte:
    nome: str
    empresa: bool
    documento: str | None = None
    papel: str | None = None
    origem: str | None = None


VERSAO_SCORE = "reuniao-2026-11-29-v2"


@dataclass(frozen=True)
class EventoScore:
    chave: str
    processo: str
    data_evento: date | None
    data_publicacao: date
    data_aproximada: bool
    imovel_id: str | None
    sujeito: str | None
    trecho: str
    fonte: str
    contexto: str


@dataclass(frozen=True)
class ResumoImovel:
    fase: str = "sem_evidencia"
    bonus: int = 0
    desconto: int = 0
    evidencias: tuple[EventoScore, ...] = ()
    pendencias: tuple[str, ...] = ()
    evidencias_pontuadas: tuple[EventoScore, ...] = ()


@dataclass(frozen=True)
class VinculoRevisado:
    processo_alvo: str
    processo_acordo: str
    devedor_alvo: str
    devedor_acordo: str
    evidencia: str
    revisado_em: date


@dataclass(frozen=True)
class ResumoPublicacao:
    numero_processo: str
    data: date
    tipo: str
    orgao: str
    classe: str
    link: str
    credores: tuple[str, ...]
    devedores: tuple[Parte, ...]
    sinais: tuple[Sinal, ...]
    anos_citados: tuple[int, ...]
    eventos: tuple[EventoScore, ...] = ()


@dataclass(frozen=True)
class EvidenciaAlerta:
    tipo: str
    etapa: str
    processo_origem: str
    sujeito: str | None
    documento: str | None
    polo: str | None
    imovel_id: str | None
    data_evento: date | None
    data_publicacao: date
    trecho: str
    fonte: str
    obrigacao_id: str | None = None


@dataclass(frozen=True)
class VinculoAlertaRevisado:
    caso_alvo: str
    processo_origem: str
    sujeito_origem: str
    sujeito_alvo: str
    polo_alvo: str
    imovel_id: str | None
    evidencia: str
    revisado_em: date


@dataclass(frozen=True)
class AlertaCaso:
    tipo: str
    estado: str
    sujeito: str | None
    polo: str | None
    imovel_id: str | None
    evidencias: tuple[EvidenciaAlerta, ...]
    motivo: str


@dataclass(frozen=True)
class Caso:
    numero_processo: str
    classe: str
    orgao: str
    comarca: str
    link: str
    credor: str | None
    tipo_credor: TipoCredor | None
    devedor: str | None
    avalista: bool
    so_empresa: bool
    ano_divida: int
    sinais: tuple[Sinal, ...]
    ultima_data: date
    ultimo_tipo: str
    n_publicacoes: int
    # True when the newest settlement news in the case is an approved deal,
    # with no later "acordo descumprido". ``pipeline`` drops these cases.
    acordo_vigente: bool = False
    eventos: tuple[EventoScore, ...] = ()
    devedores: tuple[Parte, ...] = ()
    resumo_imovel: ResumoImovel = ResumoImovel()
    pendencias: tuple[str, ...] = ()
    acordo_evidencias: tuple[EventoScore, ...] = ()
    alertas: tuple[AlertaCaso, ...] = ()


@dataclass(frozen=True)
class Pontuacao:
    acordo_anterior: int
    imovel: int
    transito: int
    desgaste: int
    veiculo: int
    credor: int
    descontos: int
    total: int
    espolio: int = 0
    codevedor: int = 0
    versao: str = VERSAO_SCORE


@dataclass(frozen=True)
class CasoPontuado:
    caso: Caso
    pontos: Pontuacao


@dataclass
class ResumoRodada:
    inicio: date
    fim: date
    cadernos: list[CadernoInfo]
    dias_sem_caderno: list[date]
    publicacoes_lidas: int
    publicacoes_cobranca: int
    processos: int
    processos_so_empresa: int
    processos_banco: int
    processos_recentes: int
    dias_historico: int
    casos_na_planilha: int
    gerado_em: datetime
    processos_acordo: int = 0
    versao_score: str = VERSAO_SCORE
    cobertura_historica: str = "Somente publicações lidas; não é pesquisa integral de cinco anos."
    cobertura_alertas: str = "Somente fontes lidas; sem informação não significa ausência."
