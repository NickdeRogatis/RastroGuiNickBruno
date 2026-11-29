import pytest

from guicredito.historico.marcas import marcar


def movs(*textos):
    return [["01/11/2026", "", t] for t in textos]


@pytest.mark.parametrize("texto", [
    "Homologo o acordo celebrado entre as partes",
    "Homologada a Transação",
    "Sentença - Homologação de Acordo",
    "Fica homologado o acordo de fls. 120",
])
def test_acordo_homologado_marca(texto):
    assert "acordo" in marcar("Em andamento", movs(texto))[0]


@pytest.mark.parametrize("texto", [
    "Petição de acordo",
    "Juntada de petição - pedido de homologação de acordo",
    "Pedido de Penhora",
    "Requerimento de penhora on-line",
])
def test_peticao_nao_marca(texto):
    marcas = marcar("Em andamento", movs(texto))[0]
    assert "acordo" not in marcas and "penhora" not in marcas


@pytest.mark.parametrize("texto", [
    "Extinta a execução pelo pagamento",
    "Execução extinta - satisfação da obrigação (art. 924, II)",
])
def test_pagamento(texto):
    assert "pagamento" in marcar("Extinto", movs(texto))[0]


@pytest.mark.parametrize("texto", [
    "Não foram encontrados bens penhoráveis",
    "Suspensão - art. 921, III",
    "Sisbajud - resultado negativo",
])
def test_sem_bens(texto):
    assert "sem_bens" in marcar("Suspenso", movs(texto))[0]


def test_penhora():
    assert "penhora" in marcar("Em andamento", movs("Auto de penhora lavrado"))[0]


def test_situacao():
    assert "arquivado" in marcar("Arquivado", [])[0]
    assert "arquivado" in marcar("Em andamento", movs("Arquivado Definitivamente"))[0]
    assert marcar("Extinto", [])[0] == ("extinto",)
    extinto_pago = marcar("Extinto", movs("Extinta a execução pelo pagamento"))[0]
    assert "pagamento" in extinto_pago and "extinto" not in extinto_pago
    assert marcar("Em andamento", movs("Decisão"))[0] == ("ativo",)
    assert marcar(None, [])[0] == ("ativo",)
    assert "ativo" not in marcar(None, movs("Arquivado Provisoriamente"))[0]


def test_trecho_guarda_texto_original():
    marcas, trechos = marcar("Em andamento", movs("Decisão", "Homologação de Transação entre as partes"))
    assert marcas == ("acordo", "ativo")
    assert trechos == ("Homologação de Transação entre as partes",)


def test_extinto_pelas_movimentacoes():
    # e-SAJ shows no status tag for many cases; the movements still say it
    assert marcar(None, movs("Extinto o processo por abandono"))[0] == ("extinto",)
    assert "extinto" not in marcar(None, movs("Extinta a execução pelo pagamento"))[0]
