"""Importação explícita, confinada à pasta do manifesto, sem conectores."""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

from guicredito.aprofundamento.cnj import normalizar
from .modelos import DocumentoLocal, EntidadeLocal, LoteLocal, PendenciaLocal, identificador

CNJ = re.compile(r"(?<!\d)(?:\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}|\d{20})(?!\d)")
TIPOS = {"devedor_pf", "devedor_pj", "imovel", "processo", "outro"}


def data_iso(valor: object) -> str | None:
    if valor is None:
        return None
    try:
        if not isinstance(valor, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
            raise ValueError
        return date.fromisoformat(valor).isoformat()
    except ValueError:
        raise ValueError("data deve ser YYYY-MM-DD ou null") from None


def _texto(obj: dict, chave: str) -> str:
    valor = obj.get(chave)
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"Campo obrigatório de texto: {chave}")
    return valor.strip()


def ler_manifesto(caminho: Path) -> LoteLocal:
    caminho = Path(caminho).resolve()
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    if not isinstance(dados, dict):
        raise ValueError("Manifesto deve ser um objeto JSON")
    lote_id = _texto(dados, "lote_id")
    entidades, documentos, pendencias = [], [], []
    processos: set[str] = set()
    vistos: set[str] = set()
    for grupo in ("entidades", "documentos"):
        if not isinstance(dados.get(grupo), list) or not all(isinstance(v, dict) for v in dados[grupo]):
            raise ValueError(f"{grupo} deve ser uma lista de objetos")
    for item in dados["entidades"]:
        processo = normalizar(_texto(item, "processo"))
        tipo = _texto(item, "tipo")
        if tipo not in TIPOS:
            raise ValueError(f"Tipo de entidade inválido: {tipo}")
        # A entidade processo tem ID canônico, usado também pelo extrator.
        id_ = identificador(processo, "processo") if tipo == "processo" else identificador(processo, "entidade", _texto(item, "id"))
        if id_ in vistos:
            raise ValueError("ID de entidade duplicado no processo")
        vistos.add(id_)
        processos.add(processo)
        referencia = item.get("referencia")
        if referencia is not None and not isinstance(referencia, str):
            raise ValueError("referencia deve ser texto")
        entidades.append(EntidadeLocal(id_, processo, tipo, _texto(item, "nome"), referencia))
    vistos_docs: set[str] = set()
    for item in dados["documentos"]:
        processo = normalizar(_texto(item, "processo"))
        processos.add(processo)
        id_ = identificador(processo, "documento", _texto(item, "id"))
        if id_ in vistos_docs:
            raise ValueError("ID de documento duplicado no processo")
        vistos_docs.add(id_)
        tipo = _texto(item, "tipo")
        data = data_iso(item.get("data_documento"))
        secao = item.get("pagina_secao")
        if secao is not None and not isinstance(secao, str):
            raise ValueError("pagina_secao deve ser texto")
        vinculo = item.get("vinculo_declarado", False)
        if not isinstance(vinculo, bool):
            raise ValueError("vinculo_declarado deve ser booleano")
        relativo = _texto(item, "caminho")
        arquivo = (caminho.parent / relativo).resolve()
        if Path(relativo).is_absolute() or "://" in relativo or not arquivo.is_relative_to(caminho.parent):
            raise ValueError("Documento deve ser local e estar dentro da pasta do manifesto")
        origem = item.get("origem", "fornecido_usuario")
        if origem not in {"fornecido_usuario", "tribunal_publico"}:
            raise ValueError("Origem documental inválida")
        def pendente(motivo):
            pendencias.append(PendenciaLocal(processo, id_, motivo))
        if arquivo.suffix.lower() not in {".txt", ".json"}:
            pendente("Formato não suportado: fornecer transcrição TXT/JSON; PDF/imagem não possui OCR nesta etapa.")
            continue
        if not arquivo.is_file():
            pendente("Documento ausente ou não é arquivo legível.")
            continue
        cnj_json = False
        try:
            bruto = arquivo.read_bytes()
            texto = bruto.decode("utf-8-sig")
            if arquivo.suffix.lower() == ".json":
                conteudo = json.loads(texto)
                if not isinstance(conteudo, dict) or not isinstance(conteudo.get("texto"), str):
                    raise ValueError("JSON deve conter campo texto")
                if "processo" in conteudo and not isinstance(conteudo["processo"], str):
                    raise ValueError("processo no JSON deve ser texto")
                if conteudo.get("processo") and normalizar(conteudo["processo"]) != processo:
                    pendente("CNJ divergente no JSON; documento não importado.")
                    continue
                cnj_json = bool(conteudo.get("processo"))
                texto = conteudo["texto"]
        except (OSError, UnicodeError, ValueError) as erro:
            pendente(f"Documento ilegível: {erro}")
            continue
        numeros = {re.sub(r"\D", "", n) for n in CNJ.findall(texto)}
        cabecalhos = re.findall(r"^\s*(?:processo(?:\s+(?:digital|judicial|n[uú]mero))?|autos)\s*(?:n[.º°o]*\s*)?[:.-]?\s*(" + CNJ.pattern + r")", texto, flags=re.I | re.M)
        if any(re.sub(r"\D", "", n) != processo for n in cabecalhos):
            pendente("CNJ divergente no cabeçalho; citação de outro CNJ não confirma vínculo.")
            continue
        principal_identificado = bool(cabecalhos or cnj_json or re.search(r"^\s*" + re.escape(processo) + r"\s*$", texto, re.M))
        if numeros and processo not in numeros:
            pendente("CNJ divergente no texto; documento não importado.")
            continue
        if not numeros and not cnj_json and not vinculo:
            pendente("CNJ ausente; exige vinculo_declarado=true no manifesto.")
            continue
        if not principal_identificado and not vinculo:
            pendente("CNJ citado sem identificação do processo principal; exige vinculo_declarado=true após conferência.")
            continue
        if not principal_identificado:
            pendente("Vínculo declarado pelo usuário; processo principal não identificado no texto, conferir atribuição.")
        if not texto.strip():
            pendente("Documento sem texto legível; fornecer transcrição.")
            continue
        fonte = item.get("fonte_original")
        locais = item.get("localizacoes_publicas", [])
        if (fonte is not None and not isinstance(fonte, dict)) or not isinstance(locais, list):
            raise ValueError("Metadados de fonte/localização inválidos")
        documentos.append(DocumentoLocal(id_, processo, tipo, texto, relativo, sha256(bruto).hexdigest(), data, secao, vinculo, origem, fonte, locais))
    for processo in sorted(processos):
        id_ = identificador(processo, "processo")
        if id_ not in vistos:
            entidades.append(EntidadeLocal(id_, processo, "processo", "Localização do processo"))
    return LoteLocal(lote_id, tuple(entidades), tuple(documentos), tuple(pendencias))
