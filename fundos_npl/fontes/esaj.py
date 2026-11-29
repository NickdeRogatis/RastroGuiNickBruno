from urllib.parse import urlencode
from guicredito.aprofundamento import pagina
from guicredito.historico.busca import ler_lista
from ..estado import agora, digest
from ..http import ClienteHttp, FalhaFonte
from ..identidade import normalizar_cnj, formatar_cnj
from ..modelos import Evidencia, Pagina

BASE = 'https://esaj.tjsp.jus.br/cpopg/'


def rotear(cnj, evidencias=(), contratos=None):
    n = normalizar_cnj(cnj)
    return 'esaj' if n[13:16] == '826' and n[-4:] != '0000' else 'sem_conector'


def url_consulta(cnj):
    return BASE + 'search.do?' + urlencode({'cbPesquisa':'NUMPROC','dadosConsulta.tipoNuProcesso':'UNIFICADO',
        'dadosConsulta.valorConsultaNuUnificado':formatar_cnj(cnj), 'dadosConsulta.valorConsulta':formatar_cnj(cnj),
        'numeroDigitoAnoUnificado':formatar_cnj(cnj)[:15], 'foroNumeroUnificado':cnj[-4:]})


class FonteEsaj:
    def __init__(self, http=None):
        self.http = http or ClienteHttp()
        self.suspensa=None

    def consultar(self, cnj):
        if self.suspensa: return Pagina((),b'',None,None,'bloqueada',self.suspensa)
        url = url_consulta(cnj)
        raws = []
        extraido=None
        try:
            raw = self.http.get(url)
            raws.append(raw.decode('utf-8', errors='replace'))
            extraido = pagina.extrair(raws[-1], cnj)
            if extraido['status'] == 'layout_nao_reconhecido':
                link = pagina.link_detalhe(raws[-1], cnj)
                if link:
                    url = link
                    raw = self.http.get(link)
                    raws.append(raw.decode('utf-8', errors='replace'))
                    extraido = pagina.extrair(raws[-1], cnj)
            if extraido.get('movimentacoes_status') == 'aguardando_carregamento':
                link = pagina.url_movimentacoes(raws[-1])
                if link:
                    raw = self.http.get(link)
                    raws.append(raw.decode('utf-8', errors='replace'))
                    extraido.update(pagina.extrair_movimentacoes(raws[-1]))
            status = extraido['status']
            dados = {**extraido, 'url':url, 'texto':'', 'tribunal':'TJSP'}
            ev = Evidencia('esaj', cnj, digest(dados), cnj, dados, '', agora())
            bruto = '\n<!-- resposta seguinte -->\n'.join(raws).encode()
            if status in ('coletado', 'coletado_parcial'):
                if extraido.get('movimentacoes_status') in ('captcha','bloqueado','resposta_nao_reconhecida'):
                    self.suspensa=extraido['movimentacoes_status']
                    return Pagina((ev,),bruto,None,None,'bloqueada',self.suspensa)
                motivo = None
                if extraido.get('movimentacoes_status') in ('primeira_pagina','aguardando_carregamento','nao_disponiveis_na_pagina') or extraido.get('tabela_movimentacoes')=='tabelaUltimasMovimentacoes':
                    motivo = 'historico_de_movimentacoes_parcial'
                return Pagina((ev,),bruto,None,None,'parcial' if motivo else 'concluida',motivo)
            motivo = 'conferir_eproc' if status == 'consultar_eproc' else status
            if status in ('captcha','bloqueado','layout_nao_reconhecido'): self.suspensa=motivo
            return Pagina((ev,),bruto,None,None,'bloqueada' if status in ('captcha','bloqueado','layout_nao_reconhecido') else 'parcial',motivo)
        except FalhaFonte as e:
            if e.estado=='bloqueada': self.suspensa=e.motivo
            evs=()
            if extraido and extraido.get('status') in ('coletado','coletado_parcial'):
                dados={**extraido,'url':url,'texto':'','tribunal':'TJSP'}
                evs=(Evidencia('esaj',cnj,digest(dados),cnj,dados,'',agora()),)
            return Pagina(evs, '\n'.join(raws).encode(), None,None,e.estado,e.motivo)

    def descobrir(self, consulta):
        if self.suspensa: return Pagina((),b'',consulta.cursor,None,'bloqueada',self.suspensa)
        page = int(consulta.cursor or 1)
        params = {**consulta.parametros, 'cbPesquisa':'DOCPARTE','cdForo':consulta.parametros.get('cdForo','-1')}
        endpoint = 'search.do'
        if page > 1:
            params['paginaConsulta'] = page
            endpoint = 'trocarPagina.do'
        url = BASE + endpoint + '?' + urlencode(params)
        try:
            raw = self.http.get(url)
        except FalhaFonte as e:
            if e.estado=='bloqueada': self.suspensa=e.motivo
            return Pagina((),b'',consulta.cursor,None,e.estado,e.motivo)
        lista = ler_lista(raw.decode('utf-8',errors='replace'))
        if lista.status == 'nao_localizado':
            return Pagina((),raw,None,0,'concluida')
        if lista.status != 'ok':
            if lista.status in ('captcha','bloqueado','layout_nao_reconhecido'): self.suspensa=lista.status
            return Pagina((),raw,consulta.cursor,lista.total,'bloqueada' if self.suspensa else 'parcial',lista.status)
        try:
            for linha in lista.linhas: normalizar_cnj(linha.processo)
        except ValueError:
            return Pagina((),raw,consulta.cursor,lista.total,'parcial','numero_cnj_invalido_na_lista')
        evs = tuple(Evidencia('esaj_lista', l.processo, digest([l.processo,l.nome_parte,l.rotulo]), l.processo,
            {'url':l.url,'texto':'','partes':[{'nome':l.nome_parte,'polo':l.rotulo}], 'classe':l.classe,
             'tribunal':'TJSP', 'consulta_url':url},'',agora()) for l in lista.linhas)
        return Pagina(evs,raw,str(page+1) if lista.proxima else None,lista.total,'parcial' if lista.proxima else 'concluida')
