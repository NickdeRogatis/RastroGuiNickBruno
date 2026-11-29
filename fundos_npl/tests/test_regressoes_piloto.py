import pytest
from .test_eventos import evidencia
from fundos_npl.eventos import classificar


@pytest.mark.parametrize('texto',[
    'HOMOLOGA-SE o presente acordo para que produza seus efeitos.',
    'HOMOLOGO, por sentença, a composição da demanda entabulada pelas partes.',
    'Por não haver óbice, HOMOLOGO a transação realizada pelas partes.'
])
def test_formas_decisorias_de_homologacao(texto):
    assert any(e.tipo=='acordo_homologado' and e.estado=='detectado' for e in classificar(evidencia(texto)))


@pytest.mark.parametrize('texto,tipo',[
    ('Requer que seja homologado o acordo.','acordo_homologado'),
    ('Decorrido o prazo sem manifestação, arquivem-se os autos.','arquivamento'),
    ('No silêncio, arquivem-se os autos.','arquivamento'),
    ('Decorrido o prazo e nada sendo reclamado, o processo será extinto pela satisfação da obrigação.','quitacao_confirmada'),
    ('Não há qualquer documento que comprove a cessão de crédito.','cessao'),
    ('A substituição pode ocorrer desde que comprovada a cessão de crédito.','cessao'),
    ('É legítimo que o juiz determine a penhora de bens por impulso oficial.','penhora')
])
def test_condicoes_e_teoria_nao_sao_eventos_confirmados(texto,tipo):
    assert not any(e.tipo==tipo and e.estado=='detectado' for e in classificar(evidencia(texto)))


def test_descumprimento_nao_e_novo_acordo():
    es=classificar(evidencia('Foi noticiado o descumprimento do acordo.'))
    assert 'descumprimento' in {e.tipo for e in es}
    assert 'acordo_noticiado' not in {e.tipo for e in es}


def test_conferencia_assistida_aparece_sem_confirmar_evento(tmp_path):
    import json
    from openpyxl import load_workbook
    from fundos_npl.estado import Repositorio
    from fundos_npl.relatorio import exportar
    from .test_fontes import consulta
    repo=Repositorio(tmp_path/'db')
    e=evidencia('Homologo o acordo.')
    repo.salvar_pagina(consulta(),(e,),b'1')
    # A consulta associa o candidato ao fundo, sem presumir confirmação documental.
    out=tmp_path/'saida'
    out.mkdir()
    (out/'conferencia_assistida.json').write_text(json.dumps([
        {'fundo':'miruna','cnj':e.cnj,'conclusao':'a_conferir','nota':'Relação com outro processo.'}
    ]))
    path=exportar(repo,'teste',out)
    wb=load_workbook(path)
    rows=list(wb['Casos'].values)
    assert rows[0][-1]=='Conferência assistida — trechos selecionados'
    assert rows[1][-1]=='a_conferir: Relação com outro processo.'
    assert 'confirmado' not in str(rows[1])
