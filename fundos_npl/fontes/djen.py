import json
from urllib.parse import urlencode
from guicredito.djen.texto import limpar_html
from ..estado import agora, digest
from ..http import ClienteHttp, FalhaFonte
from ..identidade import normalizar_cnj
from ..modelos import Evidencia, Pagina

BASE = 'https://comunicaapi.pje.jus.br/api/v1/comunicacao'


class FonteDjen:
    def __init__(self, http=None):
        self.http = http or ClienteHttp()
        self.suspensa = None

    def consultar(self, consulta):
        if self.suspensa:
            return Pagina((),b'',consulta.cursor,None,'bloqueada',self.suspensa)
        params = {**consulta.parametros, 'pagina':int(consulta.cursor or 1)}
        params.setdefault('itensPorPagina', 100)
        if consulta.inicio:
            params['dataDisponibilizacaoInicio'] = consulta.inicio.isoformat()
        if consulta.fim:
            params['dataDisponibilizacaoFim'] = consulta.fim.isoformat()
        url = BASE + '?' + urlencode(params)
        try:
            raw = self.http.get(url)
        except FalhaFonte as exc:
            if exc.estado=='bloqueada': self.suspensa=exc.motivo
            return Pagina((), b'', consulta.cursor, None, exc.estado, exc.motivo)
        try:
            data = json.loads(raw)
            if data.get('status') != 'success' or not isinstance(data.get('items'), list) or not isinstance(data.get('count'), int):
                raise ValueError('contrato')
            evidencias = []
            for item in data['items']:
                if not item.get('id') or not item.get('numero_processo') or not isinstance(item.get('texto'), str):
                    raise ValueError('item_incompleto')
                try:
                    cnj = normalizar_cnj(item['numero_processo'])
                except ValueError:
                    cnj = None
                dados = {'item': item, 'texto':limpar_html(item['texto']),
                         'data_publicacao':item.get('data_disponibilizacao'),
                         'tribunal':item.get('siglaTribunal'), 'url':item.get('link'), 'consulta_url':url,
                         'partes':item.get('destinatarios') or [], 'classe':item.get('nomeClasse'),
                         'orgao':item.get('nomeOrgao')}
                evidencias.append(Evidencia('djen', str(item['id']), digest(item), cnj, dados, '', agora(),
                    item.get('ativo') is False or bool(item.get('data_cancelamento'))))
            total = data['count']
            # The API may silently cap page size; never infer exhaustion from the requested size.
            remaining = total - (int(params['pagina'])-1)*int(params['itensPorPagina'])
            if len(data['items']) < min(int(params['itensPorPagina']),remaining):
                return Pagina(tuple(evidencias),raw,consulta.cursor,total,'parcial','pagina_menor_que_o_contrato')
            if total > 10000 and consulta.inicio and consulta.fim:
                return Pagina(tuple(evidencias),raw,consulta.cursor,total,'parcial','limite_de_volume')
            pos = int(params['pagina']) * int(params['itensPorPagina'])
            proxima = str(int(params['pagina']) + 1) if pos < total else None
            if not data['items'] and proxima:
                return Pagina((),raw,consulta.cursor,total,'parcial','pagina_vazia_antes_do_total')
            return Pagina(tuple(evidencias), raw, proxima, total, 'parcial' if proxima else 'concluida')
        except (ValueError, TypeError, KeyError):
            self.suspensa='layout_nao_reconhecido'
            return Pagina((), raw, consulta.cursor, None, 'bloqueada', 'layout_nao_reconhecido')
