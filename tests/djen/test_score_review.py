from dataclasses import replace
from datetime import date

import pytest

from guicredito.djen.casos import montar_casos, resumir
from guicredito.djen.modelos import Destinatario
from guicredito.djen.pontuacao import pontuar
from tests.djen.test_eventos import eventos, publicacao
from tests.djen.test_fases import fase
from tests.djen.test_acordos import caso, pontos, A, B, NOME, vinculo


@pytest.mark.parametrize("texto", [
    "No processo nº 0999999-00.2017.8.26.0001, o leilão do imóvel restou deserto.",
    "No leilão da caminhonete a praça restou deserta, permanecendo o imóvel em garantia.",
    "Intime-se o perito para elaborar o laudo de avaliação do imóvel.",
    "O laudo de avaliação do imóvel será apresentado pelo perito.",
])
def test_revisao_fatos_alheios_ou_futuros_nao_criam_fase(texto):
    assert not [e for e in eventos(texto) if e.contexto == "imovel"]


def test_levantamento_generico_remove_bonus_de_matricula_sem_cartorio():
    r = fase((1, "Defiro a penhora do imóvel matrícula 10."),
             (2, "Fica levantada a penhora sobre o imóvel."))
    assert r.bonus == 0


def test_mencao_retrospectiva_nao_ressuscita_penhora():
    r = fase((1, "Fica levantada a penhora sobre o imóvel matrícula 10."),
             (2, "Consta penhora do imóvel matrícula 10 em certidão de 2018."))
    assert r.bonus == 0


def test_citacao_da_homologacao_antiga_nao_recebe_data_recente():
    assert pontos(caso(A, 'Como já decidido em 2018: “homologo o acordo”'))[0] == 0


def test_republicacao_nao_reabre_acordo_descumprido():
    pubs = [publicacao(t, date(2026, 11, d)) for d, t in [
        (1, "Homologo o acordo."), (2, "Descumprido o acordo, prossiga-se."),
        (3, "Acordo homologado em 01/02/2018.")]]
    c = montar_casos(map(resumir, pubs))[0]
    assert not c.acordo_vigente


def test_avaliacao_futura_nao_e_imovel_do_acordo():
    assert pontos(caso(A, "Homologo o acordo com o credor, ficando para decisão posterior a avaliação do imóvel."))[0] == 20


def test_acordo_exclusivo_nao_se_transfere_para_outro_devedor():
    pub = replace(publicacao("Homologo o acordo exclusivamente com MARIA EXEMPLO DA SILVA.", numero=A),
                  destinatarios=(Destinatario(NOME, "P"), Destinatario("MARIA EXEMPLO DA SILVA", "P")))
    c = montar_casos([resumir(pub)])[0]
    assert not c.acordo_vigente  # Ainda existe o crédito contra o outro devedor.
    assert pontos(c)[0] == 0


def test_representada_pela_inventariante_nao_duplica_espolio():
    pub = replace(publicacao("EXECUTADO: ESPÓLIO DE JOÃO EXEMPLO, representado pela inventariante MARIA EXEMPLO ADVOGADO: ADV EXEMPLO"),
                  destinatarios=(Destinatario("ESPÓLIO DE JOÃO EXEMPLO", "P"),))
    c = montar_casos([resumir(pub)])[0]
    assert pontuar(c).codevedor == 0
    assert len(c.devedores) == 1


def test_documento_adquirido_depois_enriquece_parte_existente():
    antigo = replace(publicacao("Intime-se.", date(2026, 11, 1), B), destinatarios=(Destinatario(NOME, "P"),))
    novo = replace(publicacao(f"EXECUTADO: {NOME} CPF: 123.456.789-01 ADVOGADO: EXEMPLO", date(2026, 11, 2), B),
                   destinatarios=(Destinatario(NOME, "P"),))
    c = montar_casos(map(resumir, [antigo, novo]))[0]
    assert c.devedores[0].documento == "12345678901"


def test_evidencia_positiva_do_imovel_sobrevivente_e_negativa_da_fase():
    r = fase((1, "Defiro a penhora do imóvel matrícula 10 do 1º cartório."),
             (1, "Defiro a penhora do imóvel matrícula 20 do 1º cartório."),
             (2, "Fica levantada a penhora do imóvel matrícula 10 do 1º cartório."))
    assert r.bonus == 25
    assert all("matrícula 20" in e.trecho for e in r.evidencias_pontuadas)
    r = fase((1, "Juntado o laudo de avaliação do imóvel."),
             (2, "Traga a matrícula do imóvel aos autos."))
    assert r.evidencias_pontuadas[0].chave == "avaliacao_realizada"
