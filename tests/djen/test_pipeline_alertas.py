"""Offline acceptance: related classes, score invariance, cache and output preservation."""
from dataclasses import asdict
from datetime import date, datetime
import json

import pytest
from openpyxl import load_workbook

from guicredito.djen import pipeline as normal
from guicredito.dg_mais_de_600_mil import pipeline as filtro
from guicredito.dg_mais_de_600_mil.estado import _serializar_caso_pontuado, _desserializar_caso_pontuado
from guicredito.djen.modelos import CasoPontuado
from guicredito.djen.pontuacao import pontuar
from tests.djen.test_alertas import consolidar, evidencia
from tests.dg_mais_de_600_mil.test_aceite_e_isolamento import _cliente_djen, cnj, salvar_capa, html_capa

DIA = date(2026,11,20)
NOME = 'EMPRESA DEVEDORA EXEMPLO LTDA'
DOC = '11.222.333/0001-81'


def linhas(caminho):
    wb = load_workbook(caminho)
    cab = [c.value for c in wb['Casos'][1]]
    return [dict(zip(cab,r)) for r in wb['Casos'].iter_rows(min_row=2,values_only=True)]


def preparar(tmp_path,item,fazer_zip):
    p1 = item(id=1,numero_processo=cnj(1), data_disponibilizacao=DIA.isoformat(),
        texto=f'EXECUTADO: {NOME}, CNPJ: {DOC} ADVOGADO: ADV EXEMPLO. Execução no valor de R$ 900.000,00.',
        destinatarios=[{'nome':NOME,'polo':'P'}])
    p2 = item(id=2,numero_processo=cnj(2), data_disponibilizacao=DIA.isoformat(),
        texto=f'Defiro o processamento da recuperação judicial de {NOME}, CNPJ: {DOC}.',
        nomeClasse='Recuperação judicial',destinatarios=[{'nome':NOME,'polo':'A'}])
    p3 = item(id=3,numero_processo=cnj(3), data_disponibilizacao=DIA.isoformat(),
        texto='Execução no valor de R$ 950.000,00.',destinatarios=[{'nome':'OUTRA EMPRESA LTDA','polo':'P'}])
    cliente = _cliente_djen(tmp_path,fazer_zip,{DIA:[p1,p2,p3]})
    for i in (1,3):
        salvar_capa(tmp_path/'capas',cnj(i),html_capa(cnj(i),'R$ 900.000,00'))
    return cliente


@pytest.mark.parametrize('modo', ['normal','filtro'])
def test_flag_de_classe_informativa_nao_altera_selecao_ranking_ou_pontos(tmp_path,item,fazer_zip,monkeypatch,modo):
    cliente = preparar(tmp_path,item,fazer_zip)
    modulo = normal if modo == 'normal' else filtro
    kwargs = dict(pasta_dados=tmp_path/'dados', agora=datetime(2026,11,29))
    if modo == 'normal':
        run = normal.rodar
        kwargs.update(pasta_saida=tmp_path/'saida',cliente=cliente)
    else:
        run = filtro.rodar_mais_de_600_mil
        kwargs.update(pasta_filtro=tmp_path/'filtro',pasta_aprofundamento=tmp_path/'capas',
                      cliente_djen=cliente,somente_capas_locais=True,usar_cache_rodada=False)
    extrator = modulo.extrair_alertas
    monkeypatch.setattr(modulo,'extrair_alertas',lambda pub: ())
    antes,_ = run(DIA,DIA,**kwargs)
    bytes_antes = antes.read_bytes()
    monkeypatch.setattr(modulo,'extrair_alertas',extrator)
    depois,resumo = run(DIA,DIA,**kwargs)
    a,b = linhas(antes),linhas(depois)
    assert len(a) == len(b) == 2  # RJ is informative, not a new commercial opportunity
    imutaveis = ['#','Pontos','Processo','Pontos de acordo','Pontos de imóvel','Descontos','Versão do score']
    assert [[r[k] for k in imutaveis] for r in a] == [[r[k] for k in imutaveis] for r in b]
    flag = next(r for r in b if r['Devedor'] == NOME)
    assert flag['Recuperação judicial'] == 'Confirmado na fonte'
    assert 'devedor' in flag['Alertas']
    assert all(r['Falência'] == 'Sem informação nas fontes lidas' for r in b)
    assert antes != depois and antes.read_bytes() == bytes_antes
    assert '20/11/2026' in resumo.cobertura_alertas


def test_cache_preserva_evidencia_com_datas_e_pontos():
    c = consolidar([evidencia()])
    pontuado = CasoPontuado(c,pontuar(c))
    assert _desserializar_caso_pontuado(_serializar_caso_pontuado(pontuado)) == pontuado


def test_cache_muda_quando_json_local_muda_sem_rebaixar_score(tmp_path,item,fazer_zip):
    cliente = preparar(tmp_path,item,fazer_zip)
    p = tmp_path/'alertas.json'
    dados = {'versao':1,'evidencias':[],'vinculos':[]}
    p.write_text(json.dumps(dados))
    kwargs = dict(pasta_dados=tmp_path/'dados',pasta_filtro=tmp_path/'filtro',pasta_aprofundamento=tmp_path/'capas',
                  cliente_djen=cliente,somente_capas_locais=True,agora=datetime(2026,11,29),evidencias_alertas=p)
    a,r1 = filtro.rodar_mais_de_600_mil(DIA,DIA,**kwargs)
    b,r2 = filtro.rodar_mais_de_600_mil(DIA,DIA,**kwargs)
    assert not r1.cache_cadernos_reutilizado and r2.cache_cadernos_reutilizado
    assert linhas(a) == linhas(b)
    dados['evidencias'] = [asdict(evidencia('falencia',sujeito=NOME,processo_origem=cnj(1)))]
    p.write_text(json.dumps(dados,default=lambda x:x.isoformat()))
    c,r3 = filtro.rodar_mais_de_600_mil(DIA,DIA,**kwargs)
    assert not r3.cache_cadernos_reutilizado
    assert any(r['Falência'] == 'Confirmado na fonte' for r in linhas(c))
    assert [r['Pontos'] for r in linhas(a)] == [r['Pontos'] for r in linhas(c)]
