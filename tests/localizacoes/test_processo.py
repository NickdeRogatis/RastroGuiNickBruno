from dataclasses import replace

import pytest

from guicredito.localizacoes.entrada import ler_manifesto
from guicredito.localizacoes.processo import extrair_local_processo


def test_local_processo_nao_absorve_endereco_da_parte(entrada):
    doc = ler_manifesto(entrada()).documentos[0]
    doc = replace(doc, texto="Comarca de São Paulo/SP\nExecutado: Pessoa Fictícia, residente na Rua Exemplo, 10, Campinas/SP")
    locais = extrair_local_processo(doc)
    assert len(locais) == 1
    assert (locais[0].categoria, locais[0].municipio, locais[0].uf) == ("local_processo", "São Paulo", "SP")
    assert locais[0].trecho == "Comarca de São Paulo/SP"


@pytest.mark.parametrize("rotulo", ["Foro Central Cível", "Regional II - Santo Amaro", "Comarca de São Paulo ou Campinas"])
def test_rotulo_ambiguo_preserva_fonte_sem_inventar_municipio(entrada, rotulo):
    doc = replace(ler_manifesto(entrada()).documentos[0], texto=f"Órgão: {rotulo}")
    local, = extrair_local_processo(doc)
    assert local.municipio is None
    assert local.endereco_original == f"Órgão: {rotulo}"


def test_sem_campos_explicitos_nao_gera_local(entrada):
    doc = replace(ler_manifesto(entrada()).documentos[0], texto="A parte reside em São Paulo/SP.")
    assert extrair_local_processo(doc) == ()
