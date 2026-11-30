"""Estado durável e validação de cache: nunca confiar apenas no nome da pasta."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from guicredito.aprofundamento.fluxo import gravar_json
from guicredito.aprofundamento.pagina import extrair
from .aquisicao_modelos import CasoSelecionado, DocumentoAdquirido, ResultadoColeta, TextoDocumental
from .coleta import destino_documento, descobrir_documentos


def ler_json(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def carregar_coleta(dados, caso, raiz=None):
    if not isinstance(dados, dict) or dados.get("caso", {}).get("cnj") != caso.cnj:
        raise ValueError("CNJ divergente no cache de coleta")
    docs = tuple(DocumentoAdquirido(**d) for d in dados.get("documentos", []))
    capa_valida = False
    for d in docs:
        p = Path(d.caminho_bruto).resolve()
        if raiz is not None and not p.is_relative_to(Path(raiz).resolve()):
            raise ValueError("Arquivo do cache fora da pasta do índice")
        if d.cnj != caso.cnj or d.origem != "tribunal_publico" or not p.is_file() or p.stat().st_size > 20_000_000 or sha256(p.read_bytes()).hexdigest() != d.sha256_bruto:
            raise ValueError("Evidência do cache ausente, alterada ou de outro CNJ")
        if d.tipo == "capa":
            if extrair(p.read_text(encoding="utf-8"), caso.cnj).get("status") not in {"coletado", "coletado_parcial"}:
                raise ValueError("CNJ da capa do cache não confere")
            capa_valida = True
        elif d.tipo == "documento_publico" and not destino_documento(d.url or "", caso.cnj):
            raise ValueError("Documento público sem vínculo de origem reconhecido")
        elif d.tipo not in {"movimentacoes", "documento_publico"}:
            raise ValueError("Tipo de fonte desconhecido no cache")
    if any(d.tipo == "movimentacoes" for d in docs) and not capa_valida:
        raise ValueError("Movimentações sem capa que comprove o vínculo")
    recursos = dados.get("recursos", [])
    if not isinstance(recursos, (tuple, list)):
        raise ValueError("Recursos inválidos no cache")
    reconhecidos = [r for d in docs if d.tipo == "capa" for r in descobrir_documentos(Path(d.caminho_bruto).read_text(encoding="utf-8"), caso.cnj, d.url)]
    for recurso in recursos:
        if not isinstance(recurso, dict) or recurso.get("cnj") != caso.cnj or recurso not in reconhecidos:
            raise ValueError("Recurso do cache sem vínculo com CNJ e página pai validados")
    return ResultadoColeta(caso, dados["estado"], docs, tuple(dados.get("pendencias", [])), dados.get("interromper_portal"), tuple(recursos))


def ler_cache(indice, casos):
    if indice is None:
        return {}
    indice = Path(indice).resolve()
    dados = ler_json(indice)
    if dados.get("versao") != 1 or not isinstance(dados.get("resultados"), list):
        raise ValueError("Índice do cache deve ter versao=1 e lista resultados")
    esperados = {c.cnj: c for c in casos}
    registros = {}
    for nome in dados["resultados"]:
        if not isinstance(nome, str):
            raise ValueError("Caminho inválido no índice")
        p = (indice.parent / nome).resolve()
        if Path(nome).is_absolute() or not p.is_relative_to(indice.parent):
            raise ValueError("Cache fora da pasta do índice")
        registro = ler_json(p)
        cnj = registro.get("caso", {}).get("cnj")
        if cnj in esperados:
            if cnj in registros:
                raise ValueError("CNJ duplicado no cache")
            registros[cnj] = carregar_coleta(registro, esperados[cnj], indice.parent)
    return registros


def iniciar_estado(selecao, saida):
    arquivo = saida / "selecao.json"
    if saida.exists() and any(saida.iterdir()) and not arquivo.is_file():
        raise ValueError("Pasta já contém outro lote ou arquivos sem seleção")
    saida.mkdir(parents=True, exist_ok=True)
    if arquivo.exists():
        anterior = ler_json(arquivo)
        atual = asdict(selecao)
        if any(anterior.get(k) != json.loads(json.dumps(atual[k])) for k in ("id", "planilha", "sha256_planilha", "casos")):
            raise ValueError("Planilha/seleção diferente; use outra pasta de lote")
        estado = ler_json(saida / "estado.json")
        if estado.get("selecao_id") != selecao.id or set(estado.get("casos", {})) != {c.cnj for c in selecao.casos}:
            raise ValueError("Estado não corresponde à seleção")
        return estado
    estado = {"versao": 1, "selecao_id": selecao.id, "casos": {c.cnj: {"estado": "aguardando", "coleta": None, "leituras": [], "localizacoes": [], "documentos_individuais": 0, "pendencias": []} for c in selecao.casos}, "portal_interrompido": None, "requisicoes": 0, "historico_extracoes": [], "extracao_atual": None, "pendencias": [], "proveniencia": {"brutos": [], "textos": []}}
    gravar_json(arquivo, asdict(selecao))
    gravar_json(saida / "estado.json", estado)
    return estado


def texto_do_cache(dados, doc):
    try:
        if dados["documento"] != asdict(doc) or dados["estado_leitura"] != "texto_disponivel":
            return None
        p = Path(dados["caminho_texto"])
        if sha256(p.read_bytes()).hexdigest() != dados["sha256_texto"]:
            return None
        paginas = tuple(ler_json(p)["paginas"])
        if list(paginas) != dados["paginas"]:
            return None
        return TextoDocumental(doc, str(p), dados["sha256_texto"], paginas, "texto_disponivel")
    except (OSError, KeyError, ValueError, TypeError):
        return None
