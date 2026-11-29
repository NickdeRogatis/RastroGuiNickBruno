import pytest
from fundos_npl.analise_comparativa.analise import valor_brl, extrair_sinais, momento_publicacao


@pytest.mark.parametrize('original,esperado',[
    ('R$ 1.234.567,89',1234567.89),('R$ 32.196,25',32196.25),
    (0,0.0),(None,None),('',None),('Não informado',None),
    ('R$ 10.000,00 e R$ 20.000,00',None),('aproximadamente R$ 10 mil',None)])
def test_valor_nao_inventa_dado_ausente_ou_mistura_montantes(original,esperado):
    assert valor_brl(original)==esperado


def test_cessao_exige_relato_do_fundo_especifico():
    s=extrair_sinais('O crédito foi cedido ao FUNDO EXEMPLO por instrumento de cessão firmado em 12/03/2024.',('FUNDO EXEMPLO',))
    assert any(x['campo']=='cessao_vinculada' for x in s)
    assert any(x['campo']=='data_cessao_candidata' and x['valor']=='2024-03-12' for x in s)
    assert all(x['qualificacao']!='confirmada' for x in s)


@pytest.mark.parametrize('texto,termo',[
    ('O crédito foi posteriormente cedido ao CF Fundo de Investimento em Direitos Creditórios Não Padronizado Invista CF, atual exequente.','Invista CF'),
    ('O juízo reconheceu a legitimidade da BlackPartners Miruna Fundo de Investimento em Direitos Creditórios Multissegmentos de Responsabilidade Ltda. para exercer os direitos inerentes ao crédito cedido por Itaú Unibanco S.A.','BlackPartners Miruna'),
])
def test_nome_especifico_dentro_da_denominacao_legal_preserva_relacao_direta(texto,termo):
    assert any(x['campo']=='cessao_vinculada' for x in extrair_sinais(texto,(termo,)))


def test_data_formalizacao_nao_confunde_com_data_de_acordo():
    s=extrair_sinais('O FUNDO EXEMPLO é cessionário por cessão formalizada em 30/06/2026; o acordo foi assinado em 14/07/2026.',('FUNDO EXEMPLO',))
    assert [x['valor'] for x in s if x['campo']=='data_cessao_candidata']==['2026-06-30']


@pytest.mark.parametrize('texto',[
    'O FUNDO EXEMPLO requer que seja reconhecida a cessão de crédito.',
    'Não há documento que comprove a cessão de crédito ao FUNDO EXEMPLO.',
    'A substituição pelo FUNDO EXEMPLO pode ocorrer desde que comprovada a cessão de crédito.',
    'O crédito foi cedido ao FUNDO OUTRO.',
    'Segundo a jurisprudência, a cessão ao FUNDO EXEMPLO é possível.',
    'O crédito não foi cedido ao FUNDO EXEMPLO.',
    'O TERCEIRO postula seu ingresso no polo ativo, em sucessão ao FUNDO EXEMPLO, que já havia sucedido o credor originário. A sucessão decorrente de cessão de crédito faculta ao cessionário prosseguir na execução.',
    'O FUNDO EXEMPLO foi intimado; o crédito foi cedido ao FUNDO OUTRO.',
])
def test_pedido_negativa_e_outro_fundo_nao_provam_cessao(texto):
    assert not any(x['campo']=='cessao_vinculada' for x in extrair_sinais(texto,('FUNDO EXEMPLO',)))


def test_pagamento_e_garantia_condicionais_nao_sao_fatos():
    s=extrair_sinais('Se houver pagamento integral, o processo será extinto. Caso seja localizado imóvel, defiro a penhora.',('FUNDO EXEMPLO',))
    assert not any(x['campo'] in ('pagamento_sinal','penhora_sinal') for x in s)


def test_data_do_acordo_firmado_nao_vira_data_da_cessao():
    s=extrair_sinais('O crédito foi cedido ao FUNDO EXEMPLO; o acordo foi firmado em 14/07/2026.',('FUNDO EXEMPLO',))
    assert any(x['campo']=='cessao_vinculada' for x in s)
    assert not any(x['campo']=='data_cessao_candidata' for x in s)


def test_data_da_cessao_do_processo_nao_confirma_adquirente():
    s=extrair_sinais('Foi comunicada a cessão de créditos, formalizada em 30/06/2026; determinado que o embargado FUNDO EXEMPLO se manifeste.',('FUNDO EXEMPLO',))
    assert not any(x['campo']=='cessao_vinculada' for x in s)
    assert [x['valor'] for x in s if x['campo']=='data_cessao_candidata']==['2026-06-30']


def test_pesquisa_condicional_nao_vira_resultado_negativo():
    s=extrair_sinais('Caso a tentativa de pesquisa patrimonial tenha restado infrutífera, intime-se o exequente.',('FUNDO EXEMPLO',))
    assert not any(x['campo']=='pesquisa_negativa' for x in s)


def test_momento_usa_publicacao_e_preserva_ausencia():
    assert momento_publicacao('2024-01-01','2024-02-01')=='Antes da primeira menção'
    assert momento_publicacao('2024-02-01','2024-02-01')=='Na mesma data'
    assert momento_publicacao('2024-03-01','2024-02-01')=='Depois da primeira menção'
    assert momento_publicacao(None,'2024-02-01')=='Sem data comparável'


def criar_base(tmp_path):
    import json,sqlite3
    from fundos_npl.cadastro import ler_cadastro
    from fundos_npl.tests.test_base import numero
    pasta=tmp_path/'piloto'
    pasta.mkdir()
    base=tmp_path/'base.sqlite'
    c=sqlite3.connect(base)
    c.executescript('''
      CREATE TABLE evidencias (fonte,chave,versao,cnj,dados,coletada_em,cancelada,bruto_sha256);
      CREATE TABLE cabecas (fonte,chave,versao);
      CREATE TABLE vinculos (fundo,cnj,estado,origem);
      CREATE TABLE consultas (registro);
    ''')
    registros=[]
    for j,f in enumerate(ler_cadastro()):
        for i in range(10):
            cnj=numero(j*10+i+1)
            valores={'Classe':'Execução de Título Extrajudicial','Tribunal':'TJSP','Posição do fundo':'Exequente',
                     'Valor da causa (TJSP)':'R$ 1.000,00' if j==0 and i==1 else None}
            registros.append({'fundo_id':f.id,'cnj':cnj,'valores':valores,'hyperlinks':{},'aba':'Acordos','linha':i+2})
            dados={'texto':'Homologo o acordo.','data_publicacao':'2026-10-10','partes':[{'nome':f.variantes[0].texto,'polo':'A'}],'url':'https://example.org/fonte'}
            key=str(j*10+i)
            c.execute('insert into evidencias values (?,?,?,?,?,?,?,?)',('djen',key,'v1',cnj,json.dumps(dados),'2026-11-29',0,'sha'))
            c.execute('insert into cabecas values (?,?,?)',('djen',key,'v1'))
            c.execute('insert into vinculos values (?,?,?,?)',(f.id,cnj,'nominal','djen:'+key))
    # A versão anterior não deve reaparecer como vigente.
    dados={'texto':'Homologo o acordo.','data_publicacao':'2026-10-10','partes':[]}
    c.execute('insert into evidencias values (?,?,?,?,?,?,?,?)',('djen','0','v2',registros[0]['cnj'],json.dumps(dados),'2026-11-29',1,'sha2'))
    c.execute("update cabecas set versao='v2' where chave='0'")
    c.commit()
    c.close()
    (pasta/'selecao.json').write_text(json.dumps({'arquivo_sha256':'original','selecionados':registros}))
    return base,pasta


def test_analise_preserva_50_sem_contar_versao_cancelada_e_sem_alterar_base(tmp_path):
    import hashlib
    from fundos_npl.analise_comparativa.analise import analisar
    base,pasta=criar_base(tmp_path)
    antes=hashlib.sha256(base.read_bytes()).hexdigest()
    a=analisar(base,pasta)
    assert len(a['casos'])==50
    assert [p['n'] for p in a['perfis']]==[10]*5
    assert sum(c['publicacoes'] for c in a['casos'])==49
    assert a['casos'][0]['primeira_mencao'] is None
    assert a['casos'][0]['sinais_antes_proxy']=='Sem referência temporal'
    assert a['casos'][0]['acordo_sinal']=='Sem material externo'
    assert a['perfis'][0]['n_valores']==1
    assert a['perfis'][0]['mediana_valor']==1000
    assert a['perfis'][1]['mediana_valor'] is None
    assert all(c['data_compra_confirmada'] is None for c in a['casos'])
    assert hashlib.sha256(base.read_bytes()).hexdigest()==antes


def test_primeira_mencao_tem_evidencia_propria_mesmo_sem_sinais(tmp_path):
    import sqlite3,json
    from fundos_npl.analise_comparativa.analise import analisar
    base,pasta=criar_base(tmp_path)
    with sqlite3.connect(base) as db:
        dados=json.loads(db.execute("select dados from evidencias where chave='1'").fetchone()[0])
        dados['texto']='Intime-se.'
        db.execute("update evidencias set dados=? where chave='1'",(json.dumps(dados),))
    a=analisar(base,pasta)
    caso=a['casos'][1]
    fontes=[e for e in a['evidencias'] if e['caso']==caso['id'] and e['campo']=='primeira_mencao']
    assert len(fontes)==1
    e=fontes[0]
    assert e['data_publicacao']==caso['primeira_mencao']=='2026-10-10'
    assert e['documento']=='1' and e['versao']=='v1' and e['bruto_sha256']=='sha'
    assert dados['partes'][0]['nome'] in e['trecho']
    assert 'disponibilização' in e['qualificacao']


def test_selecao_duplicada_falha_sem_escolher_outro_caso(tmp_path):
    import json
    from fundos_npl.analise_comparativa.analise import analisar
    base,pasta=criar_base(tmp_path)
    s=json.loads((pasta/'selecao.json').read_text())
    s['selecionados'][1]=s['selecionados'][0]
    (pasta/'selecao.json').write_text(json.dumps(s))
    with pytest.raises(ValueError,match='únicos'):
        analisar(base,pasta)
