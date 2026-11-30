from datetime import date

import pytest

from guicredito.djen.casos import resumir
from guicredito.djen.modelos import Publicacao


def publicacao(texto, dia=date(2026, 11, 6), numero="10034641820228260269"):
    return Publicacao(1, dia, "Intimação", "1ª Vara", numero,
                      "CUMPRIMENTO DE SENTENÇA", texto, "https://exemplo/ato", ())


def eventos(texto, **kw):
    return resumir(publicacao(texto, **kw)).eventos


@pytest.mark.parametrize("texto,chave", [
    ("Traga a matrícula do imóvel do executado aos autos.", "imovel_identificado"),
    ("Lavre-se o termo de penhora do imóvel de matrícula nº 12.345.", "imovel_penhorado"),
    ("Juntado o laudo de avaliação do imóvel.", "avaliacao_realizada"),
    ("Não havendo impugnação, homologa a avaliação do imóvel.", "avaliacao_homologacao_pendente"),
    ("Designo leilão do imóvel para dezembro.", "leilao_designado"),
    ("O leilão do imóvel restou deserto.", "leilao_deserto"),
    ("Cancelo o leilão do imóvel.", "leilao_cancelado"),
])
def test_evento_preserva_evidencia(texto, chave):
    achados = [e for e in eventos(texto) if e.chave == chave]
    assert len(achados) == 1
    assert achados[0].processo == "10034641820228260269"
    assert achados[0].data_publicacao == date(2026, 11, 6)
    assert achados[0].fonte == "https://exemplo/ato"
    assert achados[0].trecho == texto


@pytest.mark.parametrize("texto", [
    "O executado requer avaliação do imóvel.",
    "Não houve avaliação do imóvel.",
    "Se houver imóvel, traga a matrícula aos autos.",
    "O leilão do veículo restou deserto.",
    "No outro processo, o imóvel foi avaliado.",
    "[Penhora de imóvel] Se houver requerimento de penhora de imóvel, intime-se.",
    "Indefiro a penhora do imóvel.",
])
def test_hipotese_negacao_terceiro_nao_cria_fase(texto):
    assert not [e for e in eventos(texto) if e.contexto == "imovel"]


def test_acordo_retrospectivo_nao_recebe_data_da_publicacao():
    e = next(e for e in eventos("O acordo já homologado deve ser cumprido.") if e.chave == "acordo_homologado")
    assert e.data_evento is None
    e = next(e for e in eventos("Acordo homologado em 01/03/2018.") if e.chave == "acordo_homologado")
    assert e.data_evento == date(2018, 3, 1)
    e = next(e for e in eventos("Homologo o acordo.") if e.chave == "acordo_homologado")
    assert e.data_evento == date(2026, 11, 6)
    assert e.data_aproximada


def test_cartorios_distintos_nao_identificam_mesmo_imovel():
    a = eventos("Penhora do imóvel matrícula nº 123 do 1º cartório de registro de imóveis.")
    b = eventos("Penhora do imóvel matrícula nº 123 do 2º cartório de registro de imóveis.")
    assert a[0].imovel_id != b[0].imovel_id
