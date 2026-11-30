from pathlib import Path
import json

from openpyxl import load_workbook
import pytest

from guicredito.localizacoes.relatorio_lote import exportar_lote
from guicredito.localizacoes.selecao import selecionar_top


def test_relatorio_inclui_todos_sem_documentos_e_escapa_texto(ranking, tmp_path):
    sel = selecionar_top(ranking())
    e = {"casos": {}, "portal_interrompido": "captcha", "pendencias": ["<script>teste</script>"]}
    html = exportar_lote(sel, e, tmp_path / "relatorios")
    wb = load_workbook(html.parent / "top30_localizacoes.xlsx")
    assert wb["Top 30"].max_row == 31
    assert "&lt;script&gt;" in html.read_text()
    assert "<script>" not in html.read_text()
    assert "captcha" in html.read_text()


def test_falha_exportando_nao_substitui_relatorio_anterior(ranking, tmp_path, monkeypatch):
    sel = selecionar_top(ranking(n=1))
    pasta = tmp_path / "relatorios"
    anterior = exportar_lote(sel, {"casos": {}}, pasta)
    bruto = anterior.read_bytes()
    from openpyxl import Workbook
    def falha(*a, **k):
        raise OSError("falha simulada")
    monkeypatch.setattr(Workbook, "save", falha)
    with pytest.raises(OSError):
        exportar_lote(sel, {"casos": {}, "pendencias": ["nova"]}, pasta)
    assert anterior.read_bytes() == bruto
