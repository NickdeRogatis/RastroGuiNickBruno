"""Keep every downloaded page so a run can be read again offline.

``ClienteGravador`` wraps the real ``Cliente`` and saves each page under
``<saida>/html/``. ``ClienteArquivo`` answers the same URLs from those
files and never touches the network, which is what ``reprocessar`` uses
to try new patterns without asking the TJSP again.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.historico.busca import impedimento


def _arquivo(pasta: Path, url: str) -> Path:
    return Path(pasta) / "html" / f"{hashlib.sha1(url.encode()).hexdigest()}.html"


class ClienteGravador:
    def __init__(self, cliente, pasta: Path):
        self.cliente = cliente
        self.pasta = Path(pasta)

    def get(self, url: str) -> str:
        destino = _arquivo(self.pasta, url)
        if destino.exists():  # running again into the same folder resumes without asking twice
            return destino.read_text(encoding="utf-8")
        html = self.cliente.get(url)
        parada = impedimento(html)
        if parada in {"captcha", "bloqueado", "indisponivel"}:
            # never keep a refusal page: a later run must ask again
            raise FalhaConsulta(parada, "O e-SAJ recusou a consulta; nada foi repetido.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")
        registro = {"url": url, "arquivo": destino.name, "baixado_em": datetime.now(timezone.utc).isoformat()}
        with open(destino.parent / "indice.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        return html


class ClienteArquivo:
    def __init__(self, pasta: Path):
        self.pasta = Path(pasta)

    def get(self, url: str) -> str:
        origem = _arquivo(self.pasta, url)
        if not origem.exists():
            raise FalhaConsulta("nao_baixado", "Página não baixada nesta rodada.")
        return origem.read_text(encoding="utf-8")
