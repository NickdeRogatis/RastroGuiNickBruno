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


def test_main_interrompe_e_retoma_na_pasta_padrao(tmp_path, monkeypatch, capsys):
    from openpyxl import Workbook
    import guicredito.historico.__main__ as cli

    monkeypatch.chdir(tmp_path)
    wb = Workbook()
    ws = wb.active
    ws.title = 'Casos'
    ws.append(['#', 'Pontos', 'Processo', 'Devedor'])
    ws.append([1, 60, cnj(1), 'JOÃO EXEMPLO DA SILVA'])
    ws.append([2, 55, cnj(2), 'MARIA EXEMPLO SOUZA'])
    wb.save(tmp_path / 'origem.xlsx')

    class Interrompido(Fixo):
        def get(self, url):
            if url == url_busca('MARIA EXEMPLO SOUZA'):
                raise KeyboardInterrupt
            return super().get(url)

    r = {url_busca('JOÃO EXEMPLO DA SILVA'): lista_html([linha_html(1, 'JOÃO EXEMPLO DA SILVA')]),
         url_consulta(cnj(1)): processo_html(1)}
    monkeypatch.setattr(cli, 'Cliente', lambda intervalo: Interrompido(r))
    args = ['consultar', '--planilha', str(tmp_path / 'origem.xlsx')]
    assert main(args) == 2
    pastas = list((tmp_path / 'saida/historico').iterdir())
    assert pastas == [tmp_path / 'saida/historico/origem_top30']
    assert 'Ctrl+C' in capsys.readouterr().out

    r2 = {url_busca('MARIA EXEMPLO SOUZA'): lista_html([linha_html(2, 'MARIA EXEMPLO SOUZA')]),
          url_consulta(cnj(2)): processo_html(2)}
    monkeypatch.setattr(cli, 'Cliente', lambda intervalo: Fixo(r2))
    assert main(args) == 0
    assert list((tmp_path / 'saida/historico').iterdir()) == pastas


def test_main_intervalo_seleciona_so_6_a_15(tmp_path, monkeypatch):
    import json
    import guicredito.historico.__main__ as cli
    from tests.historico.test_entrada import planilha
    from tests.historico.test_fluxo import abertos

    monkeypatch.chdir(tmp_path)
    nome = 'JOÃO EXEMPLO DA SILVA'
    origem = planilha(tmp_path, [(i, nome) for i in range(1, 17)])
    respostas = {url_busca(nome): lista_html([linha_html(i, nome) for i in range(6, 16)]),
                 **abertos(*range(6, 16))}
    monkeypatch.setattr(cli, 'Cliente', lambda intervalo: Fixo(respostas))
    assert main(['consultar', '--planilha', str(origem), '--posicoes', '6-15']) == 0
    entradas = list((tmp_path / 'saida/historico').glob('*/entrada.json'))
    assert len(entradas) == 1
    d = json.loads(entradas[0].read_text())['devedores'][0]
    assert [c['posicao'] for c in d['casos']] == [6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
    assert 'top30' not in str(entradas[0])


@pytest.mark.parametrize('selecao', [['--posicoes', '15-6'], ['--posicoes', '0'],
                                   ['--top', '5', '--posicoes', '6-15']])
def test_main_rejeita_selecao_invalida(selecao):
    with pytest.raises(SystemExit) as erro:
        main(['consultar', '--planilha', 'inexistente.xlsx', *selecao])
    assert erro.value.code == 2
