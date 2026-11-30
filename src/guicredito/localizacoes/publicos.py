"""Projeção de fontes externas: somente município/UF, sem endereço pessoal."""
from dataclasses import replace
import re

from .modelos import DocumentoLocal, OcorrenciaLocal, identificador
from .processo import extrair_local_processo, municipio_uf


def cidade_segura(cidade):
    return isinstance(cidade, str) and bool(re.fullmatch(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ '’-]{1,80}", cidade)) and not re.search(r"\b(?:rua|avenida|estrada|travessa|alameda|residente|domicilio)\b", cidade, re.I)


def projetar(texto: str, cnj: str) -> list[dict]:
    doc = DocumentoLocal("projecao", cnj, "publico", texto, "", "")
    locais = [{"categoria": "local_processo", "municipio": o.municipio, "uf": o.uf, "referencia": None} for o in extrair_local_processo(doc) if cidade_segura(o.municipio)]
    for linha in texto.splitlines():
        match = re.search(r"\bim[oó]vel\s*:", linha, re.I)
        if not match:
            continue
        descricao = re.split(r"\b(?:executad[oa]|devedor|advogad[oa])\s*:", linha[match.end():], maxsplit=1, flags=re.I)[0]
        local = re.split(r"\b(?:situad[oa]|localizad[oa])\s+(?:na|no|em)\s+", descricao, maxsplit=1, flags=re.I)[-1]
        cidade, uf = municipio_uf(local)
        if not cidade_segura(cidade):
            continue
        matricula = re.search(r"matr[ií]cula\s*(?:n[º°.o]*\s*)?([0-9.]+)", descricao, re.I)
        identificacao = re.split(r"\b(?:situad[oa]|localizad[oa]|rua|avenida|estrada|travessa|alameda|residente|domiciliad[oa])\b", descricao, maxsplit=1, flags=re.I)[0]
        cartorio = re.search(r"\b(\d+[ºo]?\s+(?:CRI|Cart[oó]rio de Registro de Im[oó]veis)[^,;\n]*)", identificacao, re.I)
        referencia = f"matrícula {matricula[1]}, {cartorio[1].strip()}" if matricula and cartorio else None
        locais.append({"categoria": "local_imovel", "municipio": cidade, "uf": uf, "referencia": referencia})
    return list({identificador(o): o for o in locais}.values())


def extrair_publicas(documento: DocumentoLocal, entidades) -> tuple[OcorrenciaLocal, ...]:
    resultado = []
    for i, local in enumerate(documento.localizacoes_publicas):
        if not isinstance(local, dict) or not cidade_segura(local.get("municipio")) or local.get("categoria") not in {"local_processo", "local_imovel"}:
            continue
        uf = local.get("uf")
        if uf is not None and not re.fullmatch(r"[A-Z]{2}", str(uf)):
            continue
        categoria = local["categoria"]
        referencia = local.get("referencia")
        entidade = identificador(documento.processo, "processo") if categoria == "local_processo" else None
        if categoria == "local_imovel" and referencia:
            encontrados = [e for e in entidades if e.processo == documento.processo and e.tipo == "imovel" and e.referencia == referencia]
            if len(encontrados) == 1:
                entidade = encontrados[0].id
        resumo = f"Resumo derivado da fonte pública: {local['municipio']}/{uf or 'UF não informada'}"
        resultado.append(OcorrenciaLocal(identificador(documento.evidencia_id, "publico", i), documento.processo, entidade, categoria, "foro" if categoria == "local_processo" else "imovel_descrito", resumo, documento.id, resumo, municipio=local["municipio"], uf=uf, pagina_secao=documento.pagina_secao))
    return tuple(resultado)
