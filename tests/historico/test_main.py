import pytest

from guicredito.historico.__main__ import main
from guicredito.historico.busca import url_busca
from guicredito.historico.cache import ClienteGravador
from guicredito.historico.fluxo import rodar
from guicredito.historico.modelos import CasoDjen, Devedor
from tests.historico.conftest import linha_html, lista_html, processo_html, cnj
from guicredito.aprofundamento.cnj import url_consulta


class Fixo:
    def __init__(self, r):
        self.r = r

    def get(self, url):
        return self.r[url]


def test_main_reprocessar(tmp_path, capsys):
    d = Devedor("JOÃO EXEMPLO DA SILVA", "joao exemplo da silva", (CasoDjen(1, 60, cnj(1)),))
    respostas = {url_busca(d.nome): lista_html([linha_html(1, d.nome)]), url_consulta(cnj(1)): processo_html(1)}
    rodar([d], ClienteGravador(Fixo(respostas), tmp_path), tmp_path)
    (tmp_path / "pessoas.xlsx").unlink()
    assert main(["reprocessar", "--saida", str(tmp_path)]) == 0
    assert (tmp_path / "pessoas.xlsx").exists()
    assert "Pessoas: 1 · consultadas: 1" in capsys.readouterr().out


def test_main_rejeita_top_zero(tmp_path):
    with pytest.raises(SystemExit):
        main(["consultar", "--planilha", str(tmp_path / "x.xlsx"), "--top", "0"])
