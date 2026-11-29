import http.cookiejar
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
import certifi

HOSTS = {'comunicaapi.pje.jus.br', 'esaj.tjsp.jus.br'}


class FalhaFonte(Exception):
    def __init__(self, estado, motivo):
        super().__init__(motivo)
        self.estado, self.motivo = estado, motivo


def validar_url(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443):
        raise FalhaFonte('bloqueada', 'destino_nao_permitido')


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validar_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class ClienteHttp:
    def __init__(self, intervalo=5, timeout=30):
        self.intervalo, self.timeout = intervalo, timeout
        self.ultima = {}
        self.opener = urllib.request.build_opener(Redirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where())),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def get(self, url):
        validar_url(url)
        host = urlsplit(url).hostname
        if host in self.ultima:
            time.sleep(max(0, self.intervalo - (time.monotonic() - self.ultima[host])))
        self.ultima[host] = time.monotonic()
        req = urllib.request.Request(url, headers={'User-Agent':'FundosNPL/0.1 (consulta publica)',
                                                  'Accept':'application/json,text/html'})
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                data = response.read(20_000_001)
                if len(data) > 20_000_000:
                    raise FalhaFonte('parcial','resposta_acima_de_20MB')
                return data
        except urllib.error.HTTPError as exc:
            raise FalhaFonte('bloqueada' if exc.code in (401,403,429) else 'erro', f'HTTP {exc.code}') from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise FalhaFonte('erro', f'erro_rede: {exc}') from exc
