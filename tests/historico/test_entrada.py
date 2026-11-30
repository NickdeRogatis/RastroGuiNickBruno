import pytest
from openpyxl import Workbook

from guicredito.historico.entrada import ler_devedores
from tests.historico.conftest import cnj


def planilha(tmp_path, linhas, cabecalho=("#", "Pontos", "Processo", "Comarca", "Devedor")):
    wb = Workbook()
    ws = wb.active
    ws.title = "Casos"
    ws.append(cabecalho)
    for pos, devedor in linhas:
        ws.append((pos, 80 - pos, cnj(pos), "São Paulo", devedor)[: len(cabecalho)])
    caminho = tmp_path / "casos.xlsx"
    wb.save(caminho)
    return caminho


def test_pega_so_as_primeiras_posicoes(tmp_path):
    p = planilha(tmp_path, [(1, "JOÃO EXEMPLO DA SILVA"), (2, "MARIA EXEMPLO SOUZA"), (3, "PEDRO EXEMPLO LIMA")])
    devedores = ler_devedores(p, 2)
    assert [d.nome for d in devedores] == ["JOÃO EXEMPLO DA SILVA", "MARIA EXEMPLO SOUZA"]
    assert devedores[0].casos[0].processo == cnj(1)
    assert devedores[0].casos[0].pontos == 79


def test_tira_sufixo_avalista(tmp_path):
    p = planilha(tmp_path, [(1, "JOÃO EXEMPLO DA SILVA [avalista/sócio]")])
    assert ler_devedores(p, 30)[0].nome == "JOÃO EXEMPLO DA SILVA"


def test_pula_nao_identificado_e_nome_curto(tmp_path):
    p = planilha(tmp_path, [(1, "não identificado"), (2, "JOSÉ SILVA"), (3, None)])
    assert ler_devedores(p, 30) == []


def test_mesmo_devedor_em_dois_casos_vira_uma_pessoa(tmp_path):
    p = planilha(tmp_path, [(1, "João Exemplo da Silva"), (2, "MARIA EXEMPLO SOUZA"), (3, "JOAO EXEMPLO DA SILVA")])
    devedores = ler_devedores(p, 30)
    assert len(devedores) == 2
    assert devedores[0].chave == "joao exemplo da silva"
    assert [c.posicao for c in devedores[0].casos] == [1, 3]


def test_planilha_sem_colunas_da_erro(tmp_path):
    p = planilha(tmp_path, [(1, "x")], cabecalho=("#", "Pontos", "Processo"))
    with pytest.raises(ValueError):
        ler_devedores(p, 30)


def test_varios_devedores_na_mesma_celula_viram_pessoas(tmp_path):
    p = planilha(tmp_path, [(1, "JOÃO EXEMPLO DA SILVA; MARIA EXEMPLO SOUZA; JOSÉ SILVA"), (2, "MARIA EXEMPLO SOUZA")])
    devedores = ler_devedores(p, 30)
    assert [d.nome for d in devedores] == ["JOÃO EXEMPLO DA SILVA", "MARIA EXEMPLO SOUZA"]
    assert [c.posicao for c in devedores[1].casos] == [1, 2]


def test_posicoes_explicitas_preservam_numeracao_e_excluem_demais_casos(tmp_path):
    p = planilha(tmp_path, [(i, "JOÃO EXEMPLO DA SILVA") for i in range(1, 17)])
    ds = ler_devedores(p, posicoes=list(range(6, 16)))
    assert [c.posicao for c in ds[0].casos] == [6, 7, 8, 9, 10, 11, 12, 13, 14, 15]


def test_posicao_inexistente_nao_vira_lote_incompleto(tmp_path):
    p = planilha(tmp_path, [(6, "JOÃO EXEMPLO DA SILVA")])
    with pytest.raises(ValueError, match="7"):
        ler_devedores(p, posicoes=[6, 7])
