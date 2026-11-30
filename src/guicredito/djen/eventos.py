"""Conservative, dated evidence extraction. An event is not itself a score."""
import re
from datetime import date

from .modelos import EventoScore, Publicacao
from .sinais import _sem_trecho_padrao, detectar_sinais
from .texto import frases, normalizar
from .partes import construir_parte, partes_do_cabecalho

_MATRICULA = re.compile(r"matricula\s*(?:n[ºo°.]*\s*)?([\d.]+)")
_CARTORIO = re.compile(r"(\d+)\s*[ºo°]?\s*(?:cartorio|oficio|cri)")
_OUTRO = re.compile(r"outro processo|autos de outro|processo diverso|imovel de terceiro|imovel do credor")
_HIPOTESE = re.compile(r"se houver|caso haja|eventua[li]|na hipotese|se localizado")
_NEGACAO = re.compile(r"nao (?:houve|foi|foram|ha)\b|indefiro|rejeito|nao homologo")
_PEDIDO = re.compile(r"requer(?:eu|ido|imento)?\b|pede\b|solicita\b|pedido de")
_IMOVEL = re.compile(r"\bimove[li]s?\b|\bmatricula\b|\bapartamento\b|\bterreno\b")
_VEICULO = re.compile(r"\bveiculo|renajud|automovel|motocicleta|caminhonete|caminhao|\bcarro\b|salario|faturamento|cotas sociais")
_FUTURO = re.compile(r"\b(?:sera|serao|devera|deverao)\b|para (?:elaborar|realizar|produzir|apresentar)|elaboracao do laudo")
_RETROSPECTIVO = re.compile(r"como ja decidido|consta.{0,30}penhora|certidao de \d{4}|em \d{4}\b")
_CNJ = re.compile(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}|\b\d{20}\b")


def _identidade(texto):
    m = _MATRICULA.search(texto)
    if not m:
        return None
    numero = m[1].replace(".", "")
    c = _CARTORIO.search(texto)
    return f"matricula:{numero}:cartorio:{c[1] if c else '?'}"


def _data_acordo(texto, publicacao):
    m = re.search(r"homologad[oa].{0,35}?em\s+(\d{2})/(\d{2})/(\d{4})", texto)
    if m:
        try:
            return date(int(m[3]), int(m[2]), int(m[1])), False
        except ValueError:
            return None, False
    if _RETROSPECTIVO.search(texto):
        return None, False
    if re.search(r"\bhomologo\b", texto):
        return publicacao, True
    return None, False


def extrair_eventos(pub: Publicacao) -> tuple[EventoScore, ...]:
    eventos = []
    nomes = [d.nome for d in pub.destinatarios if d.polo == "P"] + partes_do_cabecalho(pub.texto)[1]
    partes = {normalizar(p.nome) for n in nomes if (p := construir_parte(n, pub.texto)) is not None}
    for frase in frases(pub.texto):
        norm = _sem_trecho_padrao(normalizar(frase))
        if not norm.strip() or _OUTRO.search(norm):
            continue
        if any(re.sub(r"\D", "", m[0]) != pub.numero_processo for m in _CNJ.finditer(norm)):
            continue
        sinais = {s.chave for s in detectar_sinais(frase)}
        identidade = _identidade(norm)
        sujeitos = sorted(n for n in partes if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", norm))
        sujeito = "; ".join(sujeitos) if sujeitos else ("*" if re.search(r"entre as partes|todos os (?:executados|devedores)", norm) else None)

        def adicionar(chave, contexto="imovel", data_evento=pub.data, aproximada=True):
            eventos.append(EventoScore(chave, pub.numero_processo, data_evento,
                                      pub.data, aproximada, identidade, sujeito if contexto == "acordo" else None,
                                      frase, pub.link, contexto))

        if not _NEGACAO.search(norm) and not _HIPOTESE.search(norm):
            if "acordo_descumprido" in sinais:
                adicionar("acordo_descumprido", "acordo")
            elif "acordo_homologado" in sinais and not _PEDIDO.search(norm):
                dia, aproximada = _data_acordo(norm, pub.data)
                adicionar("acordo_homologado", "acordo", dia, aproximada)
            # Only an explicit relationship to the settlement earns higher levels.
            if re.search(r"(?:acordo|composicao).{0,60}(?:preve|prevendo|mediante|inclui|com (?:penhora|transferencia|adjudicacao))", norm) and _IMOVEL.search(norm) and not _PEDIDO.search(norm):
                adicionar("acordo_com_imovel", "acordo")
                if re.search(r"penhora (?:efetivada|realizada)|(?:transferencia|adjudicacao) (?:realizada|concluida|efetivada)|imovel (?:foi )?(?:transferido|adjudicado)", norm):
                    adicionar("acordo_resultado_patrimonial", "acordo")
        if _HIPOTESE.search(norm) or _NEGACAO.search(norm) or _PEDIDO.search(norm) or _VEICULO.search(norm) or _FUTURO.search(norm):
            continue
        if _RETROSPECTIVO.search(norm) and not re.search(r"\b(?:defiro|determino|lavre|penhore)\b", norm):
            continue
        if "penhora_levantada" in sinais:
            adicionar("penhora_levantada")
            continue
        if not _IMOVEL.search(norm):
            continue
        if re.search(r"(?:cancelo|suspendo|cancelad[oa]|suspens[oa]).{0,35}leilao|leilao.{0,30}(?:cancelad|suspens)", norm):
            adicionar("leilao_cancelado")
        elif re.search(r"\b(?:leilao|praca|hasta)\b", norm):
            if re.search(r"desert|negativ|ausencia de licitantes", norm):
                adicionar("leilao_deserto")
            elif re.search(r"realizad|arrematad", norm):
                adicionar("leilao_realizado")
            elif re.search(r"design|marcad|agendad", norm):
                adicionar("leilao_designado")
        elif re.search(r"nao havendo impugnacao.{0,60}homolog\w*.{0,30}avaliacao", norm):
            adicionar("avaliacao_homologacao_pendente")
        elif re.search(r"laudo de avaliacao|(?:homologo|homologad\w*).{0,30}avaliacao|imovel.{0,25}(?:foi avaliado|ja avaliado)|avaliacao.{0,25}(?:realizada|concluida)", norm):
            adicionar("avaliacao_realizada")
        else:
            if re.search(r"penhor\w*.{0,40}imovel|imovel.{0,30}penhorad", norm):
                adicionar("imovel_penhorado")
            if identidade or ("matricula" in norm and re.search(r"traga|junte|apresente", norm) and re.search(r"do imovel|referido imovel", norm)):
                adicionar("imovel_identificado")
    return tuple(eventos)
