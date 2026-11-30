from guicredito.dg_mais_de_600_mil.estado import _serializar_caso_pontuado, _desserializar_caso_pontuado
from guicredito.djen.modelos import CasoPontuado
from guicredito.djen.pontuacao import pontuar
from tests.djen.test_score_v2 import candidato


def test_cache_preserva_composicao_fase_e_componentes_v2():
    c = candidato("Juntado o laudo de avaliação do imóvel.",
                  ("ESPÓLIO DE JOÃO EXEMPLO", "LOJA EXEMPLO LTDA"))
    item = CasoPontuado(c, pontuar(c))
    resultado = _desserializar_caso_pontuado(_serializar_caso_pontuado(item))
    assert resultado == item


def test_modo_financeiro_preserva_planilha_legada_ao_migrar(tmp_path, item, fazer_zip):
    from datetime import date, datetime
    from openpyxl import Workbook, load_workbook
    from tests.dg_mais_de_600_mil.test_aceite_e_isolamento import _cliente_djen, _pub_elegivel, cnj
    from guicredito.dg_mais_de_600_mil.pipeline import rodar_mais_de_600_mil
    pasta = tmp_path / "filtro"
    pasta.mkdir()
    antiga = pasta / "casos_djen_2026-11-06_a_2026-11-06.xlsx"
    wb = Workbook()
    wb.active.title = "Casos"
    wb.active.append(["#", "Pontos", "Processo", "Revisão manual"])
    wb.save(antiga)
    original = antiga.read_bytes()
    cliente = _cliente_djen(tmp_path, fazer_zip, {date(2026, 11, 6): [_pub_elegivel(item, 1, cnj(1))]})
    caminho, _ = rodar_mais_de_600_mil(date(2026, 11, 6), date(2026, 11, 6),
        pasta_dados=tmp_path / "dados", pasta_aprofundamento=tmp_path / "capas", pasta_filtro=pasta,
        cliente_djen=cliente, somente_capas_locais=True, agora=datetime(2026, 11, 29))
    assert caminho != antiga
    assert antiga.read_bytes() == original
    assert "Versão do score" in [c.value for c in load_workbook(caminho)["Casos"][1]]
