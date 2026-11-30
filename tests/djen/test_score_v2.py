from dataclasses import replace

import pytest

from guicredito.djen.casos import montar_casos, resumir
from guicredito.djen.modelos import Bloco, Destinatario, Sinal
from guicredito.djen.pontuacao import pontuar
from tests.djen.test_eventos import publicacao


def candidato(texto, devedores=("JOÃO EXEMPLO DA SILVA",)):
    pub = replace(publicacao(texto), destinatarios=(Destinatario("LOJA CREDORA LTDA", "A"),
                  *(Destinatario(n, "P") for n in devedores)))
    return montar_casos([resumir(pub)])[0]


@pytest.mark.parametrize("texto,total,imovel,desconto", [
    ("Traga a matrícula do imóvel aos autos.", 40, 25, 0),
    ("Lavre-se o termo de penhora do imóvel matrícula 12.", 40, 25, 0),
    ("Defiro a penhora do imóvel.", 35, 20, 0),
    ("Juntado o laudo de avaliação do imóvel.", 0, 0, -20),
    ("O leilão do imóvel restou deserto.", 0, 0, -30),
    ("Defiro a penhora on-line.", 15, 0, 0),
    ("Alega a executada tratar-se de bem de família.", 15, 0, 0),
    ("A pesquisa via SISBAJUD restou infrutífera. Não houve acordo. Remetam-se ao arquivo provisório.", 15, 0, 0),
])
def test_score_por_fase_sem_bonus_legados(texto, total, imovel, desconto):
    p = pontuar(candidato(texto))
    assert (p.total, p.imovel, p.descontos, p.desgaste) == (total, imovel, desconto, 0)


def test_espolio_codevedor_e_pj():
    p = pontuar(candidato("Intime-se.", ("ESPÓLIO DE JOÃO EXEMPLO", "LOJA EXEMPLO LTDA")))
    assert (p.espolio, p.codevedor, p.total) == (5, 5, 25)
    p = pontuar(candidato("Intime-se.", ("LOJA EXEMPLO LTDA",)))
    assert (p.total, p.descontos, p.codevedor) == (15, 0, 0)


def test_com_acordo_ordena_fases_e_nao_duplica_desconto():
    resultados = []
    for texto in ["Traga a matrícula do imóvel aos autos.",
                  "Juntado o laudo de avaliação do imóvel.",
                  "Juntado o laudo de avaliação do imóvel. O leilão do imóvel restou deserto."]:
        c = candidato(texto)
        c = replace(c, sinais=c.sinais + (Sinal("acordo_outro_processo", Bloco.ACORDO, 40, "acordo", "evidência"),))
        resultados.append(pontuar(c).total)
    assert resultados == [80, 35, 25]


def test_maximo_98_e_sem_acumular_acordos():
    c = candidato("Traga a matrícula do imóvel aos autos. A sentença transitou em julgado. Restrição via RENAJUD sobre o veículo.",
                  ("ESPÓLIO DE JOÃO EXEMPLO", "LOJA EXEMPLO LTDA"))
    c = replace(c, sinais=c.sinais + (Sinal("acordo_outro_processo", Bloco.ACORDO, 40, "acordo", "evidência"),))
    assert pontuar(c).total == 98
    c = replace(c, sinais=c.sinais + (Sinal("acordo_outro_processo", Bloco.ACORDO, 20, "acordo", "outra evidência"),))
    assert pontuar(c).total == 98
