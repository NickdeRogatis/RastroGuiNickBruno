from datetime import date
from dataclasses import replace
from fundos_npl.estado import Repositorio
from fundos_npl.modelos import Consulta, Evidencia, Pagina
from fundos_npl.fluxo import planejar_atualizacao, registrar_comparacao
from fundos_npl.fontes.esaj import FonteEsaj
from fundos_npl.descoberta import coletar
from .test_base import numero
from .test_fontes import HttpFake


def test_conteudo_antigo_republicado_volta_a_ser_atual(tmp_path):
    repo=Repositorio(tmp_path/'db')
    q=Consulta('q','djen',None,{},None,None,None,'concluida',None)
    for v in ('v1','v2','v1'):
        repo.salvar_pagina(q,(Evidencia('djen','1',v,numero(),{'texto':v},'','agora',False),),v.encode())
    assert repo.evidencias_atuais()[0].versao=='v1'
    assert repo.db.execute('select count(*) from evidencias').fetchone()[0]==2


def test_revisao_90_dias_e_checkpoint_incompleto(tmp_path):
    repo=Repositorio(tmp_path/'db')
    q=Consulta('falhou','djen','miruna',{},date(2025,1,1),date(2025,1,31),'2','erro','timeout')
    repo.salvar_pagina(q,(),b'')
    qs, mensal=planejar_atualizacao(repo,date(2026,11,29))
    assert mensal
    assert qs[0].chave=='falhou' and qs[0].cursor=='2'
    assert min(q.inicio for q in qs if q.chave!='falhou')==date(2026,8,31)


def test_comparacao_carga_inicial_idempotencia_e_retificacao(tmp_path):
    repo=Repositorio(tmp_path/'db')
    q=Consulta('q','djen',None,{},None,None,None,'concluida',None)
    e=Evidencia('djen','1','v1',numero(),{'texto':'Texto'},'','agora',False)
    repo.salvar_pagina(q,(e,),b'1')
    assert registrar_comparacao(repo,'r1')['carga_inicial']
    assert registrar_comparacao(repo,'r2')['mudancas']==[]
    repo.salvar_pagina(q,(replace(e,versao='v2'),),b'2')
    mudancas=registrar_comparacao(repo,'r3')['mudancas']
    assert any(m['tipo']=='retificacao' and m['cnj']==numero() for m in mudancas)


def test_movimentacoes_ultimas_sao_parciais():
    html='<div id="numeroProcesso">'+numero()+'</div><span id="classeProcesso">Execução</span><table id="tabelaUltimasMovimentacoes"><tr><td>01/11/2026</td><td>Homologo o acordo.</td></tr></table>'
    page=FonteEsaj(HttpFake([html])).consultar(numero())
    assert page.estado=='parcial'


def test_pagina_menor_que_solicitado_nao_declara_exaustao():
    from fundos_npl.fontes.djen import FonteDjen
    from .test_fontes import consulta,item
    q=replace(consulta(),parametros={'nomeParte':'MIRUNA','itensPorPagina':100})
    page=FonteDjen(HttpFake([{'status':'success','count':60,'items':[item()]}])).consultar(q)
    assert page.estado=='parcial' and page.motivo


def test_corte_de_volume_subdivide_intervalo(tmp_path):
    repo=Repositorio(tmp_path/'db')
    q=Consulta('grande','djen','miruna',{},date(2026,11,1),date(2026,11,30),None,'pendente',None)
    class Fonte:
        def consultar(self,q):
            if q.fim.day-q.inicio.day>14:
                return Pagina((),b'{}',None,20000,'parcial','limite_de_volume')
            return Pagina((),b'{}',None,0,'concluida')
    coletar((q,),Fonte(),repo)
    assert next(x for x in repo.consultas() if x.chave=='grande').estado=='concluida'
    assert len(repo.consultas())==3
