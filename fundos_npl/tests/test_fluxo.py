from datetime import date
from openpyxl import load_workbook
from fundos_npl.fluxo import rodar_piloto, selecionar_fila_detalhes
from fundos_npl.relatorio import exportar
from fundos_npl.estado import Repositorio
from fundos_npl.modelos import Pagina
from .test_base import planilha


class FonteVazia:
    def consultar(self, consulta):
        return Pagina((),b'{}',None,0,'concluida')


class EsajPendente:
    def consultar(self, cnj):
        return Pagina((),b'',None,None,'parcial','conferir_eproc')


def test_piloto_fechado_50_reexecucao_e_excel(tmp_path):
    entrada = tmp_path/'entrada.xlsx'
    planilha(entrada, 12)
    base = tmp_path/'trabalho'
    result = rodar_piloto(entrada, base, FonteVazia(), EsajPendente(), date(2026,11,29), descobrir=False)
    assert result['selecionados'] == 50
    assert set(result['por_fundo'].values()) == {10}
    assert result['consultas_djen_concluidas'] == 50
    assert result['detalhes_pendentes'] == 50
    w = load_workbook(result['planilha'])
    assert w.sheetnames == ['Resumo','Casos','Eventos','Cobertura']
    assert w['Casos'].max_row == 51
    assert all(c.data_type != 'f' for s in w for row in s for c in row)
    w.close()
    result2 = rodar_piloto(entrada, base, FonteVazia(), EsajPendente(), date(2026,11,29), descobrir=False)
    assert result2['requisicoes_djen'] == 0
    repo = Repositorio(base/'dados'/'rastreamento.sqlite')
    assert repo.db.execute('select count(*) from vinculos').fetchone()[0] == 60


def test_fila_reserva_antigos_sem_duplicar():
    casos = [{'cnj':str(i),'fundo':str(i%5),'ultima_consulta':str(i).zfill(3), 'novo':i>=100} for i in range(150)]
    fila = selecionar_fila_detalhes(casos,100)
    assert len(fila) == len({x['cnj'] for x in fila}) == 100
    assert {str(i) for i in range(50)}.issubset({x['cnj'] for x in fila})
