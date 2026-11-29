import hashlib
import json
import sqlite3
from dataclasses import asdict, replace
from datetime import date, datetime, timezone
from pathlib import Path
from .modelos import Consulta, Evidencia, ResultadoImportacao


def agora():
    return datetime.now(timezone.utc).isoformat()


def serializar(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


def digest(obj):
    return hashlib.sha256(serializar(obj).encode()).hexdigest()


class Repositorio:
    def __init__(self, caminho: Path):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.brutos = self.caminho.parent / 'brutos'
        self.brutos.mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.caminho)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS importacoes (arquivo TEXT, aba TEXT, linha INTEGER, registro TEXT,
            PRIMARY KEY(arquivo,aba,linha));
        CREATE TABLE IF NOT EXISTS processos (cnj TEXT PRIMARY KEY, criado_em TEXT);
        CREATE TABLE IF NOT EXISTS vinculos (fundo TEXT, cnj TEXT, estado TEXT, origem TEXT,
            PRIMARY KEY(fundo,cnj));
        CREATE TABLE IF NOT EXISTS evidencias (id INTEGER PRIMARY KEY, fonte TEXT, chave TEXT, versao TEXT,
            cnj TEXT, dados TEXT, bruto_sha256 TEXT, coletada_em TEXT, cancelada INTEGER,
            UNIQUE(fonte,chave,versao));
        CREATE TABLE IF NOT EXISTS consultas (chave TEXT PRIMARY KEY, registro TEXT, atualizada_em TEXT);
        CREATE TABLE IF NOT EXISTS eventos (id TEXT PRIMARY KEY, fonte TEXT, chave TEXT, versao TEXT, registro TEXT);
        CREATE TABLE IF NOT EXISTS revisoes (identidade TEXT PRIMARY KEY, decisao TEXT, motivo TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS rodadas (id TEXT PRIMARY KEY, dados TEXT);
        CREATE TABLE IF NOT EXISTS metadados (chave TEXT PRIMARY KEY, valor TEXT);
        CREATE TABLE IF NOT EXISTS cabecas (fonte TEXT, chave TEXT, versao TEXT, PRIMARY KEY(fonte,chave));
        CREATE TABLE IF NOT EXISTS paginas (consulta TEXT, cursor TEXT, assinatura TEXT, ids TEXT,
            PRIMARY KEY(consulta,cursor));
        CREATE TABLE IF NOT EXISTS subdivisoes (pai TEXT, filho TEXT, PRIMARY KEY(pai,filho));
        CREATE TABLE IF NOT EXISTS tentativas (id INTEGER PRIMARY KEY, consulta TEXT, fonte TEXT, cnj TEXT,
            estado TEXT, motivo TEXT, quando TEXT, dados_colhidos INTEGER);
        CREATE TABLE IF NOT EXISTS revisoes_historico (id INTEGER PRIMARY KEY, identidade TEXT, decisao TEXT, motivo TEXT, data TEXT);
        CREATE INDEX IF NOT EXISTS evidencia_cnj ON evidencias(cnj);
        INSERT OR IGNORE INTO cabecas SELECT fonte,chave,versao FROM evidencias e
            WHERE id=(SELECT max(id) FROM evidencias x WHERE x.fonte=e.fonte AND x.chave=e.chave);
        ''')

    def importar(self, resultado: ResultadoImportacao):
        novos = 0
        with self.db:
            for r in resultado.registros:
                novos += self.db.execute('INSERT OR IGNORE INTO importacoes VALUES (?,?,?,?)',
                    (resultado.arquivo_sha256, r.aba, r.linha, serializar(asdict(r)))).rowcount
                if r.cnj and r.fundo_id:
                    self.vincular(r.fundo_id, r.cnj, 'pendente', 'planilha_recebida')
                e = Evidencia('planilha_recebida', f'{resultado.arquivo_sha256}:{r.aba}:{r.linha}',
                    digest(r.valores), r.cnj, {'importado': asdict(r), 'texto': r.valores.get('Trecho da decisão/publicação') or '',
                    'data_publicacao': r.valores.get('Data da evidência'), 'url': r.hyperlinks.get('Consulta'),
                    'fundo_id': r.fundo_id}, resultado.arquivo_sha256, agora())
                self._inserir(e)
            for n in {r.cnj for r in resultado.registros if r.cnj}: self.recalcular_vinculos(n)
        return {'linhas_novas': novos, 'linhas': len(resultado.registros),
                'pendentes': sum(bool(r.pendencias) for r in resultado.registros)}

    def vincular(self, fundo, cnj, estado, origem):
        self.db.execute('INSERT OR IGNORE INTO processos VALUES (?,?)', (cnj, agora()))
        self.db.execute('INSERT INTO vinculos VALUES (?,?,?,?) ON CONFLICT(fundo,cnj) DO UPDATE SET estado=excluded.estado,origem=excluded.origem',
                        (fundo, cnj, estado, origem))

    def _inserir(self, e):
        if e.fonte=='esaj' and e.dados.get('status') not in ('coletado','coletado_parcial'):
            e=replace(e,fonte='esaj_tentativa')
        self.db.execute('INSERT OR IGNORE INTO evidencias (fonte,chave,versao,cnj,dados,bruto_sha256,coletada_em,cancelada) VALUES (?,?,?,?,?,?,?,?)',
            (e.fonte, e.chave, e.versao, e.cnj, serializar(e.dados), e.bruto_sha256, e.coletada_em, int(e.cancelada)))
        self.db.execute('INSERT OR REPLACE INTO cabecas VALUES (?,?,?)',(e.fonte,e.chave,e.versao))
        if e.cnj:
            self.db.execute('INSERT OR IGNORE INTO processos VALUES (?,?)', (e.cnj, agora()))
        if e.fonte=='esaj':
            from .identidade import normalizar
            for row in e.dados.get('movimentacoes_linhas',[]):
                if len(row)<2: continue
                texto=' '.join(str(x) for x in row[1:] if x)
                try: data=datetime.strptime(row[0].strip(),'%d/%m/%Y').date().isoformat()
                except ValueError: data=None
                chave=digest([e.cnj,data,normalizar(texto)])
                dados={'texto':texto,'data_ato':data,'url':e.dados.get('url'),'origem_capa':e.chave}
                self._inserir(Evidencia('esaj_movimento',chave,digest(dados),e.cnj,dados,e.bruto_sha256,e.coletada_em))

    def migrar_esaj(self):
        with self.db:
            for r in self.db.execute('SELECT * FROM evidencias WHERE fonte="esaj" ORDER BY id').fetchall():
                self._inserir(Evidencia(r['fonte'],r['chave'],r['versao'],r['cnj'],json.loads(r['dados']),r['bruto_sha256'],r['coletada_em'],bool(r['cancelada'])))
            self.db.execute('''DELETE FROM cabecas WHERE fonte='esaj' AND NOT EXISTS
                (SELECT 1 FROM evidencias e WHERE e.fonte=cabecas.fonte AND e.chave=cabecas.chave
                 AND e.versao=cabecas.versao AND json_extract(e.dados,'$.status') IN ('coletado','coletado_parcial'))''')

    def recalcular_vinculos(self, cnj):
        from .cadastro import ler_cadastro
        from .identidade import vincular_fundo
        from .modelos import Parte
        evids=[e for e in self.evidencias_atuais(cnj) if not e.cancelada and e.fonte in ('djen','esaj','esaj_lista')]
        existentes={r[0] for r in self.db.execute('SELECT fundo FROM vinculos WHERE cnj=?',(cnj,))}
        ranks={'sem_correspondencia':-1,'pendente':0,'nominal':1,'documental':2}
        for fundo in ler_cadastro():
            melhor='pendente' if fundo.id in existentes else 'sem_correspondencia'
            origem='sem_evidencia_atual_suficiente'
            for e in evids:
                partes=tuple(Parte(p.get('nome',''),p.get('cpfCnpj'),p.get('polo')) for p in e.dados.get('partes',[]))
                if e.fonte=='esaj':
                    partes=tuple(Parte(' '.join(row[1:]),None,row[0]) for row in e.dados.get('partes_linhas',[]) if len(row)>1)
                estado=vincular_fundo(fundo,partes,e.dados.get('texto',''))
                if ranks[estado]>ranks[melhor]: melhor,origem=estado,e.fonte+':'+e.chave
            if melhor!='sem_correspondencia': self.vincular(fundo.id,cnj,melhor,origem)

    def salvar_pagina(self, consulta, evidencias, bruto, cursor_lido=None):
        sha = hashlib.sha256(bruto).hexdigest()
        if bruto:
            path = self.brutos / f'{sha}.txt'
            if not path.exists():
                tmp = path.with_suffix('.tmp')
                tmp.write_bytes(bruto)
                tmp.replace(path)
        with self.db:
            for e in evidencias:
                self._inserir(replace(e, bruto_sha256=sha if bruto else e.bruto_sha256))
                if e.cnj and consulta.fundo_id:
                    self.vincular(consulta.fundo_id,e.cnj,'pendente','consulta:'+consulta.chave)
            for cnj in {e.cnj for e in evidencias if e.cnj}: self.recalcular_vinculos(cnj)
            if cursor_lido is not None and evidencias:
                ids=tuple(e.chave for e in evidencias)
                self.db.execute('INSERT OR REPLACE INTO paginas VALUES (?,?,?,?)',(consulta.chave,str(cursor_lido),digest(ids),serializar(ids)))
            self.db.execute('INSERT OR REPLACE INTO consultas VALUES (?,?,?)',
                            (consulta.chave, serializar(asdict(consulta)), agora()))
            if bruto or consulta.estado in ('erro','bloqueada'):
                self.db.execute('INSERT INTO tentativas (consulta,fonte,cnj,estado,motivo,quando,dados_colhidos) VALUES (?,?,?,?,?,?,?)',
                    (consulta.chave,consulta.fonte,consulta.parametros.get('cnj') or consulta.parametros.get('numeroProcesso'),
                     consulta.estado,consulta.motivo,agora(),int(bool(evidencias))))

    def consultas_pendentes(self):
        return tuple(q for q in self.consultas() if q.estado != 'concluida')

    def consultas(self):
        qs = []
        for row in self.db.execute('SELECT registro FROM consultas ORDER BY rowid'):
            d = json.loads(row[0])
            for k in ('inicio', 'fim'):
                d[k] = date.fromisoformat(d[k]) if d[k] else None
            qs.append(Consulta(**d))
        return tuple(qs)

    def evidencias_atuais(self, cnj=None):
        sql = '''SELECT e.* FROM evidencias e JOIN cabecas c
            ON c.fonte=e.fonte AND c.chave=e.chave AND c.versao=e.versao WHERE 1=1'''
        params = ()
        if cnj:
            sql += ' AND e.cnj=?'
            params = (cnj,)
        return tuple(Evidencia(r['fonte'], r['chave'], r['versao'], r['cnj'], json.loads(r['dados']),
            r['bruto_sha256'], r['coletada_em'], bool(r['cancelada'])) for r in self.db.execute(sql + ' ORDER BY e.id', params))

    def importados(self):
        from .modelos import RegistroImportado
        return tuple(RegistroImportado(**json.loads(r[0])) for r in self.db.execute('SELECT registro FROM importacoes ORDER BY rowid'))

    def close(self):
        self.db.close()
