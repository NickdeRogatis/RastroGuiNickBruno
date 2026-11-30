from dataclasses import replace

from guicredito.localizacoes.consolidacao import consolidar
from guicredito.localizacoes.modelos import EntidadeLocal, OcorrenciaLocal


def ocorrencia(**campos):
    valores = dict(id="o1", processo="caso", entidade_id="p1", categoria="endereco_parte", finalidade="citacao", endereco_original="Rua Fictícia, 1", documento_id="doc1", trecho="Diligência", data_evento="2022-03-15", resultado_diligencia="mudou-se")
    return OcorrenciaLocal(**(valores | campos))


def test_preserva_fontes_distintas_e_deduplica_mesma_ocorrencia():
    a = ocorrencia()
    b = replace(a, id="o2", documento_id="doc2", data_evento=None)
    resumo, = consolidar((a, a, b))
    assert resumo.ocorrencia_ids == ("o1", "o2")
    assert resumo.situacao == "informado_no_documento"


def test_divergencia_nao_elege_atual_nem_descarta_diligencia_antiga():
    a = ocorrencia()
    b = ocorrencia(id="o2", endereco_original="Rua Outra Fictícia, 2", data_evento=None, resultado_diligencia="positiva")
    resumo, = consolidar((a, b))
    assert resumo.situacao == "divergente"
    assert resumo.ocorrencia_ids == ("o1", "o2")
    assert any("residência atual" in p for p in resumo.pendencias)
    assert b.data_evento is None


def test_sem_atribuicao_e_sem_informacao_aparecem():
    entidade = EntidadeLocal("sem", "caso", "devedor_pf", "Pessoa Sem Informação")
    resumos = consolidar((ocorrencia(entidade_id=None, categoria="sem_atribuicao"),), (entidade,))
    assert {r.situacao for r in resumos} == {"sem_atribuicao", "nao_informado"}


def test_cabecalho_tribunal_e_comarca_compativeis_nao_sao_divergentes():
    a = ocorrencia(categoria="local_processo", endereco_original="Tribunal de Justiça de São Paulo", municipio=None)
    b = ocorrencia(id="o2", categoria="local_processo", endereco_original="Comarca de São Paulo/SP", municipio="São Paulo", uf="SP")
    c = replace(b, id="o3", uf=None)
    resumo, = consolidar((a, b, c))
    assert resumo.situacao == "informado_no_documento"
    assert resumo.ocorrencia_ids == ("o1", "o2", "o3")
