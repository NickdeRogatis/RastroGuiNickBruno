from openpyxl import load_workbook
from guicredito.djen.modelos import CasoPontuado
from guicredito.djen.planilha import escrever_planilha
from guicredito.djen.pontuacao import pontuar
from guicredito.djen.alertas import ROTULOS, ESTADOS
from guicredito.aprofundamento.fluxo import selecionar
from tests.djen.test_alertas import consolidar, evidencia, caso
from tests.djen.test_planilha import rodada
from dataclasses import replace
from tests.dg_mais_de_600_mil.test_aceite_e_isolamento import cnj


def test_exporta_flags_fonte_legenda_sem_mudar_score_ou_selecao(tmp_path):
    c = replace(consolidar([evidencia()]), numero_processo=cnj(1))
    caminho = tmp_path / 'alertas.xlsx'
    escrever_planilha(caminho,[CasoPontuado(c,pontuar(c))],{},rodada())
    wb = load_workbook(caminho)
    cab = [cell.value for cell in wb['Casos'][1]]
    linha = dict(zip(cab,next(wb['Casos'].iter_rows(min_row=2,values_only=True))))
    assert linha['Recuperação judicial'].startswith(ESTADOS['confirmado'])
    assert linha['Falência'] == ESTADOS['sem_informacao']
    assert linha['Pontos'] == pontuar(caso()).total
    assert 'Recuperação judicial' in linha['Alertas']
    assert 'devedor' in linha['Alertas']
    assert wb['Evidências dos alertas'].max_row == 2
    assert 'Fato documentado' in str(list(wb['Evidências dos alertas'].values))
    assert 'não alteram' in str(list(wb['Como ler'].values))
    assert selecionar(caminho,[1])['casos'][0]['numero_processo'] == c.numero_processo
    assert cab[-3:] == list(ROTULOS.values())
