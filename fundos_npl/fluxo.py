import json
from collections import Counter
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path
from .cadastro import ler_cadastro
from .descoberta import coletar, consultas_processos, planejar_buscas
from .entrada import ler_planilha, selecionar_piloto
from .estado import Repositorio, agora, digest, serializar
from .eventos import processar_eventos, eventos_atuais
from .fontes.djen import FonteDjen
from .fontes.esaj import FonteEsaj, rotear
from .modelos import Consulta, Parte
from .identidade import vincular_fundo
from .relatorio import exportar


def salvar_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
    tmp.replace(path)


def planejar_atualizacao(repo, hoje):
    ultima=repo.db.execute('SELECT valor FROM metadados WHERE chave="reconciliacao_90"').fetchone()
    mensal=not ultima or (hoje-date.fromisoformat(ultima[0])).days>=30
    qs=[q for q in repo.consultas_pendentes() if q.fonte=='djen']
    ciclo=repo.db.execute('SELECT valor FROM metadados WHERE chave="ciclo_90"').fetchone()
    if mensal or ciclo:
        mensal=True
        if ciclo:
            for data in json.loads(ciclo[0]):
                for k in ('inicio','fim'): data[k]=date.fromisoformat(data[k]) if data[k] else None
                qs.append(Consulta(**data))
        else:
            inicio=hoje-timedelta(days=90)
            novos=list(planejar_buscas(ler_cadastro(),inicio,hoje-timedelta(days=1)))
            nums=[r[0] for r in repo.db.execute('SELECT DISTINCT cnj FROM vinculos')]
            novos+=list(consultas_processos(nums,inicio,hoje-timedelta(days=1)))
            with repo.db: repo.db.execute('INSERT OR REPLACE INTO metadados VALUES (?,?)',('ciclo_90',serializar([asdict(q) for q in novos])))
            qs+=novos
    qs+=list(planejar_buscas(ler_cadastro(),hoje-timedelta(days=7),hoje-timedelta(days=1)))
    # Per-case incremental windows advance only after the previous window completes.
    if not mensal:
        for n, in repo.db.execute('SELECT DISTINCT cnj FROM vinculos'):
            anteriores=[q for q in repo.consultas() if q.parametros.get('numeroProcesso')==n]
            if any(q.estado!='concluida' for q in anteriores): continue
            qs+=list(consultas_processos([n],hoje-timedelta(days=7),hoje-timedelta(days=1)))
    existentes={q.chave:q for q in repo.consultas()}
    resultado=tuple(existentes.get(q.chave,q) for q in {x.chave:x for x in qs}.values())
    for q in resultado:
        if q.chave not in existentes: repo.salvar_pagina(q,(),b'')
    return resultado,mensal


def registrar_comparacao(repo, rodada_id):
    snapshot={}
    for e in repo.evidencias_atuais():
        if not e.cnj:
            continue
        item=snapshot.setdefault(e.cnj,{'documentos':{},'tipos':[],'situacao':None,'fundos':[]})
        item['documentos'][e.fonte+':'+e.chave]=e.versao
        if e.fonte=='esaj' and not e.cancelada:
            item['situacao']=e.dados.get('campos',{}).get('situacao_texto')
    for e in eventos_atuais(repo):
        if e['estado']!='invalidado' and not e['evidencia_chave'].startswith('planilha_recebida:'):
            snapshot.setdefault(e['cnj'],{'documentos':{},'tipos':[],'situacao':None,'fundos':[]})['tipos'].append(e['tipo'])
            snapshot[e['cnj']].setdefault('evidencias_eventos',{}).setdefault(e['tipo'],[]).append(e['evidencia_chave']+':'+e['evidencia_versao'])
    for v in repo.db.execute('SELECT fundo,cnj FROM vinculos'):
        snapshot.setdefault(v['cnj'],{'documentos':{},'tipos':[],'situacao':None,'fundos':[]})['fundos'].append(v['fundo'])
    for item in snapshot.values():
        item['tipos']=sorted(set(item['tipos']))
        item['fundos']=sorted(set(item['fundos']))
    anterior=repo.db.execute('SELECT valor FROM metadados WHERE chave="snapshot"').fetchone()
    old=json.loads(anterior[0]) if anterior else {}
    mudancas=[]
    if anterior:
        for n,item in snapshot.items():
            prev=old.get(n)
            if prev is None:
                mudancas.append({'cnj':n,'tipo':'processo_descoberto'})
                prev={'fundos':[],'documentos':{},'tipos':[],'situacao':None}
            if set(item['fundos'])-set(prev['fundos']):
                mudancas.append({'cnj':n,'tipo':'novo_vinculo'})
            for k,v in item['documentos'].items():
                if k not in prev['documentos']:
                    if k.startswith('djen:'): mudancas.append({'cnj':n,'tipo':'nova_publicacao','evidencia':k})
                elif prev['documentos'][k]!=v:
                    mudancas.append({'cnj':n,'tipo':'retificacao','evidencia':k})
            for tipo,evids in item.get('evidencias_eventos',{}).items():
                novas=set(evids)-set(prev.get('evidencias_eventos',{}).get(tipo,[]))
                if novas: mudancas.append({'cnj':n,'tipo':'evidencia_de_evento','evento':tipo,'evidencias':sorted(novas)})
            if item['situacao']!=prev['situacao']:
                mudancas.append({'cnj':n,'tipo':'mudanca_de_situacao'})
    resultado={'rodada':rodada_id,'carga_inicial':anterior is None,'mudancas':mudancas}
    with repo.db:
        repo.db.execute('INSERT OR REPLACE INTO metadados VALUES (?,?)',('snapshot',serializar(snapshot)))
        repo.db.execute('INSERT OR REPLACE INTO metadados VALUES (?,?)',('comparacao',serializar(resultado)))
    return resultado


def selecionar_fila_detalhes(casos, limite=100):
    from collections import defaultdict, deque
    from itertools import groupby
    def ordenar(cs):
        saida=[]
        cs=sorted(cs,key=lambda c:(c.get('ultima_consulta') or '',c.get('ultima_tentativa') or '',c['cnj']))
        for _,grupo in groupby(cs,key=lambda c:(c.get('ultima_consulta') or '',c.get('ultima_tentativa') or '')):
            fundos=defaultdict(deque)
            for c in grupo: fundos[c['fundo']].append(c)
            while any(fundos.values()):
                for f in sorted(fundos):
                    if fundos[f]: saida.append(fundos[f].popleft())
        return saida
    antigos=ordenar(c for c in casos if not c.get('adiado'))
    novos=ordenar(c for c in casos if c.get('novo') and not c.get('adiado'))
    escolhidos = {}
    for fila,cota in ((antigos,limite//2),(novos,limite-limite//2),(antigos,limite)):
        adicionados = 0
        for c in fila:
            if c['cnj'] in escolhidos:
                continue
            escolhidos[c['cnj']] = c
            adicionados += 1
            if adicionados >= cota or len(escolhidos)>=limite:
                break
        if len(escolhidos)>=limite:
            break
    return tuple(escolhidos.values())


def detalhes(repo, numeros, fonte, rodada_id, progresso=None):
    bloqueada = None
    concluido = 0
    for i,n in enumerate(dict.fromkeys(numeros),1):
        q = Consulta(digest(['detalhe',rodada_id,n]), 'esaj', None, {'cnj':n},None,None,None,'pendente',None)
        anterior = next((x for x in repo.consultas() if x.chave==q.chave),None)
        if anterior and anterior.estado=='concluida':
            concluido+=1
            continue
        if rotear(n) != 'esaj':
            repo.salvar_pagina(replace(q,estado='parcial',motivo='sem_conector_detalhe_para_este_tribunal_ou_instancia'),(),b'')
            continue
        if bloqueada:
            repo.salvar_pagina(replace(q,estado='bloqueada',motivo='fonte_suspensa: '+bloqueada),(),b'')
            continue
        page = fonte.consultar(n)
        repo.salvar_pagina(replace(q,estado=page.estado,motivo=page.motivo),page.evidencias,page.bruto)
        if page.estado == 'concluida':
            concluido+=1
        if page.estado == 'bloqueada':
            bloqueada = page.motivo or 'bloqueada'
        if progresso:
            progresso(f'Detalhe {i}/{len(numeros)}: {page.estado} {page.motivo or ""}')
    return concluido


def rodar_piloto(planilha, pasta, djen=None, esaj=None, hoje=None, descobrir=True, progresso=None):
    pasta, hoje = Path(pasta), hoje or date.today()
    repo = Repositorio(pasta/'dados'/'rastreamento.sqlite')
    entrada = ler_planilha(Path(planilha),ler_cadastro())
    resultado_importacao = repo.importar(entrada)
    amostra = selecionar_piloto(entrada.registros,10)
    numeros = [r.cnj for r in amostra]
    rodada_id = 'piloto_50_' + entrada.arquivo_sha256[:10] + '_' + hoje.isoformat()
    saida = pasta/'saida'/rodada_id
    selecao = {'arquivo_sha256':entrada.arquivo_sha256,'criterio':'10 por fundo, recente com diversidade de situação, tribunal e classe',
               'selecionados':[asdict(r) for r in amostra]}
    salvar_json(saida/'selecao.json',selecao)
    djen = djen or FonteDjen()
    esaj = esaj or FonteEsaj()
    def log(q,page,stats):
        if progresso:
            progresso(f'DJEN {stats["requisicoes"]}: {q.fundo_id or "processo do piloto"}, {len(page.evidencias)} publicações, {page.estado}')
    descoberta = {}
    if descobrir:
        descoberta = coletar(planejar_buscas(ler_cadastro(),hoje-timedelta(days=7),hoje-timedelta(days=1)),djen,repo,100,log)
    qs = consultas_processos(numeros)
    coleta = coletar(qs,djen,repo,300,log)
    detalhes(repo,numeros,esaj,rodada_id,progresso)
    processar_eventos(repo)
    comparacao=registrar_comparacao(repo,rodada_id)
    excel = exportar(repo,rodada_id,saida,set(numeros))
    consultas = repo.consultas()
    keys = {q.chave for q in qs}
    cq = [q for q in consultas if q.chave in keys]
    dq = [q for q in consultas if q.chave in {digest(['detalhe',rodada_id,n]) for n in numeros}]
    summary = {'rodada':rodada_id,'gerado_em':agora(),'selecionados':len(amostra),
        'por_fundo':dict(Counter(r.fundo_id for r in amostra)), 'importacao':resultado_importacao,
        'descoberta':descoberta,'requisicoes_djen':coleta['requisicoes'],
        'consultas_djen_concluidas':sum(q.estado=='concluida' for q in cq),
        'consultas_djen_pendentes':sum(q.estado!='concluida' for q in cq),
        'detalhes_concluidos':sum(q.estado=='concluida' for q in dq),
        'detalhes_pendentes':sum(q.estado!='concluida' for q in dq),
        'motivos_detalhes':dict(Counter(q.motivo for q in dq if q.motivo)),
        'planilha':str(excel.resolve()),'relatorio_html':str((saida/'relatorio.html').resolve()),
        'comparacao':comparacao,'revisao':'Classificações automáticas; revisão das evidências separada.'}
    salvar_json(saida/'resumo.json',summary)
    with repo.db:
        repo.db.execute('INSERT OR REPLACE INTO rodadas VALUES (?,?)',(rodada_id,serializar(summary)))
    repo.close()
    return summary
