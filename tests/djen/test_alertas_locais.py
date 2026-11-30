import json
from dataclasses import asdict
from datetime import date

import pytest
from guicredito.djen.alertas_locais import carregar_alertas_locais
from guicredito.djen.pipeline import rodar, parse_args
from guicredito.dg_mais_de_600_mil.cli import parse_args_filtro
from tests.djen.test_alertas import evidencia
from tests.dg_mais_de_600_mil.test_aceite_e_isolamento import cnj


def payload():
    return {'versao':1, 'evidencias':[asdict(evidencia(processo_origem=cnj(1)))], 'vinculos':[]}


def gravar(caminho, dados):
    caminho.write_text(json.dumps(dados,default=lambda x:x.isoformat()),encoding='utf-8')
    return caminho


def test_importa_e_muda_assinatura_quando_fonte_muda(tmp_path):
    p = gravar(tmp_path/'alertas.json', payload())
    es, vs, assinatura, fonte = carregar_alertas_locais(p)
    assert es[0].data_evento == date(2026,11,20)
    assert not vs and 'SHA-256' in fonte
    dados = payload()
    dados['evidencias'][0]['trecho'] = 'Nova revisão documentada'
    gravar(p,dados)
    assert carregar_alertas_locais(p)[2] != assinatura


@pytest.mark.parametrize('campo,valor', [('tipo','qualquer'),('etapa','qualquer'),
    ('fonte',''),('trecho',''),('data_publicacao','amanhã'),('processo_origem','123'),
    ('polo','advogado'),('imovel_id',{}),('data_evento',[]),('sujeito',[])])
def test_rejeita_campos_invalidos(tmp_path,campo,valor):
    dados = payload()
    dados['evidencias'][0][campo] = valor
    with pytest.raises(ValueError,match='Evidências de alertas inválidas'):
        carregar_alertas_locais(gravar(tmp_path/'ruim.json',dados))


def test_rejeita_arquivo_antes_de_tentar_download(tmp_path):
    class RedeProibida:
        def __getattr__(self,nome):
            raise AssertionError('Não pode consultar rede')
    p = tmp_path/'ruim.json'
    p.write_text('{}')
    with pytest.raises(ValueError,match='versao'):
        rodar(date(2026,11,20),date(2026,11,20),cliente=RedeProibida(),evidencias_alertas=p)


def test_ambos_clis_aceitam_importacao():
    for parser in (parse_args,parse_args_filtro):
        assert str(parser(['--evidencias-alertas','revisados.json']).evidencias_alertas) == 'revisados.json'


def test_exemplo_documentado_e_importavel(tmp_path):
    from pathlib import Path
    texto = (Path(__file__).resolve().parents[2] / 'READING_ALERTAS.md').read_text()
    conteudo = texto.split('```json\n',1)[1].split('```',1)[0]
    p = tmp_path/'exemplo.json'
    p.write_text(conteudo)
    es,vs,_,_ = carregar_alertas_locais(p)
    assert len(es) == len(vs) == 1
    assert vs[0].processo_origem == es[0].processo_origem
