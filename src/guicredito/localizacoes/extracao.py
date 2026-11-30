"""Extração conservadora de qualificações e descrições explícitas em texto.

Nomes próximos não bastam. Atribuição exige papel explícito no bloco e uma
única entidade local compatível. Trechos não reconhecidos exigem revisão.
"""

from dataclasses import replace
from datetime import date
import re

from guicredito.djen.texto import normalizar
from .modelos import DocumentoLocal, EntidadeLocal, OcorrenciaLocal, identificador
from .processo import municipio_uf

_ENDERECO = re.compile(r"\b(?:Rua|R\.|Avenida|Av\.|Alameda|Praça|Travessa|Estrada|Rodovia)\s+", re.I)
_PAPEL = re.compile(r"\b(executad[oa]s?|devedor(?:a|es|as)?|requerid[oa]s?|r[eé]u|im[oó]vel|advogad[oa]|inventariante|credor|exequente|terceiro|representante)\b\s*[:,]", re.I)
_REPRESENTANTE = re.compile(r"\b(?:representad[oa]s?\s+(?:por|pel[oa])\s+(?:seu\s+)?|por\s+seu\s+)(inventariante|advogad[oa]|representante)\b", re.I)
_OUTROS = {"advogado", "advogada", "inventariante", "credor", "exequente", "terceiro", "representante"}


def _blocos(texto: str):
    linhas, inicio = [], 0
    for numero, linha in enumerate(texto.splitlines()):
        # Não carregar sujeito para outro parágrafo, nova qualificação ou rodapé.
        novo = _PAPEL.search(linha) or re.match(r"\s*(?:rodap[eé]|assinatura|escrit[oó]rio|advocacia|foro|comarca|tribunal|[óo]rg[aã]o)\b", linha, re.I)
        terminou = linhas and linhas[-1].rstrip().endswith((".", "!", "?"))
        outro_endereco = _ENDERECO.search(linha) and any(_ENDERECO.search(l) for l in linhas)
        if (not linha.strip() or novo or terminou or outro_endereco) and linhas:
            yield inicio, "\n".join(linhas)
            linhas = []
        if linha.strip():
            if not linhas:
                inicio = numero
            linhas.append(linha)
    if linhas:
        yield inicio, "\n".join(linhas)


def _fragmentos(bloco: str):
    """Separa atos/frases; só compartilha sujeito em continuação explícita de diligência."""
    limite = re.compile(r"(?<=[.;!?])\s+(?=(?:executad[oa]|devedor|requerid[oa]|endere[cç]o|dilig[eê]ncia|advogad[oa]|inventariante|im[oó]vel)\b)", re.I)
    inicio = 0
    sujeito = ""
    for corte in [*limite.finditer(bloco), None]:
        fim = corte.start() if corte else len(bloco)
        fragmento = bloco[inicio:fim]
        heranca = sujeito if inicio and re.match(r"dilig[eê]ncia\b", fragmento, re.I) and bloco[:inicio].rstrip().endswith(";") else ""
        yield inicio, fragmento, heranca
        if inicio == 0 and re.search(r"\bdilig[eê]ncia\b", fragmento, re.I):
            sujeito = re.split(r"\bdilig[eê]ncia\b", fragmento, maxsplit=1, flags=re.I)[0]
        if corte:
            inicio = corte.end()


def _contem(texto: str, nome: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(normalizar(nome)) + r"(?!\w)", normalizar(texto)))


def _sujeito(contexto: str, entidades: tuple[EntidadeLocal, ...]):
    if re.search(r"\b(?:OAB|advocacia)\b|endere[cç]o\s+(?:do|da)\s+(?:advogad[oa]|inventariante|representante)", contexto, re.I):
        return None, "outro"
    papeis = list(_PAPEL.finditer(contexto))
    representantes = list(_REPRESENTANTE.finditer(contexto))
    if representantes and (not papeis or representantes[-1].start() > papeis[-1].start()):
        return None, "outro"
    if not papeis:
        return None, "sem_atribuicao"
    papel = normalizar(papeis[-1][1])
    if papel in _OUTROS:
        return None, "outro"
    escopo = contexto[papeis[-1].end():]
    # Nome anterior ao papel só é aceito na forma "Nome, executado, ...".
    if contexto[papeis[-1].end() - 1] == ",":
        escopo = contexto[:papeis[-1].start()].rstrip(" ,")
    sujeitos = {normalizar(n) for n in re.split(r"\s+e\s+|;", escopo.split(",", 1)[0], flags=re.I)}
    candidatos = [e for e in entidades if
        (e.tipo == "imovel" if papel == "imovel" else e.tipo in {"devedor_pf", "devedor_pj"})
        and (_contem(escopo, e.nome) if papel == "imovel" else normalizar(e.nome) in sujeitos)
        and (e.referencia is None or _contem(escopo, e.referencia))]
    if papel == "imovel":
        candidatos = [e for e in candidatos if "matricula" not in normalizar(e.nome) or bool(e.referencia)]
    if len(candidatos) != 1:
        return None, "sem_atribuicao"
    return candidatos[0], "local_imovel" if papel == "imovel" else "endereco_parte"


def _finalidade(contexto: str, entidade: EntidadeLocal | None, categoria: str) -> str:
    texto = normalizar(contexto)
    if categoria == "local_imovel":
        return "imovel_descrito"
    if "correspondencia" in texto:
        return "correspondencia"
    if re.search(r"\b(?:diligencia|citacao|citar)\b", texto):
        return "citacao"
    if re.search(r"\bsede\b", texto):
        return "sede"
    if re.search(r"\bestabelecimento\b", texto):
        return "estabelecimento"
    if entidade and entidade.tipo == "devedor_pf" and re.search(r"\b(?:residente|residentes|residencial|domiciliad[oa])\b", texto):
        return "residencial_declarado"
    return "nao_informada"


def _evento(trecho: str):
    datas = re.findall(r"\b(?:em|de|desde|datad[oa] de)\s+(\d{2})/(\d{2})/(\d{4})\b", trecho, re.I)
    data_evento = None
    if len(set(datas)) == 1:
        dia, mes, ano = datas[0]
        try:
            data_evento = date(int(ano), int(mes), int(dia)).isoformat()
        except ValueError:
            pass
    texto = normalizar(trecho)
    resultado = None
    if "diligencia" in texto or "citacao" in texto:
        for sinal, rotulo in (("nao localizado", "não localizado"), ("mudou-se", "mudou-se"), ("desconhecido", "desconhecido"), ("negativa", "negativa"), ("positiva", "positiva")):
            if sinal in texto:
                resultado = rotulo
                break
    return data_evento, resultado


def extrair_ocorrencias(documento: DocumentoLocal, entidades: tuple[EntidadeLocal, ...]) -> tuple[OcorrenciaLocal, ...]:
    entidades = tuple(e for e in entidades if e.processo == documento.processo)
    ocorrencias = []
    for linha, bloco in _blocos(documento.texto):
        for inicio, fragmento, heranca in _fragmentos(bloco):
            ocorrencias.extend(_extrair_fragmento(documento, entidades, linha, inicio, fragmento, heranca))
    return tuple(ocorrencias)


def _extrair_fragmento(documento, entidades, linha, inicio, bloco, heranca):
    ocorrencias = []
    enderecos = list(_ENDERECO.finditer(bloco))
    for indice, match in enumerate(enderecos):
        fim = enderecos[indice + 1].start() if indice + 1 < len(enderecos) else len(bloco)
        contexto = heranca + bloco[0 if indice == 0 else enderecos[indice - 1].end():match.start()]
        if indice and not _PAPEL.search(contexto):
            contexto = ""
        entidade, categoria = _sujeito(contexto, entidades)
        original = bloco[match.start():fim].strip().rstrip(".")
        texto = " ".join(original.split())
        cidade, uf = municipio_uf(texto)
        numero = re.search(r",\s*(?:n[ºo°.]?\s*)?(\d+[A-Za-z]?|s/n)\b", texto, re.I)
        cep = re.search(r"\b(?:CEP\s*:?\s*)?(\d{5}-\d{3}|\d{8})\b", texto, re.I)
        complemento = re.search(r"\b(?:apto\.?|apartamento|bloco|casa|sala|unidade)\s+[^,;.]+", texto, re.I)
        bairro = re.search(r"\bbairro\s+([^,;.]+)", texto, re.I)
        data_evento, resultado = _evento(bloco)
        ocorrencias.append(OcorrenciaLocal(
            id=identificador(documento.evidencia_id, "endereco", linha, inicio + match.start()),
            processo=documento.processo, entidade_id=entidade.id if entidade else None,
            categoria=categoria, finalidade=_finalidade(contexto, entidade, categoria),
            endereco_original=original, documento_id=documento.id, trecho=(heranca + "[...] " if heranca else "") + bloco,
            logradouro=texto[:numero.start()].strip() if numero else texto.split(",")[0].strip(),
            numero=numero[1] if numero else None, complemento=complemento[0] if complemento else None,
            bairro=bairro[1] if bairro else None, cep=cep[1] if cep else None, municipio=cidade, uf=uf,
            data_evento=data_evento, resultado_diligencia=resultado,
            pagina_secao=f"{documento.pagina_secao or 'Texto'}; linha {linha + 1}",
        ))
        if categoria == "local_imovel":
            declaracao = re.search(r"(?:onde reside|resid[eê]ncia (?:expressamente )?declarada d[oa])\s+(?:[oa]\s+)?(?:executad[oa]|devedor[ae]?)\s+([^,;.]+)", contexto, re.I)
            moradores = [e for e in entidades if declaracao and e.tipo == "devedor_pf" and normalizar(e.nome) == normalizar(declaracao[1])]
            if len(moradores) == 1:
                ocorrencias.append(replace(ocorrencias[-1], id=identificador(ocorrencias[-1].id, "declaracao_residencial", moradores[0].id), entidade_id=moradores[0].id, categoria="endereco_parte", finalidade="residencial_declarado"))
    return ocorrencias
