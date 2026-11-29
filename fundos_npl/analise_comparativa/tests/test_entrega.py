from pathlib import Path
from openpyxl import load_workbook
from .test_analise import criar_base
from fundos_npl.analise_comparativa.analise import analisar


def test_excel_perfis_reconcilia_denominadores_e_preserva_ausentes(tmp_path):
    from fundos_npl.analise_comparativa.__main__ import gerar_planilha
    base,piloto=criar_base(tmp_path)
    dados=analisar(base,piloto)
    dados['casos'][0]['nota_conferencia']='=HYPERLINK("https://example.org","texto externo")'
    url_longa='https://example.org/?documento='+'a'*280
    dados['evidencias'][0]['url']=url_longa
    dados['casos'][0]['tribunal']='TRT2'
    dados['perfis'][0]['tribunais']={'TRT2':1,'TJSP':9}
    path=gerar_planilha(dados,tmp_path/'saida',renderizar=False)
    wb=load_workbook(path,data_only=True)
    assert wb.sheetnames==['Perfis','Comparacao','Casos','Evidencias','Lacunas','Metodo']
    comp={row[0]:row[1:6] for row in wb['Comparacao'].values if row[0]}
    assert comp['Casos na seleção']==(10,10,10,10,10)
    assert comp['Casos com material externo']==(9,10,10,10,10)
    assert comp['Valores da causa disponíveis (n)']==(1,0,0,0,0)
    assert comp['Mediana dos valores disponíveis (R$)'][0]==1000
    assert comp['Mediana dos valores disponíveis (R$)'][1] in (None,'')
    assert comp['Sinal de homologação de acordo']==(9,10,10,10,10)
    tribunais=[v for k,v in comp.items() if k.endswith('(origem do CNJ)')]
    assert tuple(sum(v[i] for v in tribunais) for i in range(5))==(10,10,10,10,10)
    assert wb['Casos'].max_row==55
    assert all(wb[s].freeze_panes for s in ('Casos','Evidencias','Lacunas'))
    assert all(c.data_type!='e' for s in wb for row in s for c in row)
    assert wb['Evidencias']['K6'].value==url_longa
    wb.close()
    wf=load_workbook(path,data_only=False)
    assert any(c.data_type=='f' for row in wf['Comparacao'] for c in row)
    assert all(c.data_type!='f' for row in wf['Casos'] for c in row)
    wf.close()


def test_ordenar_casos_nao_transfere_valores_entre_fundos(tmp_path):
    import subprocess,json
    from fundos_npl.analise_comparativa.__main__ import gerar_planilha,PASTA
    base,piloto=criar_base(tmp_path)
    path=gerar_planilha(analisar(base,piloto),tmp_path/'saida',renderizar=False)
    metricas=json.loads((path.parent/'verificacao.json').read_text())['metricas']
    node=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node'
    script=(Path(__file__).parent/'verificar_reordenacao.mjs').read_text()
    subprocess.run([str(node),'--input-type=module','-e',script,str(path),json.dumps(metricas)],
                   cwd=PASTA/'.runtime',check=True)
