"""Informational evidence only: no score, exclusion, network or implicit identity.

Extraction deliberately accepts a small set of explicit phrases. Unresolved
identity/property/chronology remains reviewable rather than asserting a fact.
"""
import re
from collections import defaultdict
from dataclasses import replace
from datetime import date

from .eventos import _identidade
from .modelos import AlertaCaso, Caso, EvidenciaAlerta, Parte, Publicacao, VinculoAlertaRevisado
from .partes import construir_parte, partes_do_cabecalho
from .texto import frases, normalizar

VERSAO_ALERTAS = "alertas-v1"
TIPOS = ("condominio", "recuperacao_judicial", "falencia")
ROTULOS = dict(zip(TIPOS, ("Dívida condominial no imóvel", "Recuperação judicial", "Falência")))
ESTADOS = {
    "confirmado": "Confirmado na fonte",
    "conferir": "Indício — conferir",
    "historico": "Histórico — situação posterior registrada",
    "sem_informacao": "Sem informação nas fontes lidas",
}
_NEGACAO = re.compile(r"\bnao (?:esta|se encontra|ha|existe|possui|houve|foi|decret|defir)|inexistencia|ausencia de|\bindefir\w*|\brejeit\w*|se houver|caso haja|hipotese|eventual|possivel")
_STATUS_NEGADO = re.compile(r"\bnao (?:esta em|se encontra em|possui|ha|existe)\b")
_PEDIDO = re.compile(r"\brequer\w*|\bpedido\b|\bpede\b|\bsolicita\w*|\balega\w*")
_CNJ = re.compile(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}|\b\d{20}\b")
_GATILHO = re.compile(r"condominia|recupera[çc][aã]o judicial|fal[eê]ncia", re.I)


def _data_explicita(texto):
    if re.search(r"fundad|constituid|nascid|distribuid", texto):
        return None
    datas = re.findall(r"\bem (\d{2})/(\d{2})/(\d{4})\b", texto)
    if len(datas) == 1:
        try:
            d, m, a = map(int, datas[0])
            return date(a, m, d)
        except ValueError:
            pass
    return None


def _sujeito_do_fato(nome, texto, fato):
    """A name elsewhere in the sentence is not the subject of the event."""
    for achado in re.finditer(r"(?<!\w)" + re.escape(normalizar(nome)) + r"(?!\w)", texto):
        if achado.start() >= fato.end():
            ponte = texto[fato.end():achado.start()].strip()
            if re.fullmatch(r"(?:em aberto |vencid[ao] |quitad[ao] )?(?:de|da|do|da empresa|do devedor|da devedora)", ponte):
                return True
        elif achado.end() <= fato.start():
            ponte = texto[achado.end():fato.start()].strip(' ,:()')
            ponte = re.sub(r'^(?:cpf|cnpj)\s*:?\s*[\d./-]+\s*[,)]?\s*', '', ponte)
            if re.fullmatch(r"(?:(?:nao )?(?:esta em|se encontra em|possui)|encontra-se em|em|requer|requereu|requer a|teve (?:a |sua )?|tem|deve|com|requer declaracao de quitacao da)", ponte):
                return True
    return False


def extrair_alertas(pub: Publicacao) -> tuple[EvidenciaAlerta, ...]:
    # Most of the gazette is unrelated. Avoid parsing parties in every act.
    if not _GATILHO.search(pub.texto):
        return ()
    credores, devedores = partes_do_cabecalho(pub.texto)
    nomes = [(d.nome, "devedor" if d.polo == "P" else "credor")
             for d in pub.destinatarios if d.polo in {"A", "P"}]
    nomes += [(n, "credor") for n in credores] + [(n, "devedor") for n in devedores]
    partes = {}
    for nome, polo in nomes:
        p = construir_parte(nome, pub.texto)
        if p:
            partes[(normalizar(p.nome), polo)] = (p, polo)
    evidencias = []
    for trecho in frases(pub.texto):
        norm = normalizar(trecho)
        negado = bool(_STATUS_NEGADO.search(norm))
        if _NEGACAO.search(norm) and not negado:
            continue
        for tipo, termo in (("condominio", r"(?:divida|debito|cobranca|cotas?|taxas?|despesas?) condominia[li]s?"),
                            ("recuperacao_judicial", r"recuperacao judicial"), ("falencia", r"falencia")):
            m = re.search(termo, norm)
            if not m:
                continue
            etapa = "mencao"
            if negado:
                etapa = "negacao"
            elif _PEDIDO.search(norm):
                etapa = "pedido"
            elif tipo == "condominio":
                if re.search(r"quitacao integral|integralmente quitad|divida condominial quitada", norm) and not re.search(r"parcial|parcel[ao]|saldo|em aberto", norm):
                    etapa = "quitacao"
                elif re.search(r"em aberto|inadimpl|nao pag|vencid", norm):
                    etapa = "divida"
            elif re.search(r"(?:encerro|declaro encerrada|reverto|revogo|anulo) (?:a )?" + termo, norm):
                etapa = "encerramento"
            elif (tipo == "falencia" and re.search(r"(?:decreto|decretada) (?:a )?falencia", norm)) or (
                    tipo == "recuperacao_judicial" and re.search(r"(?:defiro|deferido) (?:o )?processamento da recuperacao judicial", norm)):
                etapa = "decisao"
            elif re.search(r"esta em recuperacao judicial|encontra-se em recuperacao judicial|em estado de falencia", norm):
                etapa = "situacao"
            # Cited proceedings need review; the publication's own CNJ is not
            # enough to identify the procedure referred to in a passing citation.
            if any(re.sub(r"\D", "", c[0]) != pub.numero_processo for c in _CNJ.finditer(norm)):
                etapa = "mencao"
            if re.search(r"jurisprudencia|outro processo|processo diverso|precedente|citacao", norm):
                etapa = "mencao"
            candidatos = [(p, polo) for p, polo in partes.values() if _sujeito_do_fato(p.nome, norm, m)]
            # More than one named party in the clause is ambiguous. Never spread
            # one party's condition across all recipients.
            p, polo = candidatos[0] if len(candidatos) == 1 else (None, None)
            if not candidatos:
                # Preserve an explicitly named third party without turning it
                # into a debtor. Unrecognized/free-form subjects remain unknown.
                nome_terceiro = re.search(
                    r"(?i:recupera[çc][aã]o judicial|fal[eê]ncia) (?i:de|da empresa|do) ([A-ZÀ-Ü][A-ZÀ-Ü0-9 &/-]{3,})",
                    trecho,
                ) or re.search(r"^([A-ZÀ-Ü][A-ZÀ-Ü0-9 &/-]{3,}) (?i:est[aá] em recupera[çc][aã]o judicial)", trecho)
                if nome_terceiro:
                    p = construir_parte(nome_terceiro[1].strip(), pub.texto)
                    polo = "terceiro"
            imovel_id = _identidade(norm) if tipo == "condominio" and len(re.findall(r"\bmatricula\b", norm)) == 1 else None
            evidencias.append(EvidenciaAlerta(
                tipo, etapa, pub.numero_processo, p.nome if p else None,
                p.documento if p else None, polo, imovel_id,
                _data_explicita(norm), pub.data, trecho, pub.link or f"DJEN {pub.numero_processo}, {pub.data}, publicação {pub.id}",
            ))
    return tuple(dict.fromkeys(evidencias))


def documento_valido(documento):
    """CPF/CNPJ digits and checksum, not just length (no external lookup)."""
    if not documento or not re.fullmatch(r"[0-9./\-]+", documento):
        return False
    doc = re.sub(r"\D", "", documento)
    if len(set(doc)) <= 1 or len(doc) not in (11, 14):
        return False
    nums = [int(c) for c in doc]
    pesos = (list(range(10, 1, -1)), list(range(11, 1, -1))) if len(doc) == 11 else (
        [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    for indice, peso in enumerate(pesos, len(doc) - 2):
        resto = sum(n * p for n, p in zip(nums[:indice], peso, strict=True)) % 11
        if nums[indice] != (0 if resto < 2 else 11 - resto):
            return False
    return True


def _partes(caso):
    partes = [(p, "devedor") for p in caso.devedores
              if p.papel not in {"advogado", "representante", "inventariante", "terceiro", "credor"}]
    if not partes and caso.devedor:
        partes.append((Parte(caso.devedor, caso.so_empresa), "devedor"))
    if caso.credor:
        partes.append((Parte(caso.credor, False), "credor"))
    return partes


def _estado(evidencias, identidade, imovel):
    if not identidade or not imovel or any(e.etapa == "negacao" for e in evidencias):
        return "conferir"
    positivos = [e for e in evidencias if e.etapa in {"divida", "decisao", "situacao"}]
    finais = [e for e in evidencias if e.etapa in {"quitacao", "encerramento"}]
    if finais:
        # A late publication isn't a late fact. Require explicit dates and the
        # same debt identifier for condominium clearance.
        if not positivos or any(e.data_evento is None for e in (*positivos, *finais)):
            return "conferir"
        ultimo = max(finais, key=lambda e: e.data_evento)
        if (ultimo.data_evento > max(e.data_evento for e in positivos)
                and (ultimo.tipo != "condominio" or (ultimo.obrigacao_id and
                     all(e.obrigacao_id == ultimo.obrigacao_id for e in positivos)))):
            return "historico"
        return "conferir"
    return "confirmado" if positivos else "conferir"


def consolidar_alertas(casos: list[Caso], evidencias: tuple[EvidenciaAlerta, ...] | list[EvidenciaAlerta],
                       vinculos: tuple[VinculoAlertaRevisado, ...] = (), *, referencia: date) -> list[Caso]:
    # Index candidates once; avoid scanning the entire gazette for every case.
    por_processo, por_nome, por_doc = defaultdict(list), defaultdict(list), defaultdict(list)
    for e in dict.fromkeys(evidencias):
        if e.data_publicacao > referencia or (e.data_evento and e.data_evento > referencia):
            continue
        por_processo[e.processo_origem].append(e)
        if e.sujeito:
            por_nome[normalizar(e.sujeito)].append(e)
        if documento_valido(e.documento):
            por_doc[re.sub(r"\D", "", e.documento)].append(e)
    saida = []
    for caso in casos:
        partes = _partes(caso)
        revisados = [v for v in vinculos if v.caso_alvo == caso.numero_processo and v.revisado_em <= referencia]
        candidatos = list(por_processo[caso.numero_processo])
        for p, _ in partes:
            candidatos.extend(por_nome[normalizar(p.nome)])
            if documento_valido(p.documento):
                candidatos.extend(por_doc[re.sub(r"\D", "", p.documento)])
        for v in revisados:
            candidatos.extend(e for e in por_processo[v.processo_origem]
                              if e.sujeito and normalizar(e.sujeito) == normalizar(v.sujeito_origem))
        grupos = defaultdict(list)
        for e in dict.fromkeys(candidatos):
            mesmo = e.processo_origem == caso.numero_processo
            matches = [(p, polo) for p, polo in partes if e.sujeito and normalizar(p.nome) == normalizar(e.sujeito)]
            doc_matches = [(p, polo) for p, polo in partes if documento_valido(p.documento)
                           and documento_valido(e.documento) and re.sub(r"\D", "", p.documento) == re.sub(r"\D", "", e.documento)]
            links = [v for v in revisados if v.processo_origem == e.processo_origem and e.sujeito
                     and normalizar(v.sujeito_origem) == normalizar(e.sujeito)
                     and any(normalizar(p.nome) == normalizar(v.sujeito_alvo) and polo == v.polo_alvo for p, polo in partes)]
            identidade, motivo = False, "Sujeito não identificado; conferir a publicação."
            sujeito, polo = e.sujeito, e.polo
            link = links[0] if len(links) == 1 else None
            if link:
                identidade, sujeito, polo = True, link.sujeito_alvo, link.polo_alvo
                motivo = f"Vínculo revisado em {link.revisado_em}: {link.evidencia}"
            elif len(doc_matches) == 1:
                identidade, sujeito, polo = True, doc_matches[0][0].nome, doc_matches[0][1]
                motivo = "Documento íntegro com dígitos verificadores consistentes."
            elif len(matches) == 1:
                sujeito, polo = matches[0][0].nome, matches[0][1]
                identidade = mesmo and e.polo == polo
                # Conflicting documents trump a coincident name even locally.
                if e.documento and matches[0][0].documento and e.documento != matches[0][0].documento:
                    identidade = False
                motivo = "Parte identificada no próprio processo." if identidade else "Nome coincidente; identidade entre processos não confirmada."
            elif not mesmo:
                continue
            imovel = True
            if e.tipo == "condominio":
                alvos = {ev.imovel_id for ev in caso.eventos if ev.imovel_id}
                # Registry numbering is local. Cross-process identity requires a
                # reviewed property link, even when matrícula/cartório coincide.
                imovel = bool(e.imovel_id and not e.imovel_id.endswith(":?") and mesmo and alvos == {e.imovel_id})
                if link and link.imovel_id and link.imovel_id == e.imovel_id:
                    imovel = True
                if not imovel:
                    motivo += " Vínculo inequívoco com o imóvel-alvo pendente."
            chave = (e.tipo, sujeito, polo, e.imovel_id, e.processo_origem)
            grupos[chave].append((e, identidade, imovel, motivo))
        alertas = []
        for (tipo, sujeito, polo, imovel_id, _), registros in grupos.items():
            es = tuple(r[0] for r in registros)
            motivo = " ".join(dict.fromkeys(r[3] for r in registros))
            estado = _estado(es, all(r[1] for r in registros), all(r[2] for r in registros))
            if estado == "conferir":
                motivo += " Etapa, vínculo ou cronologia requer conferência."
            alertas.append(AlertaCaso(tipo, estado, sujeito, polo, imovel_id, tuple(es), motivo))
        saida.append(replace(caso, alertas=tuple(alertas)))
    return saida
