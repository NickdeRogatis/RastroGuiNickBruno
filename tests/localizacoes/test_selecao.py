import pytest
from openpyxl import load_workbook

from guicredito.localizacoes.selecao import selecionar_top
from conftest import cnj


def test_top30_por_score_preserva_planilha(ranking):
    arquivo = ranking()
    antes = arquivo.read_bytes()
    sel = selecionar_top(arquivo)
    assert len(sel.casos) == 30
    assert [c.posicao_original for c in sel.casos] == list(range(1, 31))
    assert [c.score for c in sel.casos] == list(range(99, 69, -1))
    assert sel.casos[-1].cnj == cnj(30)
    assert sel.casos[0].versao_score == "v2"
    assert arquivo.read_bytes() == antes
    assert sel.id == selecionar_top(arquivo).id


def test_empate_mantem_posicao_original_e_menos_casos(ranking):
    sel = selecionar_top(ranking(linhas=[[2, 90, cnj(2), "v2"], [1, 90, cnj(), "v2"], [3, 100, cnj(3), "v2"]]))
    assert [c.posicao_original for c in sel.casos] == [3, 1, 2]
    assert [c.ordem_lote for c in sel.casos] == [1, 2, 3]


def test_duplicata_identica_aparece_uma_vez_com_observacao(ranking):
    linha = [1, 99, cnj(), "v2"]
    sel = selecionar_top(ranking(linhas=[linha, linha]))
    assert len(sel.casos) == 1
    assert sel.observacoes


@pytest.mark.parametrize("linhas", [
    [[1, None, cnj()]], [[1, "alto", cnj()]], [[1, "=1+2", cnj()]],
    [[True, 90, cnj()]], [[1, 90, "invalido"]],
    [[1, 90, cnj()], [1, 89, cnj(2)]], [[1, 90, cnj()], [2, 89, cnj()]],
])
def test_entrada_invalida_e_recusada_integralmente(ranking, linhas):
    with pytest.raises(ValueError):
        selecionar_top(ranking(linhas=linhas))


@pytest.mark.parametrize("top", [0, 31, True, 2.5])
def test_limite_de_um_a_trinta(ranking, top):
    with pytest.raises(ValueError):
        selecionar_top(ranking(), top)


def test_cabecalho_duplicado_rejeitado(ranking):
    arq = ranking()
    wb = load_workbook(arq)
    wb["Casos"].cell(1, 6, "Pontos")
    wb.save(arq)
    with pytest.raises(ValueError, match="colunas|cabeçalho"):
        selecionar_top(arq)
