import json
from dataclasses import replace

import pytest
from openpyxl import load_workbook

from guicredito.aprofundamento.cnj import url_consulta
from guicredito.historico.busca import url_busca
from guicredito.historico.cache import ClienteGravador
from guicredito.historico.fluxo import rodar
from guicredito.historico.planilha import escrever
from tests.historico.conftest import cnj, linha_html, lista_html
from tests.historico.test_fluxo import ClienteFalso, JOAO, _tres_pessoas, abertos


def estados(pasta):
    wb = load_workbook(pasta / 'pessoas.xlsx', read_only=True)
    try:
        linhas = list(wb['Pessoas'].values)
        coluna = linhas[0].index('Situação da busca')
        return [r[coluna] for r in linhas[1:]]
    finally:
        wb.close()


def test_planilha_existe_antes_da_segunda_pessoa_e_retomada_pula_concluida(tmp_path):
    ds = _tres_pessoas()[:2]

    class Interrompido(ClienteFalso):
        def get(self, url):
            if url == url_busca(ds[1].nome):
                assert estados(tmp_path) == ['consultada', 'não consultada']
                raise KeyboardInterrupt
            return super().get(url)

    primeira = Interrompido({url_busca(JOAO): lista_html([linha_html(1, JOAO)]), **abertos(1)})
    ps = rodar(ds, ClienteGravador(primeira, tmp_path), tmp_path)
    assert ps[1].situacao_busca == 'interrompida'
    assert estados(tmp_path) == ['consultada', 'interrompida']
    segunda = ClienteFalso({url_busca(ds[1].nome): lista_html([linha_html(2, ds[1].nome)]), **abertos(2)})
    final = rodar(ds, segunda, tmp_path)
    assert final[0] == ps[0]
    assert estados(tmp_path) == ['consultada', 'consultada']
    assert url_busca(JOAO) not in segunda.urls


def test_interrupcao_no_processo_preserva_analises_e_cache(tmp_path):
    ds = _tres_pessoas()[:1]

    class Interrompido(ClienteFalso):
        def get(self, url):
            if url == url_consulta(cnj(2)):
                raise KeyboardInterrupt
            return super().get(url)

    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO), linha_html(2, JOAO)]), **abertos(1)}
    ps = rodar(ds, ClienteGravador(Interrompido(respostas), tmp_path), tmp_path)
    assert ps[0].situacao_busca == 'interrompida'
    assert ps[0].processos[0].aberto
    assert not ps[0].processos[1].aberto
    segunda = ClienteFalso(abertos(2))
    final = rodar(ds, ClienteGravador(segunda, tmp_path), tmp_path)
    assert all(p.aberto for p in final[0].processos)
    assert segunda.urls == [url_consulta(cnj(2))]


@pytest.mark.parametrize('mudanca', ['pessoa', 'limite'])
def test_retomada_rejeita_entrada_diferente_sem_alterar_arquivos(tmp_path, mudanca):
    ds = _tres_pessoas()[:1]
    rodar(ds, ClienteFalso({url_busca(JOAO): lista_html([linha_html(1, JOAO)]), **abertos(1)}), tmp_path)
    antes = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    if mudanca == 'pessoa':
        ds = [replace(ds[0], nome='OUTRO EXEMPLO DA SILVA')]
    with pytest.raises(ValueError, match='outra|diferente'):
        rodar(ds, ClienteFalso({}), tmp_path, max_abertos=5 if mudanca == 'limite' else 10)
    assert antes == {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}


def test_falha_na_planilha_preserva_anterior_e_resultado_para_retomada(tmp_path, monkeypatch):
    from openpyxl import Workbook
    ds = _tres_pessoas()[:1]
    rodar(ds, ClienteFalso({url_busca(JOAO): lista_html([linha_html(1, JOAO)]), **abertos(1)}), tmp_path)
    anterior = (tmp_path / 'pessoas.xlsx').read_bytes()

    def falhar(self, caminho):
        from pathlib import Path
        Path(caminho).write_bytes(b'arquivo incompleto')
        raise OSError('disco cheio')

    with monkeypatch.context() as m:
        m.setattr(Workbook, 'save', falhar)
        with pytest.raises(OSError):
            escrever(tmp_path / 'pessoas.xlsx', [])
    assert (tmp_path / 'pessoas.xlsx').read_bytes() == anterior
    assert json.loads((tmp_path / 'pessoas/01.json').read_text())['situacao_busca'] == 'consultada'
    rodar(ds, ClienteFalso({}), tmp_path)
    assert estados(tmp_path) == ['consultada']
