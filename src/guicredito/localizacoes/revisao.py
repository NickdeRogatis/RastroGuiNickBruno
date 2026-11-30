"""Histórico de revisão documental, sem confirmação de residência atual."""

from datetime import datetime

from .modelos import DocumentoLocal, OcorrenciaLocal, RevisaoLocal

DECISOES = {"atribuicao_confirmada", "atribuicao_incorreta", "a_conferir"}


def _data(revisao: RevisaoLocal) -> datetime:
    try:
        data = datetime.fromisoformat(revisao.revisado_em)
        if data.tzinfo is None:
            raise ValueError
        return data
    except (TypeError, ValueError):
        raise ValueError("revisado_em deve ser data/hora ISO com fuso") from None


def revisoes_ativas(revisoes: tuple[RevisaoLocal, ...], ocorrencias: tuple[OcorrenciaLocal, ...], documentos: tuple[DocumentoLocal, ...]) -> dict[str, RevisaoLocal]:
    docs = {d.id: d for d in documentos}
    origens = {o.id: docs[o.documento_id].sha256 for o in ocorrencias}
    ativas = {}
    for r in sorted(revisoes, key=_data):
        if origens.get(r.ocorrencia_id) == r.sha256_documento:
            ativas[r.ocorrencia_id] = r
    return ativas


def registrar_revisoes(historico: tuple[RevisaoLocal, ...], novas: tuple[RevisaoLocal, ...], ocorrencias: tuple[OcorrenciaLocal, ...], documentos: tuple[DocumentoLocal, ...]) -> tuple[RevisaoLocal, ...]:
    docs = {d.id: d for d in documentos}
    origens = {o.id: docs[o.documento_id].sha256 for o in ocorrencias}
    resultado = list(historico)
    for r in novas:
        if not all(isinstance(v, str) for v in (r.ocorrencia_id, r.decisao, r.motivo, r.revisado_em, r.sha256_documento)):
            raise ValueError("Campos de revisão devem ser texto")
        if r.ocorrencia_id not in origens:
            raise ValueError("Ocorrência desconhecida; reprocessar e conferir os IDs atuais")
        if origens[r.ocorrencia_id] != r.sha256_documento:
            raise ValueError("Hash da fonte mudou; exige nova conferência documental")
        if r.decisao not in DECISOES or not isinstance(r.motivo, str) or not r.motivo.strip():
            raise ValueError("Revisão exige decisão documental válida e motivo")
        _data(r)
        if r not in resultado:
            resultado.append(r)
    return tuple(resultado)
