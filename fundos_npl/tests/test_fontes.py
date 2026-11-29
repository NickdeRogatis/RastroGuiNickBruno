import json
from datetime import date

from fundos_npl.cadastro import ler_cadastro
from fundos_npl.estado import Repositorio
from fundos_npl.modelos import Consulta
from fundos_npl.fontes.djen import FonteDjen
from fundos_npl.fontes.esaj import FonteEsaj, rotear
from fundos_npl.descoberta import coletar, planejar_buscas
from fundos_npl.http import FalhaFonte, ClienteHttp
from .test_base import numero


def item(id=1):
    return {'id': id, 'numero_processo': numero(), 'texto': '<p>Homologo o acordo.</p>',
            'ativo': True, 'data_disponibilizacao': '2026-11-27', 'siglaTribunal': 'TJSP',
            'destinatarios': [{'nome':'BLACKPARTNERS MIRUNA FIDC','polo':'A'}]}


class HttpFake:
    def __init__(self, pages):
        self.pages = iter(pages)
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        p = next(self.pages)
        if isinstance(p, Exception):
            raise p
        return json.dumps(p).encode() if isinstance(p, dict) else p.encode()


def consulta():
    return Consulta('q', 'djen', 'miruna', {'nomeParte':'MIRUNA','itensPorPagina':1},
                    date(2026,11,21), date(2026,11,28), None, 'pendente', None)


def test_paginacao_e_vinculo_nominal(tmp_path):
    http = HttpFake([{'status':'success','count':2,'items':[item(1)]},
                     {'status':'success','count':2,'items':[item(2)]}])
    repo = Repositorio(tmp_path/'db')
    stats = coletar((consulta(),), FonteDjen(http), repo)
    assert stats['requisicoes'] == 2
    assert repo.consultas()[0].estado == 'concluida'
    assert len(repo.evidencias_atuais()) == 2
    assert repo.db.execute('select estado from vinculos').fetchone()[0] == 'nominal'


def test_orcamento_preserva_cursor_e_retomada(tmp_path):
    repo = Repositorio(tmp_path/'db')
    http = HttpFake([{'status':'success','count':2,'items':[item(1)]}])
    coletar((consulta(),), FonteDjen(http), repo, 1)
    q = repo.consultas()[0]
    assert q.estado == 'parcial' and q.cursor == '2'
    coletar((q,), FonteDjen(HttpFake([{'status':'success','count':2,'items':[item(2)]}])), repo)
    assert len(repo.evidencias_atuais()) == 2
    assert repo.consultas()[0].estado == 'concluida'


def test_falha_e_pagina_repetida_nao_concluem(tmp_path):
    repo = Repositorio(tmp_path/'db')
    pages = [{'status':'success','count':2,'items':[item(1)]}] * 2
    coletar((consulta(),), FonteDjen(HttpFake(pages)), repo)
    assert repo.consultas()[0].estado == 'parcial'
    assert len(repo.evidencias_atuais()) == 1
    coletar((consulta(),), FonteDjen(HttpFake([FalhaFonte('bloqueada','HTTP 429')])), repo)
    assert repo.consultas()[0].estado == 'bloqueada'
    assert len(repo.evidencias_atuais()) == 1


def test_layout_invalido_e_cancelamento():
    assert FonteDjen(HttpFake(['<html>Erro</html>'])).consultar(consulta()).estado == 'bloqueada'
    i = item()
    i['ativo'] = False
    p = FonteDjen(HttpFake([{'status':'success','count':1,'items':[i]}])).consultar(consulta())
    assert p.evidencias[0].cancelada


def test_planejamento_mensal_e_fundo_nao_depende_de_score():
    qs = planejar_buscas(ler_cadastro(), date(2026,10,1), date(2026,11,28))
    assert {q.fundo_id for q in qs} == {f.id for f in ler_cadastro()}
    assert {q.inicio for q in qs} == {date(2026,10,1), date(2026,11,1)}


def test_http_rejeita_destinos_externos():
    import pytest
    with pytest.raises(FalhaFonte):
        ClienteHttp(intervalo=0).get('https://example.com/')


def test_roteamento_eproc_e_situacao_ausente():
    assert rotear(numero(1, '824')) == 'sem_conector'
    assert rotear(numero()) == 'esaj'
    html = '<html><div id="numeroProcesso">' + numero() + '</div><span id="classeProcesso">Execução</span></html>'
    p = FonteEsaj(HttpFake([html])).consultar(numero())
    assert p.estado == 'parcial' and p.motivo == 'historico_de_movimentacoes_parcial'
    assert p.evidencias[0].dados['campos']['situacao_texto'] is None
    p = FonteEsaj(HttpFake(['<html>Processo migrado para o eproc</html>'])).consultar(numero())
    assert p.estado == 'parcial' and p.motivo == 'conferir_eproc'
