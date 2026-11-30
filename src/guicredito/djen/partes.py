"""Decide which acts are collection cases, and who the parties are.

``pipeline`` calls ``classe_de_cobranca`` on every publication from
``leitura``. Execução de título, cumprimento de sentença (including the
provisional ones) and monitória stay in. Fazenda, alimentos, busca e
apreensão, fiscal and the other names in ``_FORA`` are dropped before
any scoring.

``casos.resumir`` calls the other functions. ``partes_do_cabecalho`` reads
labels such as EXEQUENTE and EXECUTADO out of the act text. ``tipo_credor``
ranks a name as fund, bank, company or person, using ``texto.normalizar``.
``eh_empresa`` does the same for a debtor. A CNPJ counts only for the name
it follows, so the creditor's CNPJ does not turn the debtor into a company.
Company-only debtors are retained in score v2.
"""

import re

from guicredito.djen.modelos import Parte, TipoCredor
from guicredito.djen.texto import normalizar

_BANCO = (
    "banco",
    "caixa economica",
    "cooperativa de credito",
    "sicoob",
    "sicredi",
    "financeira",
    "credito, financiamento e investimento",
)
_FUNDO = (
    "fidc",
    "fundo de investimento",
    "direitos creditorios",
    "securitizadora",
)
_EMPRESA = (
    "ltda",
    "s.a",
    "s/a",
    "eireli",
    "limitada",
    "sociedade anonima",
    "companhia",
    "condominio",
    "associacao",
)
_ENTIDADE = re.compile(
    r"\b(?:instituto|prefeitura|municipio de|fazenda publica|fazenda do estado|uniao federal"
    r"|cooperativa|coop|unimed|sindicato|fundacao|autarquia|previdencia|secretaria"
    r"|departamento|universidade|servico autonomo|clube|igreja|centro de|sociedad|s a)\b"
)
_FORA = (
    "fazenda publica",
    "alimentos",
    "acoes coletivas",
    "execucao fiscal",
    "execucao da pena",
    "penal",
    "busca e apreensao",
    "despejo",
    "procedimento comum",
    "embargos",
)
_DENTRO = (
    "execucao de titulo extrajudicial",
    "monitoria",
)
_CUMPRIMENTO = re.compile(r"cumprimento(?: provisorio)? de (?:sentenca|decisao)")
_ROTULO = re.compile(
    r"\b(REQUERENTES|REQUERENTE|REQUERIDOS|REQUERIDAS|REQUERID[OA](?:\([A-Z]\))?|"
    r"EXEQUENTES|EXEQUENTE|EXECUTADOS|EXECUTADAS|EXECUTAD[OA](?:\([A-Z]\))?|"
    r"AUTORES|AUTOR|RÉUS|REUS|RÉU|REU)\s*:"
)
_PARADA = re.compile(
    r"\b(?!CPF\s*:)(?!CNPJ\s*:)"
    r"(?:[A-ZÁÉÍÓÚÂÊÔÃÕÇÀÜ][A-ZÁÉÍÓÚÂÊÔÃÕÇÀÜ0-9()/.ºª\-]*\s*:|"
    r"ATO ORDINATÓRIO|ATO ORDINATORIO|DESPACHO|DECISÃO|DECISAO|SENTENÇA|SENTENCA)"
)
_DOC_NUMERO = re.compile(r",?\s*\b(?:CNPJ|CPF)\b\s*:?\s*[\d./\-]+", re.IGNORECASE)
_MARCA_NO_MEIO = re.compile(r"\b(?:ltda|s\.a|s/a|eireli|limitada|companhia)\b", re.IGNORECASE)
_PALAVRA_CURTA = re.compile(r"\b(?:epp|mei|cia)\b")
_ME_NO_FIM = re.compile(r"(?:^|\s)me$")


def eh_cumprimento(nome_classe: str) -> bool:
    return bool(_CUMPRIMENTO.search(normalizar(nome_classe)))


def classe_de_cobranca(nome_classe: str) -> bool:
    nome = normalizar(nome_classe)
    if any(marca in nome for marca in _FORA):
        return False
    if _CUMPRIMENTO.search(nome):
        return True
    return any(marca in nome for marca in _DENTRO)


def _empresa_pelo_nome(nome: str) -> bool:
    if any(marca in nome for marca in (*_FUNDO, *_BANCO, *_EMPRESA)):
        return True
    if re.search(r"\bsa\b", nome) or _ENTIDADE.search(nome):
        return True
    return _ME_NO_FIM.search(nome) is not None or _PALAVRA_CURTA.search(nome) is not None


def tipo_credor(nome: str) -> TipoCredor:
    normal = normalizar(nome)
    if any(marca in normal for marca in _FUNDO):
        return TipoCredor.FUNDO
    if any(marca in normal for marca in _BANCO):
        return TipoCredor.BANCO
    if _empresa_pelo_nome(normal):
        return TipoCredor.EMPRESA
    return TipoCredor.PESSOA


def eh_empresa(nome: str, contexto: str = "") -> bool:
    if contexto and nome:
        achados = re.compile(rf"(?<!\w){re.escape(nome)}(?!\w)", re.IGNORECASE).finditer(contexto)
        for achado in achados:
            janela = contexto[achado.end() : achado.end() + 80]
            rotulo = _ROTULO.search(janela)
            if rotulo:
                janela = janela[: rotulo.start()]
            cpf = re.search(r"\bcpf\b", janela, re.IGNORECASE)
            cnpj = re.search(r"\bcnpj\b", janela, re.IGNORECASE)
            if cpf and (cnpj is None or cpf.start() < cnpj.start()):
                return False
            if cnpj and not _MARCA_NO_MEIO.search(janela[: cnpj.start()]):
                return True
    return _empresa_pelo_nome(normalizar(nome))


def _papel(rotulo: str) -> str:
    base = rotulo.split("(")[0]
    if base.startswith("EXECUTAD") or base.startswith("REQUERID") or base in {"RÉU", "REU", "RÉUS", "REUS"}:
        return "devedor"
    return "credor"


def _limpar_nomes(bruto: str) -> list[str]:
    tinha_documento = _DOC_NUMERO.search(bruto) is not None
    sem_doc = " ".join(_DOC_NUMERO.sub(" ", bruto).split()).strip(" ,")
    if not sem_doc:
        return []
    if not tinha_documento:
        return [sem_doc]
    return [
        parte.strip(" ,")
        for parte in re.split(r"\s+\be\b\s+", sem_doc, flags=re.IGNORECASE)
        if parte.strip(" ,")
    ]


def partes_do_cabecalho(texto: str) -> tuple[list[str], list[str]]:
    credores: list[str] = []
    devedores: list[str] = []
    for achado in _ROTULO.finditer(texto):
        inicio = achado.end()
        parada = _PARADA.search(texto, inicio)
        fim = parada.start() if parada else len(texto)
        for nome in _limpar_nomes(texto[inicio:fim]):
            if _papel(achado.group(1)) == "devedor":
                devedores.append(nome)
            else:
                credores.append(nome)
    return credores, devedores


def construir_parte(nome: str, texto: str) -> Parte | None:
    """Keep party identity, never turn a representative into a co-debtor."""
    if re.match(r"(?:inventariante|representante|advogad[oa])\b", normalizar(nome)):
        return None
    nome = re.split(r",?\s+(?:representad[oa]\s+(?:por|pel[oa])|na pessoa d[eo]|inventariante\s*:)", nome, maxsplit=1, flags=re.I)[0]
    nome = _DOC_NUMERO.sub("", nome).strip(" ,;")
    if not nome:
        return None
    # Only a document immediately attached to this exact party name is accepted.
    m = re.search(r"(?<!\w)" + re.escape(normalizar(nome)) + r"\s*,?\s*\(?\s*(?:cpf|cnpj)\s*:?\s*([\d./-]+)", normalizar(texto))
    documento = re.sub(r"\D", "", m[1]) if m else None
    if documento and len(documento) not in (11, 14):
        documento = None
    return Parte(nome, eh_empresa(nome, texto), documento)


def classificar_composicao(devedores: tuple[Parte, ...]) -> tuple[bool, bool]:
    vistos_nomes, vistos_docs = set(), set()
    espolio = False
    quantidade = 0
    for p in devedores:
        nome = normalizar(p.nome)
        if p.papel in {"inventariante", "representante", "advogado", "credor", "terceiro"} or re.match(r"(?:inventariante|representante|advogad[oa])\b", nome):
            continue
        if nome in vistos_nomes or (p.documento and p.documento in vistos_docs):
            continue
        vistos_nomes.add(nome)
        if p.documento:
            vistos_docs.add(p.documento)
        quantidade += 1
        espolio |= nome.startswith("espolio de ")
    return espolio, quantidade >= 2
