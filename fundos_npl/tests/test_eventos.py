from fundos_npl.eventos import classificar, processar_eventos, revisar, eventos_atuais
from fundos_npl.estado import Repositorio
from fundos_npl.modelos import Evidencia, Consulta
from .test_base import numero


def evidencia(texto, version='v1', cancelled=False):
    return Evidencia('djen','1',version,numero(),{'texto':texto,'data_publicacao':'2026-11-27'},'',
                     '2026-11-29T12:00:00Z',cancelled)


def tipos(texto):
    return {e.tipo for e in classificar(evidencia(texto), '1') if e.estado == 'detectado'}


def test_homologacao_e_pedido_na_mesma_decisao():
    assert 'acordo_homologado' in tipos('As partes formularam pedido de homologação. Homologo o acordo celebrado entre as partes.')
    assert 'acordo_homologado' not in tipos('Juntada de petição com pedido de homologação de acordo.')


def test_negativa_citacao_e_terceiro():
    assert 'acordo_homologado' not in tipos('Não homologo o acordo.')
    assert 'acordo_homologado' not in tipos('Segundo a jurisprudência, o acordo homologado constitui título.')
    assert 'acordo_homologado' not in tipos('No processo de terceiros foi homologado o acordo.')


def test_pagamento_nao_se_confunde_com_arquivamento():
    assert 'quitacao_confirmada' not in tipos('Arquivem-se os autos.')
    assert 'pagamento_parcial' in tipos('Foi realizado pagamento parcial do débito.')
    assert 'quitacao_confirmada' in tipos('Comprovado o pagamento integral. Julgo extinta a execução.')
    assert 'quitacao_confirmada' not in tipos('Intime-se para comprovar o pagamento integral.')
    assert 'pesquisa_patrimonial_negativa' not in tipos('Intime-se nos termos do art. 921.')


def test_descumprimento_tem_evento_proprio_e_data_nao_inventada():
    eventos = classificar(evidencia('Noticiado o descumprimento do acordo. Determino o prosseguimento.'), '1')
    assert any(e.tipo == 'descumprimento' for e in eventos)
    assert all(e.data_ato is None for e in eventos)


def test_revisao_preservada_reprocessamento_e_invalidada_por_versao(tmp_path):
    repo = Repositorio(tmp_path/'db')
    q = Consulta('q','djen',None,{},None,None,None,'concluida',None)
    repo.salvar_pagina(q,(evidencia('Homologo o acordo.'),),b'v1')
    processar_eventos(repo,'1')
    evento = eventos_atuais(repo)[0]
    revisar(repo,evento['id'],'invalidado','Menção a terceiro')
    processar_eventos(repo,'2')
    assert eventos_atuais(repo)[0]['estado'] == 'invalidado'
    repo.salvar_pagina(q,(evidencia('Homologo o acordo entre as partes.', 'v2'),),b'v2')
    processar_eventos(repo,'2')
    assert eventos_atuais(repo)[0]['estado'] != 'invalidado'
    repo.salvar_pagina(q,(evidencia('Homologo o acordo entre as partes.', 'v3', True),),b'v3')
    processar_eventos(repo,'2')
    assert eventos_atuais(repo) == []
