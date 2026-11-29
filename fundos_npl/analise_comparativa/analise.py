"""Leitura offline e comparação descritiva. Nenhuma decisão de investimento."""
import hashlib
import json
import math
import re
import sqlite3
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median

from ..cadastro import ler_cadastro
from ..identidade import normalizar, contem, normalizar_cnj, formatar_cnj, vincular_fundo
from ..modelos import Parte

VERSAO = '2'
LOCALIZADA = 'Localizada'
SEM_MENCAO = 'Sem menção localizada'
SEM_MATERIAL = 'Sem material externo'
SINAIS = {
    'cessao_vinculada': 'Relato de cessão ligado ao nome do fundo',
    'garantia_mencao': 'Menção a garantia real/fiduciária',
    'penhora_sinal': 'Sinal de penhora no processo',
    'pesquisa_negativa': 'Sinal de pesquisa patrimonial negativa',
    'acordo_sinal': 'Sinal de homologação de acordo',
    'pagamento_sinal': 'Sinal de pagamento integral',
    'descumprimento_sinal': 'Sinal de descumprimento de acordo',
}
DUVIDA = re.compile(r'\b(?:jurisprudencia|ementa|precedente|outro processo|processo de terceiros|'
    r'caso haja|caso seja|se houver|se ocorrer|desde que|pode ocorrer|seria|sera|eventual|'
    r'no silencio|decorrido o prazo|na hipotese|nao houve|nao ha|nao comprovad\w*|'
    r'nao (?:foi |foram |se )?(?:homolog\w*|realiz\w*|comprov\w*|cedid\w*)|'
    r'caso\b.{0,100}\b(?:tenha|seja|reste|resulte|venha))\b')
PEDIDO = re.compile(r'\b(?:requer|requerem|requerimento|pedido|peticao|postula|pleiteia|que seja|para comprovar)\b')
INSTRUMENTOS = {
    'Cédula de crédito bancário': r'\bcedula de credito bancario\b|\bccb\b',
    'Nota promissória': r'\bnotas? promissorias?\b',
    'Duplicata': r'\bduplicatas?\b',
    'Cheque': r'\bcheques?\b',
    'Contrato bancário': r'\bcontratos? (?:bancarios?|de emprestimo|de financiamento)\b',
    'Crédito judicial / precatório': r'\bprecatorios?\b|\bcredito judicial\b',
}
BANCOS = {'Banco do Brasil':r'\bbanco do brasil\b','Itaú':r'\bitau\b','Bradesco':r'\bbradesco\b',
          'Santander':r'\bsantander\b','Caixa':r'\bcaixa economica\b','Banco Original':r'\bbanco original\b',
          'HSBC':r'\bhsbc\b','Banco Safra':r'\bbanco safra\b','Banco Votorantim':r'\bbanco votorantim\b'}


def valor_brl(valor):
    if isinstance(valor, (int,float)) and not isinstance(valor,bool):
        return float(valor) if math.isfinite(valor) and valor >= 0 else None
    s=str(valor or '').strip().replace('\u00a0',' ')
    if not re.fullmatch(r'(?:R\$\s*)?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{2})?',s):
        return None
    return float(re.sub(r'R\$|\s|\.', '',s).replace(',','.'))


def data_iso(valor):
    try: return date.fromisoformat(str(valor)[:10]).isoformat()
    except (ValueError,TypeError): return None


def extrair_sinais(texto, termos):
    saida=[]
    nomes='(?:'+'|'.join(re.escape(normalizar(t)) for t in termos if normalizar(t))+')'
    denominacao=r'(?:cf|fidc|fundo|de|investimento|em|direitos|creditorios|nao|padronizados?|multissegmentos|responsabilidade|limitada|ltda\.?)'
    nome_legal=rf'(?:{denominacao}\s+){{0,20}}{nomes}(?:\s+{denominacao}){{0,20}}'
    # Relação textual explícita de adquirente/cessionário; proximidade não basta.
    vinculo_cessao=re.compile(
        rf'\bcedid[oa]s?\s+(?:(?:seu|seus|o|os)\s+creditos?\s+)?(?:ao|a|aos|as)\s+{nome_legal}(?!\w)|'
        rf'\bcessionari[oa]\s+{nome_legal}(?!\w)|'
        rf'\b{nome_legal}\s+(?:e|figura como)\s+(?:o |a )?cessionari[oa]\b|'
        rf'\blegitimidade\s+(?:da|do)\s+{nome_legal}\s+para exercer.{{0,80}}?credito cedido\b'
    ) if termos else None
    data_instrumento=re.compile(
        r'\bcessao(?:\s+(?:de|do|dos)\s+creditos?)?\s*,?\s*'
        r'(?:(?:foi|fora)\s+)?(?:firmad[oa]|celebrad[oa]|datad[oa]|formalizad[oa])\s+em\s+(\d{2}/\d{2}/\d{4})')
    for paragrafo in re.split(r'\n+|(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚ])',texto or ''):
        original=' '.join(paragrafo.split())
        n=normalizar(original)
        if not n: continue
        def adicionar(campo,valor,match,qualificacao='Menção textual; contexto a conferir'):
            inicio=max(0,match.start()-280)
            fim=min(len(original),match.end()+350)
            saida.append({'campo':campo,'valor':valor,'trecho':original[inicio:fim],
                          'qualificacao':qualificacao})
        cessao=re.search(r'\bcessao (?:de |do )?credito|\bcessionari[oa]\b|\bcreditos?\b.{0,70}\bcedid[oa]s?\b',n)
        if cessao:
            adicionar('cessao_mencao','Cessão mencionada',cessao)
            for relacao in vinculo_cessao.finditer(n) if vinculo_cessao else []:
                contexto=n[max(0,relacao.start()-180):relacao.end()+80]
                if not DUVIDA.search(contexto) and not PEDIDO.search(contexto):
                    adicionar('cessao_vinculada',LOCALIZADA,relacao,'Relato nominal de cessão; aquisição e titularidade a validar')
            # A data refere-se à cessão mencionada no processo. Não atribui a compra ao fundo.
            for d in data_instrumento.finditer(n):
                contexto=n[max(0,d.start()-120):d.end()]
                if DUVIDA.search(contexto) or PEDIDO.search(contexto): continue
                try: valor=datetime.strptime(d[1],'%d/%m/%Y').date().isoformat()
                except ValueError: continue
                adicionar('data_cessao_candidata',valor,d,'Data de cessão no processo; vínculo com o fundo e instrumento a validar')
        for valor,padrao in INSTRUMENTOS.items():
            if m:=re.search(padrao,n): adicionar('instrumento_citado',valor,m)
        for valor,padrao in BANCOS.items():
            if m:=re.search(padrao,n): adicionar('banco_citado',valor,m,'Banco citado; não comprova ser cedente')
        padroes={
            'garantia_mencao':r'\bhipotec\w*\b|\balienacao fiduciaria\b|\bgarantia real\b',
            'penhora_sinal':r'\b(?:defiro|determino)\b.{0,70}\bpenhora\b|\bpenhora\b.{0,50}\b(?:realizada|efetivada)\b|\bbens? penhorad[oa]s?\b',
            'pesquisa_negativa':r'\bnao (?:foram )?(?:localizados|encontrados) bens\b|\b(?:sisbajud|pesquisa patrimonial)\b.{0,70}\b(?:negativ[oa]|infrutifer[oa])\b',
            'acordo_sinal':r'\b(?:homologo|homologa-se)\b.{0,160}\b(?:acordo|transacao|composicao)\b',
            'pagamento_sinal':r'\b(?:comprovad[oa]|realizad[oa]|efetuad[oa])\b.{0,60}\bpagamento integral\b',
            'descumprimento_sinal':r'\bdescumprimento\b.{0,50}\bacordo\b|\bacordo\b.{0,50}\b(?:descumprido|inadimplido)\b',
        }
        for campo,padrao in padroes.items():
            for m in re.finditer(padrao,n):
                contexto=n[max(0,m.start()-150):m.end()+100]
                if campo!='garantia_mencao' and DUVIDA.search(contexto): continue
                if campo in ('pagamento_sinal','penhora_sinal') and PEDIDO.search(contexto): continue
                adicionar(campo,LOCALIZADA,m,'Menção contextual' if campo=='garantia_mencao' else 'Sinal automático do processo; não comprova resultado do fundo')
    # Mesma menção repetida na mesma publicação não adiciona uma evidência independente.
    return list({(s['campo'],s['valor'],s['trecho']):s for s in saida}.values())


def momento_publicacao(data, referencia):
    d,r=data_iso(data),data_iso(referencia)
    if not d or not r: return 'Sem data comparável'
    return 'Antes da primeira menção' if d<r else ('Na mesma data' if d==r else 'Depois da primeira menção')


def familia_classe(classe):
    n=normalizar(classe or '')
    if not n: return 'Não informada'
    if 'fiscal' in n: return 'Execução fiscal'
    if any(p in n for p in ('agravo','apelacao','recurso')): return 'Recurso'
    if 'embargos' in n: return 'Embargos'
    if 'execucao' in n or 'cumprimento' in n: return 'Execução / cumprimento'
    if 'incidente' in n: return 'Incidente'
    return 'Conhecimento / outros'


def tribunal_cnj(cnj):
    ufs=['AC','AL','AP','AM','BA','CE','DF','ES','GO','MA','MT','MS','MG','PA','PB','PR','PE','PI','RJ','RN','RS','RO','RR','SC','SE','SP','TO']
    j,t=cnj[13],int(cnj[14:16])
    if j=='8' and 1<=t<=27: return 'TJ'+ufs[t-1]
    if j=='5': return f'TRT{t}'
    if j=='4': return f'TRF{t}'
    if j=='3': return 'STJ'
    return f'Justiça {j}, tribunal {t}'


def analisar(base, piloto):
    base,piloto=Path(base),Path(piloto)
    selecao=json.loads((piloto/'selecao.json').read_text(encoding='utf-8'))
    selecionados=selecao['selecionados']
    fundos=ler_cadastro()
    pares={(r['fundo_id'],normalizar_cnj(r['cnj'])) for r in selecionados}
    if len(pares)!=50 or len(selecionados)!=50 or Counter(r['fundo_id'] for r in selecionados)!={f.id:10 for f in fundos}:
        raise ValueError('A seleção deve conter 50 pares únicos, dez por fundo cadastrado.')
    leitura=sqlite3.connect(base.resolve().as_uri()+'?mode=ro',uri=True)
    db=sqlite3.connect(':memory:')
    try: leitura.backup(db)
    finally: leitura.close()
    db.row_factory=sqlite3.Row
    snapshot_sha=hashlib.sha256(db.serialize()).hexdigest()
    nums={n for f,n in pares}
    evids=[]
    for r in db.execute('SELECT e.* FROM evidencias e JOIN cabecas h ON h.fonte=e.fonte AND h.chave=e.chave AND h.versao=e.versao WHERE NOT e.cancelada'):
        if r['cnj'] in nums and r['fonte'] in ('djen','esaj','esaj_movimento'):
            evids.append({**dict(r),'dados':json.loads(r['dados'])})
    vinculos={(r['fundo'],r['cnj']):r['estado'] for r in db.execute('SELECT * FROM vinculos')}
    consultas=[json.loads(r[0]) for r in db.execute('SELECT registro FROM consultas')]
    db.close()
    notas_path=piloto/'conferencia_assistida.json'
    notas={(r['fundo'],r['cnj']):r for r in json.loads(notas_path.read_text())} if notas_path.exists() else {}
    casos,evidencias,lacunas=[],[],[]
    for fundo in fundos:
        registros=[r for r in selecionados if r['fundo_id']==fundo.id]
        termos=tuple(v.texto for v in fundo.variantes if v.validada and not v.ampla)
        for ordem,r in enumerate(registros,1):
            cnj=r['cnj']; vals=r['valores']; cid=f'{fundo.id}-{ordem:02d}'
            es=sorted((e for e in evids if e['cnj']==cnj),key=lambda e:(e['coletada_em'],e['fonte'],e['chave']))
            ds=[e for e in es if e['fonte']=='djen']
            mencoes=[]; polos=set()
            for e in ds:
                partes=tuple(Parte(p.get('nome',''),p.get('cpfCnpj'),p.get('polo')) for p in e['dados'].get('partes',[]))
                if vincular_fundo(fundo,partes,'') in ('nominal','documental'):
                    if d:=data_iso(e['dados'].get('data_publicacao')): mencoes.append((d,e,partes))
                    polos.update(p.papel for p in partes if p.papel and any(contem(p.nome,t) for t in termos))
            primeira=min((m[0] for m in mencoes),default=None)
            capa=next((e for e in reversed(es) if e['fonte']=='esaj' and e['dados'].get('status') in ('coletado','coletado_parcial')),None)
            campos=capa['dados'].get('campos',{}) if capa else {}
            valor=valor_brl(campos.get('valor_da_causa_texto'))
            valor_fonte='Capa e-SAJ' if valor is not None else 'Planilha recebida'
            if valor is None: valor=valor_brl(vals.get('Valor da causa (TJSP)'))
            if valor is None: valor_fonte='Não disponível'
            nota=notas.get((fundo.id,cnj),{})
            classe=vals.get('Classe') or campos.get('classe')
            c={'id':cid,'fundo_id':fundo.id,'fundo':fundo.nome,'cnpj':fundo.cnpj,'cnj':formatar_cnj(cnj),
                'tribunal':tribunal_cnj(cnj),'tribunal_recebido':vals.get('Tribunal'),'classe':classe,
                'familia':familia_classe(classe),'posicao_recebida':vals.get('Posição do fundo'),
                'polos_publicacoes':'; '.join(sorted(polos)) or 'Não localizado',
                'identidade':vinculos.get((fundo.id,cnj),'pendente'),
                'ano_cnj':int(cnj[9:13]),'valor_causa':valor,'valor_fonte':valor_fonte,
                'primeira_mencao':primeira,'publicacoes':len(ds),'documentos_externos':len(es),
                'data_compra_confirmada':None,'data_cessao_candidata':None,
                'classificacao_recebida':vals.get('Situação do acordo') or r.get('aba'),
                'conferencia':nota.get('conclusao','Sem nota de conferência'), 'nota_conferencia':nota.get('nota'),
                'consulta':next((e['dados'].get('url') for e in reversed(es) if str(e['dados'].get('url','')).startswith('https://')),r.get('hyperlinks',{}).get('Consulta'))}
            achados=[]
            for e in es:
                if e['fonte']=='esaj': continue  # Movimentos têm evidência própria; a capa duplicaria o texto.
                for sinal in extrair_sinais(e['dados'].get('texto',''),termos):
                    dp=data_iso(e['dados'].get('data_publicacao'))
                    achados.append({**sinal,'caso':cid,'fundo':fundo.nome,'cnj':c['cnj'],
                        'data_publicacao':dp,'data_ato':data_iso(e['dados'].get('data_ato')),
                        'momento':momento_publicacao(dp,primeira),
                        'fonte':e['fonte'],'documento':e['chave'],'versao':e['versao'],
                        'url':e['dados'].get('url'),'bruto_sha256':e['bruto_sha256']})
            for campo in SINAIS:
                c[campo]=LOCALIZADA if any(a['campo']==campo for a in achados) else (SEM_MENCAO if es else SEM_MATERIAL)
            for campo in ('instrumento_citado','banco_citado'):
                c[campo]='; '.join(sorted({a['valor'] for a in achados if a['campo']==campo})) or SEM_MENCAO
            candidatas=sorted({a['valor'] for a in achados if a['campo']=='data_cessao_candidata'})
            if len(candidatas)==1: c['data_cessao_candidata']=candidatas[0]
            c['status_data_cessao']='Candidata a validar' if candidatas else 'Não localizada'
            if len(candidatas)>1: c['status_data_cessao']='Datas divergentes a conferir: '+', '.join(candidatas)
            refs=set()
            for e in es:
                for raw in re.findall(r'\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b',e['dados'].get('texto','')):
                    try: n=normalizar_cnj(raw)
                    except ValueError: continue
                    if n!=cnj: refs.add(formatar_cnj(n))
            c['outros_cnj']='; '.join(sorted(refs)) or None
            qs=[q for q in consultas if q.get('parametros',{}).get('cnj')==cnj]
            motivo=(qs[-1].get('motivo') or qs[-1]['estado']) if qs else 'Não consultado'
            detalhes_legiveis={'sem_conector_detalhe_para_este_tribunal_ou_instancia':'Tribunal/instância sem consulta de detalhe nesta versão',
                'nao_localizado':'Não localizado na consulta de detalhe','processo_divergente':'Número retornado divergente; detalhe rejeitado',
                'conferir_eproc':'Conferir no eproc','bloqueada':'Consulta bloqueada','erro':'Erro na consulta','parcial':'Consulta parcial'}
            c['detalhe']='Capa/movimentos parciais' if capa else detalhes_legiveis.get(motivo,motivo)
            c['sinais_antes_proxy']=('Sem referência temporal' if not primeira else
                '; '.join(sorted({SINAIS[a['campo']] for a in achados if a['campo'] in SINAIS and a['momento']=='Antes da primeira menção'})) or 'Nenhum sinal anterior localizado')
            c['fontes_sinais']='; '.join(sorted({a['fonte'] for a in achados})) or 'Nenhuma extração'
            # A seleção permanece fonte das classificações/posições recebidas.
            evidencias.append({'caso':cid,'fundo':fundo.nome,'cnj':c['cnj'],'campo':'cadastro_recebido',
                'valor':c['familia'],'qualificacao':'Metadados recebidos; posição não prova titularidade',
                'data_publicacao':data_iso(vals.get('Data da evidência')),'data_ato':None,'momento':'Não se aplica',
                'fonte':'planilha_recebida','documento':f"{r.get('aba')}:{r.get('linha')}",'versao':selecao.get('arquivo_sha256'),
                'url':r.get('hyperlinks',{}).get('Consulta'), 'bruto_sha256':selecao.get('arquivo_sha256'),
                'trecho':f"Classe: {classe}; posição: {c['posicao_recebida']}; valor recebido: {vals.get('Valor da causa (TJSP)')}"})
            if capa and valor_fonte=='Capa e-SAJ':
                evidencias.append({'caso':cid,'fundo':fundo.nome,'cnj':c['cnj'],'campo':'valor_causa','valor':valor,
                    'qualificacao':'Valor da causa; não é saldo ou preço','data_publicacao':None,'data_ato':None,
                    'momento':'Sem data comparável','fonte':'esaj','documento':capa['chave'],'versao':capa['versao'],
                    'url':capa['dados'].get('url'),'bruto_sha256':capa['bruto_sha256'],'trecho':campos.get('valor_da_causa_texto')})
            for d,e,partes in mencoes:
                if d!=primeira: continue
                evidencias.append({'caso':cid,'fundo':fundo.nome,'cnj':c['cnj'],'campo':'primeira_mencao','valor':d,
                    'qualificacao':'Primeira disponibilização DJEN nominal/documental localizada no cache; não é data de compra',
                    'data_publicacao':d,'data_ato':None,'momento':'Na mesma data','fonte':e['fonte'],
                    'documento':e['chave'],'versao':e['versao'],'url':e['dados'].get('url'),
                    'bruto_sha256':e['bruto_sha256'],
                    'trecho':'Partes estruturadas: '+'; '.join(f'{p.nome} (polo: {p.papel or "não informado"})' for p in partes)})
                break  # Um documento na data mínima basta para auditar a referência.
            # Preserva toda extração; métricas contam casos, nunca trechos ou publicações.
            evidencias.extend(achados)
            pendencias=['Data e preço de aquisição não confirmados','Setor/devedor e cedente não estruturados']
            if c['identidade']=='pendente': pendencias.append('Vínculo do fundo pendente')
            if valor is None: pendencias.append('Valor da causa não disponível')
            if not primeira: pendencias.append('Primeira menção nominal não localizada')
            if refs: pendencias.append('CNJs citados: verificar relação antes de consolidar dívida')
            pendencias.append('Detalhe: '+c['detalhe'])
            lacunas.append({'caso':cid,'fundo':fundo.nome,'cnj':c['cnj'],'pendencias':'; '.join(pendencias),
                           'conferencia':c['conferencia'],'nota':c['nota_conferencia'],
                           'proxima_verificacao':'Conferir instrumento de cessão, partes e cronologia nos autos.'})
            casos.append(c)
    for i,e in enumerate(evidencias,1): e['id']=f'E{i:05d}'
    perfis=[]
    for fundo in fundos:
        cs=[c for c in casos if c['fundo_id']==fundo.id]
        valores=[c['valor_causa'] for c in cs if c['valor_causa'] is not None]
        p={'fundo_id':fundo.id,'fundo':fundo.nome,'cnpj':fundo.cnpj,'n':len(cs),
           'n_valores':len(valores),'mediana_valor':median(valores) if valores else None,
           'tribunais':dict(Counter(c['tribunal'] for c in cs)),
           'familias':dict(Counter(c['familia'] for c in cs)),
           'n_nominais':sum(c['identidade'] in ('nominal','documental') for c in cs),
           'n_publicacoes':sum(c['publicacoes'] for c in cs),
           'n_com_material':sum(c['documentos_externos']>0 for c in cs),
           'n_primeira_mencao':sum(c['primeira_mencao'] is not None for c in cs),
           'n_data_cessao_candidata':sum(c['data_cessao_candidata'] is not None for c in cs),
           'n_detalhes':sum(c['detalhe']=='Capa/movimentos parciais' for c in cs),
           'sinais':{s:sum(c[s]==LOCALIZADA for c in cs) for s in SINAIS}}
        perfis.append(p)
    return {'metadados':{'versao':VERSAO,'gerado_em':datetime.now(timezone.utc).isoformat(),
            'snapshot_sha256':snapshot_sha,'selecao_sha256':hashlib.sha256((piloto/'selecao.json').read_bytes()).hexdigest(),
            'arquivo_origem_sha256':selecao.get('arquivo_sha256'),'casos':50,
            'piloto':piloto.name,'evidencias_externas':len(evids),
            'limite':'Comparação interna de seleção intencional; não representa carteira, mercado ou aquisições confirmadas.'},
            'casos':casos,'perfis':perfis,'evidencias':evidencias,'lacunas':lacunas,'sinais':SINAIS}
