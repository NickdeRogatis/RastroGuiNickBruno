import json
from collections import Counter
from html import escape
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from .cadastro import ler_cadastro
from .eventos import eventos_atuais
from .identidade import formatar_cnj


def linhas_relatorio(repo, numeros=None):
    fundos = {f.id:f for f in ler_cadastro()}
    fontes = repo.evidencias_atuais()
    por_cnj = {}
    for e in fontes:
        por_cnj.setdefault(e.cnj, []).append(e)
    importados = {(r.fundo_id,r.cnj):r for r in reversed(repo.importados())}
    eventos = eventos_atuais(repo, numeros)
    comparacao=repo.db.execute('SELECT valor FROM metadados WHERE chave="comparacao"').fetchone()
    mudancas=json.loads(comparacao[0]).get('mudancas',[]) if comparacao else []
    consultas = repo.consultas()
    casos = []
    for v in repo.db.execute('SELECT * FROM vinculos ORDER BY fundo,cnj'):
        n, f = v['cnj'], fundos.get(v['fundo'])
        if not f or (numeros is not None and n not in numeros):
            continue
        evids = por_cnj.get(n, [])
        externo = [e for e in evids if e.fonte != 'planilha_recebida' and not e.cancelada]
        base = importados.get((f.id,n))
        vals = base.valores if base else {}
        e_saj = [e for e in externo if e.fonte == 'esaj']
        campos = e_saj[-1].dados.get('campos',{}) if e_saj else {}
        qs = [q for q in consultas if q.parametros.get('numeroProcesso') == n or q.parametros.get('cnj') == n]
        djen = [q for q in qs if q.fonte == 'djen']
        detalhe = [q for q in qs if q.fonte != 'djen']
        ultimas = [e.coletada_em for e in externo]
        datas = [str(e.dados['data_publicacao'])[:10] for e in externo if e.dados.get('data_publicacao')]
        data_djen = max(datas, default=None)
        links = [e.dados.get('url') for e in externo if str(e.dados.get('url','')).startswith('https://')]
        pendencias=list(dict.fromkeys((q.motivo or q.estado) for q in qs if q.estado != 'concluida'))
        if not djen: pendencias.append('DJEN ainda não consultado')
        if not detalhe: pendencias.append('Detalhe ainda não consultado')
        fontes_faltantes = '; '.join(pendencias)
        es = [e for e in eventos if e['cnj']==n and e['estado']!='invalidado']
        tipos = '; '.join(sorted({e['tipo'] for e in es if e['estado'] in ('detectado','confirmado') and not e['evidencia_chave'].startswith('planilha_recebida:')}))
        ts=repo.db.execute('SELECT * FROM tentativas WHERE cnj=? ORDER BY id',(n,)).fetchall()
        ultima_tentativa=ts[-1]['quando'] if ts else None
        sucessos=[t['quando'] for t in ts if t['estado']=='concluida' or (t['dados_colhidos'] and t['motivo']=='historico_de_movimentacoes_parcial')]
        incertos='; '.join(sorted({e['tipo'] for e in es if e['estado']=='a_conferir'}))
        casos.append([f.nome, f.cnpj, formatar_cnj(n), vals.get('Tribunal') or next((e.dados.get('tribunal') for e in externo),None),
            campos.get('classe') or vals.get('Classe'), v['estado'], vals.get('Outras partes (principais)'),
            vals.get('Situação do acordo') or (base.aba if base else None),
            campos.get('situacao_texto'), campos.get('valor_da_causa_texto') or vals.get('Valor da causa (TJSP)'),
            data_djen, max(ultimas,default=None), djen[-1].estado if djen else 'nao_consultado',
            detalhe[-1].estado if detalhe else 'nao_consultado', tipos or None, fontes_faltantes or None,
            links[-1] if links else (base.hyperlinks.get('Consulta') if base else None), ultima_tentativa,
            max(sucessos,default=None),'; '.join(sorted({m['tipo'] for m in mudancas if m['cnj']==n})) or None,
            incertos or None,'Ordem dos atos a conferir' if any(e['data_ato'] is None for e in es) else None])
    if numeros is None:
        for r in repo.importados():
            if r.pendencias:
                casos.append([fundos[r.fundo_id].nome if r.fundo_id in fundos else 'Fundo não identificado',
                    r.valores.get('CNPJ do fundo'),r.processo_original,r.valores.get('Tribunal'),r.valores.get('Classe'),
                    'pendente',r.valores.get('Outras partes (principais)'),r.valores.get('Situação do acordo'),None,None,None,None,
                    'nao_consultado','nao_consultado',None,'; '.join(r.pendencias)+f' ({r.aba}, linha {r.linha})',None,None,None,None,None,None])
    evrows = []
    evidmap = {e.fonte+':'+e.chave+':'+e.versao:e for e in fontes}
    ids_atuais={e['id'] for e in eventos}
    historico=[]
    for row in repo.db.execute('SELECT registro FROM eventos'):
        e=json.loads(row[0])
        if e['id'] not in ids_atuais and (numeros is None or e['cnj'] in numeros):
            historico.append({**e,'estado':'substituido_ou_cancelado'})
    for e in eventos+historico:
        evidence = evidmap.get(e['evidencia_chave']+':'+e['evidencia_versao'])
        evrows.append([formatar_cnj(e['cnj']),e['tipo'],e['estado'],e['data_ato'],e['data_publicacao'],
            e['trecho'],e['evidencia_chave'],evidence.dados.get('url') if evidence else None,
            e.get('revisao_motivo'),e['id'],'Atual' if e['id'] in ids_atuais else 'Histórico'])
    coverage = [[q.fonte,q.fundo_id,q.parametros.get('nomeParte') or q.parametros.get('numeroProcesso') or q.parametros.get('cnj'),
                 str(q.inicio) if q.inicio else None,str(q.fim) if q.fim else None,q.estado,q.cursor,q.motivo]
                for q in consultas if numeros is None or not (q.parametros.get('numeroProcesso') or q.parametros.get('cnj'))
                or (q.parametros.get('numeroProcesso') or q.parametros.get('cnj')) in numeros]
    resumo = []
    for f in fundos.values():
        rows = [r for r in casos if r[0] == f.nome]
        nums = {r[2] for r in rows}
        resumo.append([f.nome,f.cnpj,len(rows),sum(r[5] in ('nominal','documental') for r in rows),
            sum(r[12]=='concluida' for r in rows),sum(r[15] is not None for r in rows),
            len({e[0] for e in evrows if e[0] in nums and e[1]=='acordo_homologado' and e[2] in ('detectado','confirmado')})])
    resumo.append(['TOTAL — processos distintos',None,len({r[2] for r in casos}),
        len({r[2] for r in casos if r[5] in ('nominal','documental')}),len({r[2] for r in casos if r[12]=='concluida'}),
        len({r[2] for r in casos if r[15]}),len({e[0] for e in evrows if e[1]=='acordo_homologado' and e[2] in ('detectado','confirmado')})])
    for r in repo.importados():
        if r.pendencias: coverage.append(['planilha_recebida',r.fundo_id,f'{r.aba}:{r.linha}',None,None,'pendente',None,'; '.join(r.pendencias)])
    return {'Resumo':(['Fundo','CNPJ','Processos na seleção','Vínculos nominais/documentais','Consulta DJEN concluída',
                      'Com pendências de cobertura','Processos com sinal de homologação'],resumo),
        'Casos':(['Fundo','CNPJ','Processo','Tribunal da fonte','Classe','Identidade do fundo','Outras partes recebidas — papéis a conferir',
            'Classificação recebida','Situação informada pelo tribunal','Valor da causa — não é saldo','Última publicação coletada',
            'Última coleta de evidência externa','Consulta DJEN','Consulta de detalhe','Sinais externos','Pendências','Consulta',
            'Última tentativa','Última consulta com dados ou ausência confirmada','Mudanças da rodada','Sinais a conferir','Cronologia'],casos),
        'Eventos':(['Processo','Tipo','Estado da leitura','Data do ato','Data da publicação/fonte','Trecho','Evidência','Link','Revisão','ID','Vigência'],evrows),
        'Cobertura':(['Fonte','Fundo','Consulta','Início','Fim','Estado','Próxima página','Motivo'],coverage)}


def exportar(repo, rodada_id, destino, numeros=None):
    destino = Path(destino)
    destino.mkdir(parents=True,exist_ok=True)
    dados = linhas_relatorio(repo,numeros)
    notas_path = destino/'conferencia_assistida.json'
    if notas_path.exists():
        nomes = {f.id:f.nome for f in ler_cadastro()}
        notas = {(nomes[n['fundo']],formatar_cnj(n['cnj'])):n for n in json.loads(notas_path.read_text(encoding='utf-8'))}
        head, rows = dados['Casos']
        head.append('Conferência assistida — trechos selecionados')
        for row in rows:
            nota = notas.get((row[0],row[2]))
            row.append(f"{nota['conclusao']}: {nota['nota']}" if nota else None)
    wb = Workbook()
    wb.remove(wb.active)
    for name, (head, rows) in dados.items():
        s = wb.create_sheet(name)
        s.append(head)
        for row in rows:
            s.append(row)
        s.freeze_panes = 'C2' if name == 'Casos' else 'A2'
        s.auto_filter.ref = s.dimensions
        for c in s[1]:
            c.fill = PatternFill('solid',fgColor='173D50')
            c.font = Font(color='FFFFFF',bold=True,size=11)
            c.alignment = Alignment(wrap_text=True,vertical='center')
        s.row_dimensions[1].height = 44
        for j,h in enumerate(head,1):
            s.column_dimensions[get_column_letter(j)].width = 85 if h.startswith('Conferência') else (75 if h=='Trecho' else (42 if any(x in h for x in ('Pendência','Classificação','partes','Fundo')) else 25))
        for row in s.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value,str):
                    c.data_type = 's'
                    if c.value.startswith('https://'):
                        c.hyperlink = c.value
                        c.font = Font(color='12658B',underline='single')
                c.alignment = Alignment(vertical='top',wrap_text=True)
                if c.row % 2 == 0:
                    c.fill = PatternFill('solid',fgColor='EFF5F7')
            s.row_dimensions[row[0].row].height = 110 if name == 'Eventos' or (name == 'Casos' and notas_path.exists()) else 60
        s.sheet_properties.pageSetUpPr.fitToPage = True
        s.print_options.horizontalCentered = True
        s.print_title_rows = '1:1'
    path = destino/'rastreamento.xlsx'
    wb.save(path)
    texto = ['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Piloto dos fundos NPL</title>',
             '<style>body{font:15px/1.5 system-ui;color:#193341;margin:32px}table{border-collapse:collapse;width:100%;margin-bottom:30px}th,td{border:1px solid #d8e1e6;padding:9px;text-align:left;vertical-align:top}th{background:#173d50;color:white}tr:nth-child(even){background:#eff5f7}td{overflow-wrap:anywhere}h1{font-size:28px}small{color:#526876}.scroll{overflow:auto}</style>',
             '<h1>Rastreamento dos fundos NPL</h1><p>Seleção e evidências do piloto. Sinais automáticos precisam de conferência. Consulta concluída indica o alcance daquela fonte, não os autos completos.</p>',
             '<p>As classificações recebidas foram preservadas. Os indicadores contam processos, não acordos ou dívidas distintos. Valor da causa não representa saldo atual.</p>']
    if notas_path.exists():
        texto.append('<p><strong>Conferência assistida:</strong> a última coluna de Casos registra a leitura de trechos selecionados de cada caso. Não é auditoria dos autos completos nem confirmação humana dos eventos. As ressalvas não alteram automaticamente os sinais extraídos.</p>')
    for name,(head,rows) in dados.items():
        texto.append(f'<h2>{escape(name)}</h2><div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(h)+'</th>' for h in head)+'</tr></thead><tbody>')
        for row in rows:
            cells=[]
            for v in row:
                val = '' if v is None else str(v)
                cells.append('<td>'+('<a href="'+escape(val,quote=True)+'">Abrir fonte</a>' if val.startswith('https://') else escape(val))+'</td>')
            texto.append('<tr>'+''.join(cells)+'</tr>')
        texto.append('</tbody></table></div>')
    (destino/'relatorio.html').write_text(''.join(texto)+'</html>',encoding='utf-8')
    return path
