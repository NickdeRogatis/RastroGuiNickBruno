from dataclasses import replace
from datetime import date
import json
import pytest
from fundos_npl.cadastro import ler_cadastro
from fundos_npl.descoberta import coletar
from fundos_npl.estado import Repositorio
from fundos_npl.eventos import classificar, processar_eventos, eventos_atuais, revisar
from fundos_npl.fluxo import planejar_atualizacao, selecionar_fila_detalhes
from fundos_npl.fontes.djen import FonteDjen
from fundos_npl.fontes.esaj import FonteEsaj
from fundos_npl.modelos import Consulta, Evidencia
from .test_base import numero
from .test_eventos import evidencia
from .test_fontes import HttpFake, consulta, item


def test_pagina_repetida_apos_retomada(tmp_path):
    repo=Repositorio(tmp_path/'db')
    fonte=FonteDjen(HttpFake([{'status':'success','count':2,'items':[item()]}]*2))
    coletar((consulta(),),fonte,repo,1)
    coletar(repo.consultas_pendentes(),fonte,repo,1)
    assert repo.consultas()[0].estado=='parcial'
    assert repo.consultas()[0].motivo=='pagina_repetida'


def test_fonte_bloqueada_nao_repete_na_mesma_instancia(tmp_path):
    from fundos_npl.http import FalhaFonte
    repo=Repositorio(tmp_path/'db')
    http=HttpFake([FalhaFonte('bloqueada','HTTP 429'),{'status':'success','count':0,'items':[]}])
    fonte=FonteDjen(http)
    coletar((consulta(),),fonte,repo)
    coletar((replace(consulta(),chave='outra'),),fonte,repo)
    assert len(http.urls)==1


def capa(texto='Homologo o acordo.',dia='01/11/2026'):
    return '<div id="numeroProcesso">'+numero()+'</div><span id="classeProcesso">Execução</span><table id="tabelaUltimasMovimentacoes"><tr><td>'+dia+'</td><td>'+texto+'</td></tr></table>'


def test_falha_de_capa_preserva_dado_valido_e_ato_antigo(tmp_path):
    repo=Repositorio(tmp_path/'db')
    q=Consulta('q','esaj',None,{'cnj':numero()},None,None,None,'pendente',None)
    fonte=FonteEsaj(HttpFake([capa(),capa('Arquivem-se os autos.','02/11/2026'),'<html>Nenhum processo encontrado</html>']))
    for _ in range(3):
        page=fonte.consultar(numero())
        repo.salvar_pagina(replace(q,estado=page.estado,motivo=page.motivo),page.evidencias,page.bruto)
    processar_eventos(repo)
    assert {e['tipo'] for e in eventos_atuais(repo)} >= {'acordo_homologado','arquivamento'}
    assert next(e for e in repo.evidencias_atuais() if e.fonte=='esaj').dados['campos']['classe']=='Execução'


def test_cancelamento_rebaixa_vinculo_nominal(tmp_path):
    repo=Repositorio(tmp_path/'db')
    q=consulta()
    e=Evidencia('djen','1','a',numero(),{'partes':[{'nome':'BLACKPARTNERS MIRUNA FIDC','polo':'A'}],'texto':''},'','agora')
    repo.salvar_pagina(q,(e,),b'a')
    assert repo.db.execute('select estado from vinculos').fetchone()[0]=='nominal'
    repo.salvar_pagina(q,(replace(e,versao='b',cancelada=True),),b'b')
    assert repo.db.execute('select estado from vinculos').fetchone()[0]=='pendente'


@pytest.mark.parametrize('texto,tipo',[
    ('Não houve pagamento parcial.','pagamento_parcial'),
    ('Não houve descumprimento do acordo.','descumprimento'),
    ('Caso haja descumprimento do acordo, prossiga-se.','descumprimento')])
def test_negativa_ou_condicional_nao_vira_fato(texto,tipo):
    assert not any(e.tipo==tipo and e.estado=='detectado' for e in classificar(evidencia(texto)))


def test_decisao_na_mesma_frase_do_pedido():
    assert any(e.tipo=='acordo_homologado' and e.estado=='detectado' for e in classificar(evidencia('Defiro o pedido de homologação e homologo o acordo.')))


def test_revisoes_sao_historico(tmp_path):
    repo=Repositorio(tmp_path/'db')
    repo.salvar_pagina(consulta(),(evidencia('Homologo o acordo.'),),b'1')
    processar_eventos(repo)
    e=eventos_atuais(repo)[0]
    revisar(repo,e['id'],'confirmado','Conferi o ato')
    revisar(repo,e['id'],'invalidado','Identificado outro processo')
    assert repo.db.execute('select count(*) from revisoes_historico').fetchone()[0]==2
    assert eventos_atuais(repo)[0]['estado']=='invalidado'


def test_ciclo_mensal_congelado_ate_concluir(tmp_path):
    repo=Repositorio(tmp_path/'db')
    qs1,_=planejar_atualizacao(repo,date(2026,11,29))
    qs2,_=planejar_atualizacao(repo,date(2026,11,30))
    assert {q.chave for q in qs1}.issubset({q.chave for q in qs2})
    assert len(qs2) < len(qs1)*2


def test_fila_empate_reveza_fundos():
    casos=[{'cnj':f'{f}{n}','fundo':f,'ultima_consulta':None,'ultima_tentativa':None,'novo':False} for f in ('a','b','c','d','e') for n in range(100)]
    fila=selecionar_fila_detalhes(casos,10)
    assert {c['fundo'] for c in fila}=={'a','b','c','d','e'}


def test_relatorio_nao_consultado_e_hipotese_nao_sao_fatos(tmp_path):
    from .test_base import planilha
    from fundos_npl.entrada import ler_planilha
    from fundos_npl.relatorio import linhas_relatorio
    p=tmp_path/'entrada.xlsx'
    planilha(p)
    repo=Repositorio(tmp_path/'db')
    repo.importar(ler_planilha(p,ler_cadastro()))
    e=evidencia('Caso haja descumprimento do acordo, prossiga-se.')
    repo.salvar_pagina(consulta(),(e,),b'e')
    processar_eventos(repo)
    dados=linhas_relatorio(repo)
    assert all(r[15] for r in dados['Casos'][1])
    assert all(not r[14] for r in dados['Casos'][1])
    assert 'Última tentativa' in dados['Casos'][0]


def test_exportar_nao_consume_snapshot(tmp_path):
    from fundos_npl.__main__ import main
    repo=Repositorio(tmp_path/'dados'/'rastreamento.sqlite')
    with repo.db: repo.db.execute('INSERT INTO metadados VALUES (?,?)',('snapshot','{"original":true}'))
    repo.close()
    assert main(['--pasta',str(tmp_path),'exportar'])==0
    repo=Repositorio(tmp_path/'dados'/'rastreamento.sqlite')
    assert repo.db.execute('select valor from metadados where chave="snapshot"').fetchone()[0]=='{"original":true}'


def test_evidencia_adicional_mesmo_tipo_gera_destaque(tmp_path):
    from fundos_npl.fluxo import registrar_comparacao
    repo=Repositorio(tmp_path/'db')
    e=evidencia('Homologo o acordo.')
    repo.salvar_pagina(consulta(),(e,),b'a')
    processar_eventos(repo)
    registrar_comparacao(repo,'r1')
    repo.salvar_pagina(consulta(),(replace(e,chave='2'),),b'b')
    processar_eventos(repo)
    changes=registrar_comparacao(repo,'r2')['mudancas']
    assert any(c['tipo']=='evidencia_de_evento' and c['evento']=='acordo_homologado' for c in changes)


def test_esaj_ajax_bloqueado_preserva_capa():
    html='<div id="numeroProcesso">'+numero()+'</div><span id="classeProcesso">Execução</span><button id="btnExibirMovimentacoes">Exibir</button><script>$.saj.movimentacoes = { codigoProcesso: "TESTE" };</script>'
    http=HttpFake([html,'<html>Digite os caracteres da imagem</html>'])
    p=FonteEsaj(http).consultar(numero())
    assert p.estado=='bloqueada'
    assert p.evidencias[0].dados['campos']['classe']=='Execução'


def test_total_esaj_lista_e_candidato_por_cnpj(tmp_path):
    from fundos_npl.modelos import Pagina
    repo=Repositorio(tmp_path/'db')
    q=replace(consulta(),fonte='esaj_lista')
    e=Evidencia('esaj_lista','p1','1',numero(),{'texto':'','partes':[{'nome':'Nome cadastral abreviado','polo':'A'}]},'','agora')
    class Fonte:
        def consultar(self,q): return Pagina((e,),b'html',None,2,'concluida')
    coletar((q,),Fonte(),repo)
    assert repo.consultas()[0].estado=='parcial'
    assert repo.db.execute('select estado from vinculos where fundo="miruna"').fetchone()[0]=='pendente'


def test_data_ato_explicita_separada_da_publicacao():
    es=classificar(evidencia('Por decisão proferida em 01/11/2026, foi homologado o acordo.'))
    assert es[0].data_ato=='2026-11-01'
    assert es[0].data_publicacao=='2026-11-27'
