import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from .cadastro import ler_cadastro
from .descoberta import coletar, planejar_buscas, consultas_processos
from .entrada import ler_planilha
from .estado import Repositorio, agora
from .eventos import processar_eventos, revisar
from .fluxo import rodar_piloto, detalhes, selecionar_fila_detalhes, salvar_json, planejar_atualizacao, registrar_comparacao
from .fontes.djen import FonteDjen
from .fontes.esaj import FonteEsaj
from .relatorio import exportar


def main(argv=None):
    p = argparse.ArgumentParser(description='Rastrear processos dos cinco fundos NPL')
    p.add_argument('--pasta',type=Path,default=Path('fundos_npl'))
    sub = p.add_subparsers(dest='acao',required=True)
    for cmd in ('importar','piloto'):
        c = sub.add_parser(cmd)
        c.add_argument('--planilha',type=Path,required=True)
        if cmd=='piloto':
            c.add_argument('--hoje',type=date.fromisoformat,default=date.today())
            c.add_argument('--sem-descoberta',action='store_true')
    c=sub.add_parser('descobrir')
    c.add_argument('--inicio',type=date.fromisoformat,required=True)
    c.add_argument('--fim',type=date.fromisoformat,required=True)
    c.add_argument('--limite',type=int,default=500)
    c.add_argument('--fonte',choices=['djen','esaj'],default='djen')
    sub.add_parser('atualizar')
    sub.add_parser('reprocessar')
    sub.add_parser('exportar')
    c=sub.add_parser('revisar')
    c.add_argument('--evento',required=True)
    c.add_argument('--decisao',choices=['confirmado','invalidado','a_conferir'],required=True)
    c.add_argument('--motivo',required=True)
    a=p.parse_args(argv)
    if a.acao=='piloto':
        result=rodar_piloto(a.planilha,a.pasta,hoje=a.hoje,descobrir=not a.sem_descoberta,progresso=lambda s:print(s,flush=True))
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    repo=Repositorio(a.pasta/'dados'/'rastreamento.sqlite')
    try:
        if a.acao=='importar':
            print(json.dumps(repo.importar(ler_planilha(a.planilha,ler_cadastro())),ensure_ascii=False))
            return 0
        if a.acao=='revisar':
            revisar(repo,a.evento,a.decisao,a.motivo)
            print('Revisão registrada.')
            return 0
        if a.acao in ('descobrir','atualizar'):
            hoje=date.today()
            inicio=a.inicio if a.acao=='descobrir' else hoje-timedelta(days=7)
            fim=a.fim if a.acao=='descobrir' else hoje-timedelta(days=1)
            qs=list(planejar_buscas(ler_cadastro(),inicio,fim))
            if a.acao=='atualizar':
                qs,mensal=planejar_atualizacao(repo,hoje)
            fonte=FonteDjen()
            if getattr(a,'fonte','djen')=='esaj':
                from .modelos import Consulta
                from .estado import digest
                qs=[Consulta(digest(['esaj_lista',f.id,str(hoje)]),'esaj_lista',f.id,
                    {'dadosConsulta.valorConsulta':f.cnpj},None,None,None,'pendente',None) for f in ler_cadastro()]
                class FonteLista:
                    def __init__(self): self.esaj=FonteEsaj()
                    def consultar(self,q): return self.esaj.descobrir(q)
                fonte=FonteLista()
            log=lambda q,page,s:print(f'{q.fonte} {s["requisicoes"]}: {page.estado}',flush=True)
            if a.acao=='atualizar':
                coletar(tuple(q for q in qs if q.fundo_id),fonte,repo,100,log)
                result=coletar(tuple(q for q in qs if not q.fundo_id),fonte,repo,400,log)
                chaves={q.chave for q in qs}
                result['pendentes']=sum(q.estado!='concluida' for q in repo.consultas() if q.chave in chaves)
            else:
                result=coletar(tuple(qs),fonte,repo,getattr(a,'limite',500),log)
            print(json.dumps(result))
            if a.acao=='atualizar':
                if mensal and result['pendentes']==0:
                    with repo.db:
                        repo.db.execute('INSERT OR REPLACE INTO metadados VALUES (?,?)',('reconciliacao_90',str(hoje)))
                        repo.db.execute('DELETE FROM metadados WHERE chave="ciclo_90"')
                from .fontes.esaj import rotear
                evs=repo.evidencias_atuais()
                rows=[]
                for v in repo.db.execute('SELECT fundo,cnj FROM vinculos'):
                    if rotear(v['cnj'])!='esaj': continue
                    ts=repo.db.execute('SELECT * FROM tentativas WHERE fonte="esaj" AND cnj=? ORDER BY id',(v['cnj'],)).fetchall()
                    ds=[t['quando'] for t in ts if t['dados_colhidos'] and t['estado'] not in ('bloqueada','erro')]
                    ultimo=ts[-1] if ts else None
                    adiado=bool(ultimo and (ultimo['motivo']=='conferir_eproc' or (ultimo['estado']!='concluida' and (hoje-date.fromisoformat(ultimo['quando'][:10])).days<7)))
                    rows.append({'cnj':v['cnj'],'fundo':v['fundo'],'ultima_consulta':max(ds,default=None),'ultima_tentativa':ultimo['quando'] if ultimo else None,'adiado':adiado,
                        'novo':any(e.cnj==v['cnj'] and e.fonte=='djen' and str(e.dados.get('data_publicacao') or '')>=str(inicio) for e in evs)})
                fila=selecionar_fila_detalhes(rows)
                detalhes(repo,[c['cnj'] for c in fila],FonteEsaj(),'atualizar_'+str(hoje),lambda s:print(s,flush=True))
        if a.acao!='exportar':
            repo.migrar_esaj()
            processar_eventos(repo)
        rodada=agora().replace(':','').replace('+','_')
        if a.acao!='exportar':
            comparacao=registrar_comparacao(repo,rodada)
            salvar_json(a.pasta/'saida'/rodada/'mudancas.json',comparacao)
        path=exportar(repo,rodada,a.pasta/'saida'/rodada)
        print(path.resolve())
        return 0
    finally:
        repo.close()


if __name__=='__main__':
    raise SystemExit(main())
