from collections import deque
import json
from dataclasses import replace
from datetime import date, timedelta
from .cadastro import ler_cadastro
from .estado import digest
from .identidade import vincular_fundo
from .modelos import Consulta, Parte


def planejar_buscas(fundos, inicio, fim, contratos=None):
    if inicio > fim:
        raise ValueError('Início posterior ao fim')
    qs = []
    cursor = inicio
    while cursor <= fim:
        seguinte = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        ultimo = min(fim, seguinte - timedelta(days=1))
        for f in fundos:
            for v in f.variantes:
                if v.validada:
                    params = {'nomeParte':v.texto, 'itensPorPagina':100}
                    qs.append(Consulta(digest([f.id, params, str(cursor), str(ultimo)]), 'djen', f.id,
                                       params, cursor, ultimo, None, 'pendente', None))
        cursor = ultimo + timedelta(days=1)
    return tuple(qs)


def consultas_processos(numeros, inicio=None, fim=None):
    return tuple(Consulta(digest(['cnj',n,str(inicio),str(fim)]), 'djen', None,
        {'numeroProcesso':n,'itensPorPagina':100}, inicio, fim, None, 'pendente', None)
        for n in dict.fromkeys(numeros))


def coletar(consultas, fonte, repositorio, limite_requisicoes=500, progresso=None):
    anteriores = {q.chave:q for q in repositorio.consultas()}
    fila = deque(anteriores.get(q.chave, q) for q in consultas if anteriores.get(q.chave, q).estado != 'concluida')
    stats = {'requisicoes':0, 'evidencias':0, 'concluidas':0, 'pendentes':0}
    vistos = {}
    fundos = ler_cadastro()
    subdivisoes = {}
    while fila and stats['requisicoes'] < limite_requisicoes:
        q = fila.popleft()
        if q.estado=='concluida': continue
        filhos_salvos=[r[0] for r in repositorio.db.execute('SELECT filho FROM subdivisoes WHERE pai=?',(q.chave,))]
        if filhos_salvos:
            existentes={x.chave:x for x in repositorio.consultas()}
            subdivisoes[q.chave]=(q,filhos_salvos)
            fila.extend(existentes[k] for k in filhos_salvos if k in existentes and existentes[k].estado!='concluida')
            continue
        page = fonte.consultar(q)
        stats['requisicoes'] += 1
        ids = tuple(e.chave for e in page.evidencias)
        assinatura = digest(ids) if ids else None
        anteriores_paginas={r[0] for r in repositorio.db.execute('SELECT assinatura FROM paginas WHERE consulta=? AND cursor!=?',(q.chave,str(q.cursor or 1)))}
        repetida = assinatura and (assinatura in vistos.setdefault(q.chave, set()) or assinatura in anteriores_paginas)
        if assinatura:
            vistos[q.chave].add(assinatura)
        if repetida:
            page = replace(page, estado='parcial', motivo='pagina_repetida', proximo_cursor=q.cursor)
        if q.fonte=='esaj_lista' and page.estado=='concluida':
            lidos=set(ids)
            for r in repositorio.db.execute('SELECT ids FROM paginas WHERE consulta=?',(q.chave,)):
                lidos.update(json.loads(r[0]))
            if page.total is None or len(lidos)!=page.total:
                page=replace(page,estado='parcial',motivo='total_da_lista_nao_reconciliado')
        novo = replace(q, cursor=page.proximo_cursor, estado=page.estado, motivo=page.motivo)
        repositorio.salvar_pagina(novo, page.evidencias, page.bruto, None if repetida else str(q.cursor or 1))
        stats['evidencias'] += len(page.evidencias)
        if progresso:
            progresso(q, page, stats)
        if novo.motivo=='limite_de_volume' and q.inicio and q.fim and q.inicio < q.fim:
            meio=q.inicio+(q.fim-q.inicio)//2
            filhos=[]
            for a,b in ((q.inicio,meio),(meio+timedelta(days=1),q.fim)):
                filho=replace(q,chave=digest([q.chave,str(a),str(b)]),inicio=a,fim=b,cursor=None,estado='pendente',motivo=None)
                filhos.append(filho.chave)
                repositorio.salvar_pagina(filho,(),b'')
                with repositorio.db: repositorio.db.execute('INSERT OR IGNORE INTO subdivisoes VALUES (?,?)',(q.chave,filho.chave))
                fila.append(anteriores.get(filho.chave,filho))
            subdivisoes[q.chave]=(q,filhos)
        if novo.estado == 'concluida':
            stats['concluidas'] += 1
        elif novo.estado == 'parcial' and novo.cursor and not novo.motivo:
            fila.append(novo)
        if novo.estado == 'bloqueada':
            for resto in fila:
                repositorio.salvar_pagina(replace(resto,estado='bloqueada',motivo='fonte_suspensa: '+str(novo.motivo)), (), b'')
            fila.clear()
    for q in fila:
        repositorio.salvar_pagina(replace(q, estado='parcial', motivo='orcamento_da_rodada'), (), b'')
    # A parent interval is complete only when every subdivision has completed.
    for _,(pai,filhos) in reversed(list(subdivisoes.items())):
        estados={x.chave:x.estado for x in repositorio.consultas()}
        if all(estados.get(k)=='concluida' for k in filhos):
            repositorio.salvar_pagina(replace(pai,estado='concluida',cursor=None,motivo='intervalo_subdividido'),(),b'')
    stats['pendentes'] = sum(q.estado != 'concluida' for q in repositorio.consultas() if q.chave in {x.chave for x in consultas})
    return stats
