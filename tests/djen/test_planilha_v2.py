from openpyxl import load_workbook

from guicredito.djen.modelos import CasoPontuado
from guicredito.djen.planilha import escrever_planilha
from guicredito.djen.pontuacao import pontuar
from guicredito.aprofundamento.fluxo import selecionar
from tests.djen.test_planilha import rodada
from tests.djen.test_score_v2 import candidato


def test_planilha_expoe_fase_pontos_e_mantem_selecao(tmp_path):
    c = candidato("Juntado o laudo de avaliação do imóvel.")
    caminho = tmp_path / "v2.xlsx"
    escrever_planilha(caminho, [CasoPontuado(c, pontuar(c))], {}, rodada())
    wb = load_workbook(caminho)
    cab = [c.value for c in wb["Casos"][1]]
    row = dict(zip(cab, next(wb["Casos"].iter_rows(min_row=2, values_only=True))))
    assert row["Pontos"] == 0
    assert row["Fase do imóvel"] == "avaliacao"
    assert row["Pontos de imóvel"] == 0
    assert row["Descontos"] == -20
    assert "avalia" in row["Alertas"]
    assert "avalia" not in (row["Sinais de patrimônio"] or "")
    assert "avalia" in row["Trecho principal"]
    assert row["Versão do score"] == "reuniao-2026-11-29-v2"
    assert wb["Casos"]["B2"].fill.patternType is None
    selecao = selecionar(caminho, [1])
    assert selecao["casos"][0]["numero_processo"] == c.numero_processo
    assert selecao["casos"][0]["pontuacao_original"] == 0


def test_novo_score_alto_nao_recebe_cor_de_qualidade(tmp_path):
    c = candidato("Traga a matrícula do imóvel aos autos.")
    from dataclasses import replace
    p = replace(pontuar(c), total=80)
    caminho = tmp_path / "alto.xlsx"
    escrever_planilha(caminho, [CasoPontuado(c, p)], {}, rodada())
    wb = load_workbook(caminho)
    assert wb["Casos"]["B2"].fill.patternType is None
    texto = str(list(wb["Como ler"].values))
    assert "98" in texto
    assert "não é probabilidade" in texto
