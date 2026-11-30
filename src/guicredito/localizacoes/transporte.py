"""Cliente de lote com orçamento único para capa, movimentos e arquivos."""
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qs, urlsplit

from guicredito.aprofundamento.cliente import Cliente, FalhaConsulta
from guicredito.aprofundamento.cnj import normalizar
from .coleta import destino_documento


class ClienteLote(Cliente):
    # Somente rotas comprovadas num acesso real podem ser habilitadas aqui.
    # O piloto comprovou capa/movimentações, nenhum endpoint documental.
    ROTAS_DOCUMENTAIS_VALIDADAS = frozenset()

    def __init__(self, intervalo=5):
        super().__init__(intervalo=max(5, intervalo))
        self.requisicoes = 0

    def _contar(self):
        if self.requisicoes >= 300:
            raise FalhaConsulta("limite_atingido", "Limite de 300 requisições do lote atingido")
        self.requisicoes += 1

    def get(self, url):
        self._contar()
        return super().get(url)

    def get_bytes(self, url):
        valores = parse_qs(urlsplit(url).query).get("numeroProcesso", [])
        try:
            cnj = normalizar(valores[0]) if len(valores) == 1 else ""
        except ValueError:
            cnj = ""
        if not cnj or not destino_documento(url, cnj):
            raise FalhaConsulta("destino_invalido", "Documento sem destino/vínculo público reconhecido")
        if urlsplit(url).path not in self.ROTAS_DOCUMENTAIS_VALIDADAS:
            raise FalhaConsulta("rota_documental_nao_validada", "Download individual pendente de validação da rota pública")
        self._contar()
        if self.ultima is not None:
            time.sleep(max(0, self.intervalo - (time.monotonic() - self.ultima)))
        self.ultima = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": "GUICredito/0.1 (consulta avulsa)", "Accept": "application/pdf,text/html"})
        try:
            with self.opener.open(req, timeout=25) as resposta:
                final = resposta.geturl()
                if not destino_documento(final, cnj):
                    raise FalhaConsulta("redirecionamento_manual", "Destino final exige conferência")
                bruto = resposta.read(20_000_001)
                if len(bruto) > 20_000_000:
                    raise FalhaConsulta("limite_atingido", "Documento excede 20 MB")
                return bruto, resposta.headers.get_content_type(), final
        except urllib.error.HTTPError as erro:
            estado = "bloqueado" if erro.code in (401, 403, 429) else "erro_http"
            raise FalhaConsulta(estado, f"HTTP {erro.code}") from erro
        except (urllib.error.URLError, TimeoutError, OSError) as erro:
            raise FalhaConsulta("erro_rede", "Falha de rede ao obter documento") from erro
