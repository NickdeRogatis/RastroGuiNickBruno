import json

import pytest
from openpyxl import Workbook


def cnj(sequencial=1):
    base = f"{sequencial:07d}20228260100"
    digito = 98 - int(base + "00") % 97
    return f"{base[:7]}{digito:02d}{base[7:]}"


def pagina(numero=None, extra=""):
    return f'''<span id="numeroProcesso">{numero or cnj()}</span>
    <span id="foroProcesso">Comarca de São Paulo/SP</span>
    <div id="classeProcesso">Execução</div>
    <table id="tableTodasPartes"><tr><td>Executado</td><td>Pessoa Fictícia</td></tr></table>
    <table id="tabelaTodasMovimentacoes"><tr><td>15/11/2026</td><td>Imóvel: matrícula 123, 1º CRI Fictício, situado na Rua Fictícia, 1, Santos/SP.</td></tr></table>{extra}'''


class ClientePublicoFalso:
    def __init__(self, respostas=(), documentos=None):
        self.respostas = iter(respostas)
        self.documentos = documentos or {}
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        resposta = next(self.respostas)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    def iniciar(self):
        return "<html>Consulta pública</html>"

    def get_bytes(self, url):
        self.urls.append(url)
        return self.documentos[url], "application/pdf", url


@pytest.fixture
def ranking(tmp_path):
    def criar(n=35, linhas=None):
        wb = Workbook()
        ws = wb.active
        ws.title = "Casos"
        ws.append(["#", "Pontos", "Processo", "Versão do score", "Devedor"])
        for linha in linhas if linhas is not None else [[i, 100 - i, cnj(i), "v2", "Pessoa Fictícia"] for i in range(n, 0, -1)]:
            ws.append(linha)
        arquivo = tmp_path / "ranking.xlsx"
        wb.save(arquivo)
        return arquivo
    return criar


@pytest.fixture
def entrada(tmp_path):
    def criar(texto=None, **doc):
        numero = cnj()
        (tmp_path / "inicial.txt").write_text(
            texto if texto is not None else f"Processo: {numero}\nExecutado: Pessoa Fictícia.",
            encoding="utf-8",
        )
        manifesto = {
            "lote_id": "teste-ficticio",
            "entidades": [{"id": "parte1", "processo": numero, "tipo": "devedor_pf", "nome": "Pessoa Fictícia"}],
            "documentos": [{"id": "inicial", "processo": numero, "tipo": "peticao_inicial", "caminho": "inicial.txt", **doc}],
        }
        caminho = tmp_path / "entrada.json"
        caminho.write_text(json.dumps(manifesto, ensure_ascii=False), encoding="utf-8")
        return caminho
    return criar
