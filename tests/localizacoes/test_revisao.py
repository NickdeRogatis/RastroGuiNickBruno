from dataclasses import replace

import pytest

from guicredito.localizacoes.modelos import DocumentoLocal, OcorrenciaLocal, RevisaoLocal
from guicredito.localizacoes.revisao import registrar_revisoes, revisoes_ativas


def dados():
    doc = DocumentoLocal("doc", "caso", "inicial", "texto", "doc.txt", "a" * 64)
    o = OcorrenciaLocal("o1", "caso", "p1", "endereco_parte", "citacao", "Rua Fictícia", "doc", "trecho")
    r = RevisaoLocal("o1", "atribuicao_confirmada", "Conferi a transcrição e o sujeito.", "2026-11-29T12:00:00+00:00", doc.sha256)
    return doc, o, r


def test_revisao_confirma_apenas_atribuicao_e_retomada_deduplica():
    doc, o, r = dados()
    historico = registrar_revisoes((), (r,), (o,), (doc,))
    assert registrar_revisoes(historico, (r,), (o,), (doc,)) == (r,)
    assert revisoes_ativas(historico, (o,), (doc,)) == {"o1": r}


def test_alterar_fonte_invalida_aplicacao_silenciosa_sem_apagar_historico():
    doc, o, r = dados()
    alterado = replace(doc, sha256="b" * 64)
    assert revisoes_ativas((r,), (o,), (alterado,)) == {}
    with pytest.raises(ValueError, match="fonte"):
        registrar_revisoes((), (r,), (o,), (alterado,))


@pytest.mark.parametrize("mudanca", [{"ocorrencia_id": "desconhecida"}, {"ocorrencia_id": []}, {"decisao": []}, {"decisao": "residencia_atual_confirmada"}, {"motivo": ""}, {"revisado_em": "ontem"}, {"revisado_em": "2026-11-29T12:00:00"}])
def test_revisao_invalida_nao_e_aceita(mudanca):
    doc, o, r = dados()
    with pytest.raises(ValueError):
        registrar_revisoes((), (replace(r, **mudanca),), (o,), (doc,))


def test_ultima_revisao_por_data_nao_por_ordem_do_json():
    doc, o, r = dados()
    posterior = replace(r, decisao="atribuicao_incorreta", revisado_em="2026-11-29T14:00:00+00:00")
    assert revisoes_ativas((posterior, r), (o,), (doc,))["o1"].decisao == "atribuicao_incorreta"
