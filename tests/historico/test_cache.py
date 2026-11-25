import pytest

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.historico.cache import ClienteArquivo, ClienteGravador

URL = "https://esaj.tjsp.jus.br/cpopg/search.do?x=1"


class Fixo:
    def __init__(self, resposta):
        self.resposta = resposta

    def get(self, url):
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta


def test_grava_e_reproduz(tmp_path):
    assert ClienteGravador(Fixo("<p>a</p>"), tmp_path).get(URL) == "<p>a</p>"
    assert ClienteArquivo(tmp_path).get(URL) == "<p>a</p>"
    assert URL in (tmp_path / "html" / "indice.jsonl").read_text(encoding="utf-8")


def test_falha_nao_grava(tmp_path):
    with pytest.raises(FalhaConsulta) as e:
        ClienteGravador(Fixo(FalhaConsulta("captcha", "x")), tmp_path).get(URL)
    assert e.value.status == "captcha"
    assert not list(tmp_path.rglob("*.html"))


def test_arquivo_ausente_vira_nao_baixado(tmp_path):
    with pytest.raises(FalhaConsulta) as e:
        ClienteArquivo(tmp_path).get(URL)
    assert e.value.status == "nao_baixado"
