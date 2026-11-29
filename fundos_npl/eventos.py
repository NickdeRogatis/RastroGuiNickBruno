import json
import re
from dataclasses import asdict, replace
from datetime import datetime
from .estado import agora, digest, serializar
from .identidade import normalizar
from .modelos import Evento

VERSAO = '3'
PADROES = {
    'acordo_homologado': r'\b(?:homologo|homologa-se)\b.{0,160}\b(?:acordo|transacao|composicao)\b|\bhomologad[oa]s?\b.{0,45}\b(?:acordo|transacao|composicao)\b',
    'acordo_noticiado': r'(?:celebraram|celebrado|firmado|noticiad[oa]).{0,70}\bacordo\b|\bacordo\b.{0,40}(?:celebrado|firmado|entabulado)',
    'tratativa': r'\btratativas\b|negociacao.{0,40}acordo',
    'suspensao_por_acordo': r'\bsuspend\w*\b.{0,140}\bacordo\b|\bacordo\b.{0,100}\bsuspend\w*\b',
    'descumprimento': r'\bdescumprimento\b.{0,50}\bacordo\b|\bacordo\b.{0,50}\b(?:descumprido|inadimplido)\b',
    'pagamento_parcial': r'\bpagamento parcial\b',
    'quitacao_confirmada': r'\b(?:comprovad[oa]|efetuad[oa]|realizad[oa]).{0,40}pagamento integral\b|\bquitacao integral\b|\bextint\w*.{0,60}(?:pelo pagamento|pela satisfacao)',
    'penhora': r'\b(?:defiro|determin\w*|efetivad[oa]|realizad[oa]).{0,50}\bpenhora\b|\bbem penhorado\b',
    'pesquisa_patrimonial_negativa': r'\bnao (?:foram )?(?:localizados|encontrados) bens\b|\b(?:sisbajud|bloqueio|pesquisa patrimonial).{0,60}(?:negativo|negativa|infrutifero)',
    'cessao': r'\bcessao de credito\b|\bcessionari[oa]\b',
    'arquivamento': r'\barquivem-se\b|\bautos arquivados\b|\bremetidos ao arquivo\b',
    'extincao': r'\bjulgo extint[oa]\b|\bextinta a execucao\b',
}


def classificar(evidencia, regra_versao=VERSAO):
    if evidencia.cancelada or not evidencia.cnj:
        return ()
    trechos = []
    if evidencia.fonte in ('esaj','esaj_tentativa'): return ()
    trechos.append((evidencia.dados.get('texto') or '', evidencia.dados.get('data_ato')))
    encontrados = {}
    for texto, data in trechos:
        for frase in re.split(r'(?<=[.!?])\s+', texto):
            n = normalizar(frase)
            data_frase=data
            datas=re.findall(r'(?:decisao|sentenca|despacho|ato)\s+(?:proferid[oa]\s+)?(?:em|de)\s+(\d{2}/\d{2}/\d{4})',n)
            if data_frase is None and len(set(datas))==1:
                try: data_frase=datetime.strptime(datas[0],'%d/%m/%Y').date().isoformat()
                except ValueError: pass
            for tipo, padrao in PADROES.items():
                match = re.search(padrao, n)
                if not match:
                    continue
                if tipo == 'acordo_noticiado' and re.search(PADROES['descumprimento'], n):
                    continue
                contexto = n[max(0,match.start()-180):match.end()+180]
                incerto = bool(re.search(r'\b(?:jurisprudencia|ementa|precedente|terceiros|outro processo|eventual|hipotese)\b', n))
                antes=n[max(0,match.start()-100):match.start()]
                incerto |= bool(re.search(r'\b(?:caso haja|caso ocorra|se houver|se ocorrer|na hipotese de|nao houve|nao ocorreu|nao comprovado)\b',antes))
                # Ordens condicionais e descrições de possibilidades não provam a ocorrência.
                incerto |= bool(re.search(r'\b(?:decorrido o prazo|no silencio|nada sendo|desde que|pode ocorrer|e legitimo que|sera|seria)\b',antes))
                if tipo not in ('pesquisa_patrimonial_negativa',):
                    incerto |= bool(re.search(r'\bnao\s+(?:(?:foi|foram|se|restou)\s+)?(?:homolog\w*|defir\w*|comprov\w*|realiz\w*|efetiv\w*)', contexto))
                if tipo == 'cessao':
                    incerto |= bool(re.search(r'\bnao ha\b.{0,100}\b(?:documento|prova|comprovacao)\b',antes))
                if tipo in ('quitacao_confirmada','pagamento_parcial','acordo_homologado','penhora','cessao'):
                    pedido=bool(re.search(r'\b(?:para comprovar|requer|requerem|requerimento|pedido de|peticao de|intime-se para|que seja)\b', contexto))
                    decisao=tipo=='acordo_homologado' and bool(re.search(r'\b(?:homologo|homologa-se)\b',n[match.start():match.end()]))
                    incerto |= pedido and not decisao
                estado = 'a_conferir' if incerto or evidencia.fonte == 'planilha_recebida' else 'detectado'
                chave = [evidencia.fonte, evidencia.chave, evidencia.versao, regra_versao, tipo, frase, data_frase]
                evento = Evento(digest(chave), evidencia.fonte + ':' + evidencia.chave, evidencia.versao,
                    regra_versao, evidencia.cnj, tipo, data_frase, evidencia.dados.get('data_publicacao'), frase.strip(), estado)
                encontrados[evento.id] = evento
    return tuple(encontrados.values())


def identidade_revisao(evento):
    return digest([evento['evidencia_chave'],evento['evidencia_versao'],evento['tipo'],normalizar(evento['trecho'])])


def processar_eventos(repo, regra_versao=VERSAO):
    n = 0
    with repo.db:
        for e in repo.evidencias_atuais():
            revisada = repo.db.execute('SELECT count(*) FROM evidencias WHERE fonte=? AND chave=?', (e.fonte,e.chave)).fetchone()[0] > 1
            for evento in classificar(e, regra_versao):
                if revisada:
                    evento = replace(evento, estado='a_conferir')
                repo.db.execute('INSERT OR REPLACE INTO eventos VALUES (?,?,?,?,?)',
                    (evento.id,e.fonte,e.chave,e.versao,serializar(asdict(evento))))
                n += 1
        repo.db.execute('INSERT OR REPLACE INTO metadados VALUES (?,?)', ('regra_ativa',regra_versao))
    return n


def eventos_atuais(repo, numeros=None):
    atuais = {(e.fonte,e.chave,e.versao) for e in repo.evidencias_atuais() if not e.cancelada}
    versao = repo.db.execute('SELECT valor FROM metadados WHERE chave="regra_ativa"').fetchone()
    revisoes = {r['identidade']:r for r in repo.db.execute('SELECT * FROM revisoes')}
    eventos = []
    for r in repo.db.execute('SELECT * FROM eventos'):
        e = json.loads(r['registro'])
        if (r['fonte'],r['chave'],r['versao']) not in atuais or (versao and e['regra_versao'] != versao[0]):
            continue
        if numeros is not None and e['cnj'] not in numeros:
            continue
        if (rev := revisoes.get(identidade_revisao(e))) is not None:
            e.update(estado=rev['decisao'],revisao_motivo=rev['motivo'],revisado_em=rev['data'])
        eventos.append(e)
    return sorted(eventos, key=lambda e:(e['cnj'],e['data_ato'] or e['data_publicacao'] or '',e['tipo']))


def revisar(repo, evento_id, decisao, motivo):
    if decisao not in ('confirmado','invalidado','a_conferir') or not motivo.strip():
        raise ValueError('Informe decisão e motivo da revisão')
    r = repo.db.execute('SELECT registro FROM eventos WHERE id=?', (evento_id,)).fetchone()
    if r is None:
        raise ValueError('Evento não localizado')
    with repo.db:
        ident=identidade_revisao(json.loads(r[0]))
        repo.db.execute('INSERT INTO revisoes_historico (identidade,decisao,motivo,data) VALUES (?,?,?,?)',(ident,decisao,motivo,agora()))
        repo.db.execute('INSERT OR REPLACE INTO revisoes VALUES (?,?,?,?)',
            (ident,decisao,motivo,agora()))
