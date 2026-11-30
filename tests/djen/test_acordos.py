import json
from dataclasses import replace
from datetime import date

import pytest

from guicredito.djen.casos import marcar_acordos, montar_casos, resumir
from guicredito.djen.modelos import Destinatario, VinculoRevisado
from tests.djen.test_eventos import publicacao

A = "10000011820238260001"
B = "10000021820228260002"
NOME = "JOÃO EXEMPLO DA SILVA"
REF = date(2026, 11, 29)


def caso(numero, texto, dia=REF, nome=NOME):
    pub = replace(publicacao(texto, dia, numero), destinatarios=(Destinatario(nome, "P"),))
    return montar_casos([resumir(pub)])[0]


def vinculo(**kw):
    dados = dict(processo_alvo=B, processo_acordo=A, devedor_alvo=NOME,
                 devedor_acordo=NOME, evidencia="Identidade conferida nos autos", revisado_em=REF)
    return VinculoRevisado(**(dados | kw))


def pontos(a, b=None, vinculos=None, referencia=REF):
    b = b or caso(B, "Intime-se.")
    c = marcar_acordos([b], [a, b], data_referencia=referencia,
                      vinculos=(vinculo(),) if vinculos is None else vinculos)[0]
    return sum(s.pontos for s in c.sinais if s.chave == "acordo_outro_processo"), c


@pytest.mark.parametrize("dia,esperado", [
    (date(2021, 11, 29), 20), (date(2021, 11, 28), 0),
    (date(2026, 11, 30), 0),
])
def test_janela_inclusiva_cinco_anos(dia, esperado):
    assert pontos(caso(A, "Homologo o acordo.", dia))[0] == esperado


def test_republicacao_nao_renova_acordo():
    assert pontos(caso(A, "Acordo homologado em 01/03/2018."))[0] == 0
    assert pontos(caso(A, "Acordo já homologado."))[0] == 0


def test_limite_bissexto():
    ref = date(2024, 2, 29)
    vs = (vinculo(revisado_em=ref),)
    assert pontos(caso(A, "Homologo o acordo.", date(2019, 2, 28)), vinculos=vs, referencia=ref)[0] == 20
    assert pontos(caso(A, "Homologo o acordo.", date(2019, 2, 27)), vinculos=vs, referencia=ref)[0] == 0


def test_nome_igual_nao_confirma_identidade():
    p, c = pontos(caso(A, "Homologo o acordo."), vinculos=())
    assert p == 0
    assert any("identidade" in x.lower() for x in c.pendencias)


@pytest.mark.parametrize("texto,esperado", [
    ("Homologo o acordo.", 20),
    ("Homologo o acordo que prevê pagamento mediante transferência do imóvel matrícula 10.", 30),
    ("Homologo o acordo com penhora realizada do imóvel matrícula 10.", 40),
    ("Homologo o acordo. A penhora do imóvel consta de decisão anterior.", 20),
])
def test_niveis_exigem_relacao_com_acordo(texto, esperado):
    assert pontos(caso(A, texto))[0] == esperado


def test_descumprimento_posterior_impede_bonus_e_novo_acordo_reabre():
    pubs = [replace(publicacao(t, date(2026, 11, d), A), destinatarios=(Destinatario(NOME, "P"),))
            for d, t in [(1, "Homologo o acordo."), (2, "Descumprido o acordo, prossiga-se.")]]
    assert pontos(montar_casos(map(resumir, pubs))[0])[0] == 0
    pubs.append(replace(publicacao("Homologo o acordo.", date(2026, 11, 3), A), destinatarios=(Destinatario(NOME, "P"),)))
    assert pontos(montar_casos(map(resumir, pubs))[0])[0] == 20


def test_proprio_processo_e_vinculo_com_parte_inexistente_nao_pontuam():
    a = caso(A, "Homologo o acordo.")
    assert pontos(a, b=a, vinculos=())[0] == 0
    with pytest.raises(ValueError, match="parte"):
        pontos(a, vinculos=(vinculo(devedor_acordo="OUTRA PESSOA"),))


def test_marcar_duas_vezes_nao_duplica_bonus():
    a = caso(A, "Homologo o acordo.")
    _, c = pontos(a)
    assert pontos(a, b=c)[0] == 20


def test_arquivo_vinculos_valida_schema_e_cnj(tmp_path):
    from guicredito.djen.acordos import ler_vinculos
    p = tmp_path / "vinculos.json"
    dados = dict(processo_alvo=B, processo_acordo=A, devedor_alvo=NOME, devedor_acordo=NOME,
                 evidencia="Conferido", revisado_em="2026-11-29")
    p.write_text(json.dumps([dados]))
    assert ler_vinculos(p)[0].revisado_em == REF
    p.write_text(json.dumps([dados | {"processo_alvo": "123"}]))
    with pytest.raises(ValueError):
        ler_vinculos(p)
    p.write_text(json.dumps([dados | {"evidencia": ""}]))
    with pytest.raises(ValueError):
        ler_vinculos(p)
