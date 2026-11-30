from datetime import date
from dataclasses import replace
import pytest

from guicredito.djen.modelos import Destinatario, Publicacao
from guicredito.djen.alertas import extrair_alertas

DIA = date(2026, 11, 20)
PROC = '10000011820228260001'
NOME = 'EMPRESA EXEMPLO LTDA'

def publicacao(texto, **kw):
    p = Publicacao(1, DIA, 'Decisão', 'Vara de São Paulo', PROC, 'Execução de título extrajudicial',
                   texto, 'https://example.org/ato/1', (Destinatario(NOME, 'P'),))
    return replace(p, **kw)

@pytest.mark.parametrize('texto,tipo,etapa', [
    (f'Constatada dívida condominial em aberto de {NOME}, imóvel matrícula 123 do 1º cartório.', 'condominio', 'divida'),
    (f'{NOME} requer recuperação judicial.', 'recuperacao_judicial', 'pedido'),
    (f'Defiro o processamento da recuperação judicial de {NOME}.', 'recuperacao_judicial', 'decisao'),
    (f'{NOME} está em recuperação judicial.', 'recuperacao_judicial', 'situacao'),
    (f'Decreto a falência de {NOME}.', 'falencia', 'decisao'),
    (f'Encerro a recuperação judicial de {NOME}.', 'recuperacao_judicial', 'encerramento'),
])
def test_extrai_fato_com_fonte(texto, tipo, etapa):
    e = extrair_alertas(publicacao(texto))[0]
    assert (e.tipo, e.etapa, e.sujeito, e.processo_origem) == (tipo, etapa, NOME, PROC)
    assert e.trecho and e.fonte == 'https://example.org/ato/1'
    assert e.data_publicacao == DIA
    assert e.data_evento is None  # publication is not silently an event date

@pytest.mark.parametrize('texto', [
    f'{NOME} reside no Condomínio Exemplo.', f'{NOME}, endereço no RJ.',
    f'{NOME} não está em recuperação judicial.', f'Indefiro o pedido de falência de {NOME}.',
    f'Se houver dívida condominial de {NOME}, intime-se.',
])
def test_mencao_negacao_hipotese_nao_confirma(texto):
    assert not any(e.etapa in {'divida','decisao','situacao'} for e in extrair_alertas(publicacao(texto)))

def test_terceiro_nao_herda_sujeito_da_unica_parte():
    es = extrair_alertas(publicacao('OUTRA EXEMPLO LTDA está em recuperação judicial.'))
    assert all(e.sujeito != NOME for e in es)

def test_pedido_de_quitacao_nao_quita():
    es = extrair_alertas(publicacao(f'{NOME} requer declaração de quitação da dívida condominial.'))
    assert es and all(e.etapa != 'quitacao' for e in es)

from guicredito.djen.alertas import consolidar_alertas, documento_valido
from guicredito.djen.casos import montar_casos, resumir
from guicredito.djen.modelos import EvidenciaAlerta, Parte, VinculoAlertaRevisado
from guicredito.djen.pontuacao import pontuar


def caso():
    return montar_casos([resumir(publicacao(f'Penhora efetivada do imóvel matrícula 123 do 1º cartório. {NOME}.'))])[0]


def evidencia(tipo='recuperacao_judicial', etapa='decisao', **kw):
    e = EvidenciaAlerta(tipo, etapa, PROC, NOME, None, 'devedor', None, DIA, DIA, 'Fato documentado', 'fonte local')
    return replace(e, **kw)


def consolidar(es, c=None, vs=()):
    return consolidar_alertas([c or caso()], es, vs, referencia=date(2026,11,29))[0]


def test_alertas_preservam_todos_os_campos_e_pontos():
    c = caso()
    novo = consolidar([evidencia()], c)
    assert novo.alertas[0].estado == 'confirmado'
    assert replace(novo, alertas=()) == c
    assert pontuar(novo) == pontuar(c)


def test_nome_igual_em_outro_processo_e_apenas_indicio():
    novo = consolidar([evidencia(processo_origem='20000011820228260001')])
    assert novo.alertas[0].estado == 'conferir'


def test_documento_valido_confirma_identidade_sem_espalhar_para_codevedor():
    doc = '11222333000181'
    assert documento_valido(doc)
    c = replace(caso(), devedores=(Parte(NOME, True, doc), Parte('OUTRO LTDA', True)))
    novo = consolidar([evidencia(processo_origem='20000011820228260001', documento=doc)], c)
    assert len(novo.alertas) == 1
    assert novo.alertas[0].estado == 'confirmado'
    assert novo.alertas[0].sujeito == NOME


def test_documento_invalido_nao_confirma_identidade():
    c = replace(caso(), devedores=(Parte(NOME, True, '12345678000190'),))
    novo = consolidar([evidencia(processo_origem='20000011820228260001', documento='12345678000190')], c)
    assert novo.alertas[0].estado == 'conferir'


def test_condominio_precisa_do_imovel_alvo_inequivoco():
    for imovel, estado in [(None, 'conferir'), ('matricula:123:cartorio:?', 'conferir'),
                           ('matricula:987:cartorio:1', 'conferir'), ('matricula:123:cartorio:1', 'confirmado')]:
        novo = consolidar([evidencia('condominio','divida',imovel_id=imovel)])
        assert novo.alertas[0].estado == estado


def test_mesma_matricula_entre_processos_nao_comprova_mesmo_imovel():
    e = evidencia('condominio','divida',processo_origem='20000011820228260001', imovel_id='matricula:123:cartorio:1')
    assert consolidar([e]).alertas[0].estado == 'conferir'
    v = VinculoAlertaRevisado(PROC,e.processo_origem,NOME,NOME,'devedor',e.imovel_id,'Revisão da matrícula e partes',DIA)
    assert consolidar([e],vs=(v,)).alertas[0].estado == 'confirmado'


def test_encerramento_mesmo_procedimento_e_datas_certas_gera_historico():
    e = evidencia()
    fim = evidencia(etapa='encerramento', data_evento=date(2026,11,25), data_publicacao=date(2026,11,26))
    assert consolidar([e,fim]).alertas[0].estado == 'historico'
    assert consolidar([replace(e,data_evento=None),fim]).alertas[0].estado == 'conferir'
    assert consolidar([e,replace(fim,processo_origem='20000011820228260001')]).alertas[0].estado == 'confirmado'


def test_quitacao_exige_mesma_divida_e_nao_cancela_outros_debitos():
    e = evidencia('condominio','divida',imovel_id='matricula:123:cartorio:1',obrigacao_id='cotas-2025')
    fim = replace(e,etapa='quitacao',data_evento=date(2026,11,25))
    assert consolidar([e,fim]).alertas[0].estado == 'historico'
    assert consolidar([e,replace(fim,obrigacao_id='cotas-2024')]).alertas[0].estado == 'conferir'
    assert consolidar([e,replace(fim,etapa='pedido')]).alertas[0].estado == 'confirmado'


def test_credor_flagado_nao_transfere_para_devedor():
    c = replace(caso(),credor='CREDOR EXEMPLO LTDA')
    a = consolidar([evidencia(sujeito=c.credor,polo='credor')], c).alertas[0]
    assert (a.sujeito,a.polo,a.estado) == (c.credor,'credor','confirmado')


def test_evento_ou_publicacao_futuros_nao_entram():
    assert not consolidar([evidencia(data_evento=date(2026,12,1))]).alertas
    assert not consolidar([evidencia(data_publicacao=date(2026,12,1))]).alertas

@pytest.mark.parametrize('texto', [
    f'{NOME} cobra OUTRA LTDA, que está em recuperação judicial.',
    f'{NOME} menciona decisão de outro processo: decreto a falência de OUTRA LTDA.',
    f'{NOME} invoca jurisprudência sobre falência decretada.',
])
def test_nome_no_contexto_nao_e_sujeito_do_fato(texto):
    es = extrair_alertas(publicacao(texto))
    assert all(e.sujeito is None or e.etapa == 'mencao' for e in es)


def test_pagamento_parcial_nunca_encerra_divida():
    es = extrair_alertas(publicacao(f'{NOME}: quitação integral de parcela, com dívida condominial em aberto.'))
    assert all(e.etapa != 'quitacao' for e in es)

@pytest.mark.parametrize('texto', [
    f'Defiro acesso aos autos da recuperação judicial de {NOME}.',
    f'Encerro o prazo para manifestação na recuperação judicial de {NOME}.',
    f'Defiro expedição de ofício sobre a falência de {NOME}.',
])
def test_verbo_de_decisao_sobre_outro_ato_nao_confirma_etapa(texto):
    assert all(e.etapa == 'mencao' for e in extrair_alertas(publicacao(texto)))


def test_varios_imoveis_sem_alvo_definido_exigem_revisao():
    c = caso()
    evento = replace(c.eventos[0],imovel_id='matricula:987:cartorio:1')
    c = replace(c,eventos=c.eventos+(evento,))
    assert consolidar([evidencia('condominio','divida',imovel_id='matricula:123:cartorio:1')],c).alertas[0].estado == 'conferir'


def test_vinculo_revisado_precisa_de_parte_presente_e_evidencia_da_origem():
    e = evidencia(processo_origem='20000011820228260001')
    v = VinculoAlertaRevisado(PROC,e.processo_origem,'OUTRO SUJEITO',NOME,'devedor',None,'Revisão',DIA)
    assert consolidar([e],vs=(v,)).alertas[0].estado == 'conferir'
    v = replace(v,sujeito_origem=NOME,sujeito_alvo='PARTE INEXISTENTE')
    assert consolidar([e],vs=(v,)).alertas[0].estado == 'conferir'


def test_preserva_nome_do_terceiro_explicito_sem_atribuir_ao_devedor():
    e = extrair_alertas(publicacao('OUTRA EXEMPLO LTDA está em recuperação judicial.'))[0]
    assert (e.sujeito,e.polo) == ('OUTRA EXEMPLO LTDA','terceiro')
    assert consolidar([e]).alertas[0].estado == 'conferir'


def test_negacao_posterior_preserva_conflito_para_revisao():
    pubs = [publicacao(f'{NOME} está em recuperação judicial.'),
            publicacao(f'{NOME} não está em recuperação judicial.',data=date(2026,11,25))]
    es = [e for p in pubs for e in extrair_alertas(p)]
    a = consolidar(es).alertas[0]
    assert a.estado == 'conferir'
    assert len(a.evidencias) == 2


def test_duas_matriculas_na_mesma_frase_nao_confirmam_alvo():
    pub = publicacao(f'Constatada dívida condominial em aberto de {NOME}, imóvel matrícula 123 do 1º cartório e matrícula 987 do 2º cartório.')
    assert consolidar(extrair_alertas(pub)).alertas[0].estado == 'conferir'


def test_mudanca_na_forma_de_identificar_parte_nao_separa_cronologia():
    doc = '11222333000181'
    c = replace(caso(),devedores=(Parte(NOME,True,doc),))
    es = [evidencia(documento=doc),evidencia(etapa='encerramento',data_evento=date(2026,11,25))]
    a = consolidar(es,c).alertas
    assert len(a) == 1
    assert a[0].estado == 'historico'
