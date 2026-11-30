from datetime import date

import pytest

from guicredito.djen.casos import montar_casos, resumir
from tests.djen.test_eventos import publicacao


def fase(*textos):
    return montar_casos([resumir(publicacao(t, date(2026, 11, d))) for d, t in textos])[0].resumo_imovel


@pytest.mark.parametrize("texto,bonus,desconto", [
    ("Traga a matrícula do imóvel aos autos.", 25, 0),
    ("Defiro a penhora do imóvel.", 20, 0),
    ("Juntado o laudo de avaliação do imóvel.", 0, -20),
    ("O leilão do imóvel restou deserto.", 0, -30),
])
def test_fase_atual_define_pontos(texto, bonus, desconto):
    r = fase((1, texto))
    assert (r.bonus, r.desconto) == (bonus, desconto)
    assert r.evidencias


def test_mencao_posterior_nao_reverte_avaliacao():
    r = fase((3, "Traga a matrícula do imóvel aos autos."),
             (2, "Juntado o laudo de avaliação do imóvel."),
             (1, "Defiro a penhora do imóvel."))
    assert (r.bonus, r.desconto) == (0, -20)


def test_cancelar_leilao_preserva_avaliacao():
    r = fase((1, "Juntado o laudo de avaliação do imóvel."),
             (2, "Designo leilão do imóvel."), (3, "Cancelo o leilão do imóvel."))
    assert (r.fase, r.bonus, r.desconto) == ("avaliacao", 0, -20)


def test_levantamento_sem_nova_penhora_nao_ressuscita_bonus():
    r = fase((1, "Defiro a penhora do imóvel."),
             (2, "Fica levantada a penhora sobre o imóvel."),
             (3, "Traga a matrícula do imóvel aos autos."))
    assert r.bonus == 0
    r = fase((1, "Fica levantada a penhora sobre o imóvel."),
             (2, "Defiro a nova penhora do imóvel."))
    assert r.bonus == 20


def test_dois_imoveis_levantamento_so_afeta_identificado():
    r = fase((1, "Penhora do imóvel matrícula 10 do 1º cartório."),
             (1, "Penhora do imóvel matrícula 20 do 1º cartório."),
             (2, "Fica levantada a penhora sobre o imóvel matrícula 10 do 1º cartório."))
    assert r.bonus == 25


def test_fase_tardia_nao_e_compensada_por_outro_imovel():
    r = fase((1, "Penhora do imóvel matrícula 10 do 1º cartório."),
             (2, "O leilão do imóvel matrícula 20 do 1º cartório restou deserto."))
    assert (r.bonus, r.desconto) == (0, -30)
    assert r.pendencias


def test_conflito_no_mesmo_dia_independe_ordem():
    a = (1, "Defiro a penhora do imóvel.")
    b = (1, "Fica levantada a penhora sobre o imóvel.")
    for r in (fase(a, b), fase(b, a)):
        assert r.fase == "incerto"
        assert r.bonus == 0
        assert r.pendencias


def test_matricula_sem_cartorio_nao_e_ligada_a_dois_cartorios():
    r = fase((1, "Penhora do imóvel matrícula 10 do 1º cartório."),
             (1, "Penhora do imóvel matrícula 10 do 2º cartório."),
             (2, "Fica levantada a penhora do imóvel matrícula 10."))
    assert r.bonus == 0
    assert r.pendencias
