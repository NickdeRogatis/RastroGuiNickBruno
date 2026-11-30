"""Ranking → fontes acessíveis → extração por origem → relatório com retomada."""
from dataclasses import asdict, replace
from html import escape
import json
import os
import shutil
from pathlib import Path

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.aprofundamento.fluxo import gravar_json
from .coleta import coletar_caso, diagnostico_acesso
from .documentos import baixar_documento, converter_documento
from .entrada import ler_manifesto
from .estado_lote import carregar_coleta, iniciar_estado, ler_cache, ler_json, texto_do_cache
from .fluxo import _bloquear, processar, revisar
from .preparacao import preparar_extracao, hash_texto
from .relatorio_lote import exportar_lote
from .selecao import selecionar_top
from .transporte import ClienteLote

PARAR_PORTAL = {"captcha", "bloqueado", "erro_rede", "erro_http", "acesso_restrito", "redirecionamento_manual", "layout_nao_reconhecido"}
CONCLUIDOS = {"coletado", "sem_documentos_publicos", "nao_localizado", "eproc_pendente_validacao"}


def _importar_cache(resultado, pasta):
    documentos = []
    for d in resultado.documentos:
        fonte = Path(d.caminho_bruto)
        destino = pasta / (d.sha256_bruto + "".join(fonte.suffixes))
        destino.parent.mkdir(parents=True, exist_ok=True)
        if fonte.resolve() != destino.resolve():
            shutil.copyfile(fonte, destino)
        documentos.append(replace(d, caminho_bruto=str(destino)))
    return replace(resultado, documentos=tuple(documentos))


class _Orcamento:
    def __init__(self, cliente, estado, persistir):
        self.cliente, self.estado, self.persistir = cliente, estado, persistir

    def _chamar(self, metodo, *args):
        if self.estado["requisicoes"] >= 300:
            raise FalhaConsulta("limite_atingido", "Orçamento de 300 requisições esgotado; não iniciar outra consulta")
        self.estado["requisicoes"] += 1
        self.persistir()
        return getattr(self.cliente, metodo)(*args)

    def iniciar(self):
        return self._chamar("iniciar")

    def get(self, url):
        return self._chamar("get", url)

    def get_bytes(self, url):
        return self._chamar("get_bytes", url)


def _transferir_revisoes(estado, atual, saida):
    meta = ler_json(atual / "manifesto.json")
    docs = {d["id"]: d for d in meta["documentos"]}
    entidades = {e["id"]: e for e in meta["entidades"]}
    ocorrencias = {o["id"]: o for o in ler_json(atual / "ocorrencias.json")}
    revisoes = []
    for antiga in estado["historico_extracoes"]:
        antiga = Path(antiga).resolve()
        if antiga == atual or not antiga.is_relative_to((saida / "extracoes").resolve()):
            continue
        anterior = ler_json(antiga / "manifesto.json")
        antes_docs = {d["id"]: d for d in anterior["documentos"]}
        antes_entidades = {e["id"]: e for e in anterior["entidades"]}
        antes_oc = {o["id"]: o for o in ler_json(antiga / "ocorrencias.json")}
        for r in ler_json(antiga / "revisoes.json"):
            o = ocorrencias.get(r["ocorrencia_id"])
            if o and o == antes_oc.get(o["id"]) and docs[o["documento_id"]] == antes_docs.get(o["documento_id"]) and entidades.get(o["entidade_id"]) == antes_entidades.get(o["entidade_id"]) and r["sha256_documento"] == docs[o["documento_id"]]["sha256"]:
                if r not in revisoes:
                    revisoes.append(r)
    if revisoes:
        arquivo = saida / "revisoes_a_transferir.json"
        gravar_json(arquivo, revisoes)
        revisar(atual, arquivo)


def rodar_lote(planilha: Path, saida: Path, *, top: int = 30, documentos_fornecidos: Path | None = None, cache: Path | None = None, tentar_pendentes: bool = False, cliente=None) -> Path:
    selecao = selecionar_top(planilha, top)
    if documentos_fornecidos is not None:
        ler_manifesto(Path(documentos_fornecidos))
    cache_local = ler_cache(cache, selecao.casos)
    saida = Path(saida).absolute()
    with _bloquear(saida):
        saida = saida.resolve()
        e = iniciar_estado(selecao, saida)
        def persistir():
            gravar_json(saida / "estado.json", e)
        if tentar_pendentes:
            e["portal_interrompido"] = None
        else:
            bloqueios = [r.interromper_portal for r in cache_local.values() if r.interromper_portal]
            bloqueios.extend((item.get("coleta") or {}).get("interromper_portal") for item in e["casos"].values())
            e["portal_interrompido"] = e["portal_interrompido"] or next((b for b in bloqueios if b), None)
        transporte = None
        iniciou = False
        def preparar_transporte():
            nonlocal transporte, iniciou
            if e["portal_interrompido"]:
                return False
            if transporte is None:
                transporte = _Orcamento(cliente if cliente is not None else ClienteLote(), e, persistir)
            if not iniciou:
                try:
                    impedimento = diagnostico_acesso(transporte.iniciar())
                except FalhaConsulta as erro:
                    impedimento = erro.status
                iniciou = True
                if impedimento:
                    e["portal_interrompido"] = impedimento
                    persistir()
            return not e["portal_interrompido"]
        textos = []
        for c in selecao.casos:
            item = e["casos"][c.cnj]
            r = None
            if item.get("coleta"):
                try:
                    r = carregar_coleta(item["coleta"], c)
                except (OSError, ValueError, TypeError, KeyError):
                    item.update(estado="evidencia_invalida", localizacoes=[], pendencias=["Cache ausente, alterado ou sem vínculo; confira antes de --tentar-pendentes."])
                    if not tentar_pendentes:
                        persistir()
                        continue
            elif c.cnj in cache_local:
                r = _importar_cache(cache_local[c.cnj], saida / "fontes" / c.cnj / "cache")
            # Links já descobertos podem ser retomados sem consultar novamente a capa.
            precisa_consultar = r is None or (tentar_pendentes and r.estado not in CONCLUIDOS and not r.recursos)
            if precisa_consultar and preparar_transporte():
                pasta = saida / "fontes" / c.cnj / "tentativas" / str(e["requisicoes"])
                novo = coletar_caso(c, transporte, pasta)
                if r and r.documentos and not novo.documentos:
                    novo = replace(novo, estado="parcial", documentos=r.documentos, recursos=r.recursos, pendencias=(*r.pendencias, *novo.pendencias))
                elif r:
                    anteriores_docs = [d for d in r.documentos if d.tipo == "documento_publico" and d.id not in {d.id for d in novo.documentos}]
                    novo = replace(novo, documentos=(*novo.documentos, *anteriores_docs))
                r = novo
                if r.interromper_portal:
                    e["portal_interrompido"] = r.interromper_portal
            if r is None:
                item["pendencias"] = ["Consulta pendente: " + str(e["portal_interrompido"] or "aguardando")]
                persistir()
                continue
            docs, pendencias = list(r.documentos), list(r.pendencias)
            estados_recursos = item.setdefault("recursos", {})
            faltantes = [q for q in r.recursos[:8] if not any(d.recurso_id == q["recurso_id"] for d in docs)]
            elegiveis = [q for q in faltantes if tentar_pendentes or q["recurso_id"] not in estados_recursos]
            if elegiveis and preparar_transporte():
                for recurso in r.recursos[:8]:
                    if recurso not in elegiveis:
                        continue
                    try:
                        docs.append(baixar_documento(recurso, transporte, saida / "fontes" / c.cnj / "documentos"))
                        estados_recursos[recurso["recurso_id"]] = "coletado"
                    except FalhaConsulta as erro:
                        estados_recursos[recurso["recurso_id"]] = erro.status
                        if erro.status in PARAR_PORTAL or (erro.status == "limite_atingido" and e["requisicoes"] >= 300):
                            e["portal_interrompido"] = erro.status
                            break
            pendencias = [p for p in pendencias if not p.startswith("Documento:")]
            pendencias.extend(f"Documento: {v}" for v in estados_recursos.values() if v != "coletado")
            if len(r.recursos) > 8:
                pendencias.append("limite_atingido: mais de oito documentos individuais disponíveis")
            if r.recursos:
                incompleto = any(not any(d.recurso_id == q["recurso_id"] for d in docs) for q in r.recursos)
                r = replace(r, estado="parcial" if incompleto else "coletado")
            r = replace(r, documentos=tuple(docs), pendencias=tuple(dict.fromkeys(pendencias)))
            item.update(estado=r.estado, coleta=asdict(r), pendencias=list(r.pendencias), documentos_individuais=sum(d.tipo == "documento_publico" for d in r.documentos))
            anteriores = {t["documento"]["id"]: t for t in item.get("leituras", [])}
            leituras = []
            for d in r.documentos:
                t = texto_do_cache(anteriores.get(d.id, {}), d) or converter_documento(d, saida / "textos" / c.cnj)
                leituras.append(asdict(t))
                textos.append(t)
                if t.estado_leitura != "texto_disponivel":
                    item["pendencias"].append("Leitura: " + t.estado_leitura + (" — " + t.motivo if t.motivo else ""))
            item["leituras"] = leituras
            gravar_json(saida / "fontes" / c.cnj / "coleta.json", asdict(r))
            persistir()
            print(f"Caso {c.ordem_lote}/{len(selecao.casos)}: {item['estado']}; {item['documentos_individuais']} documento(s) individual(is)", flush=True)
        brutos, hashes = set(e["proveniencia"]["brutos"]), set(e["proveniencia"]["textos"])
        for t in textos:
            if t.documento.origem == "tribunal_publico":
                brutos.add(t.documento.sha256_bruto)
                if t.paginas:
                    hashes.add(hash_texto("\n".join(t.paginas)))
        e["proveniencia"] = {"brutos": sorted(brutos), "textos": sorted(hashes)}
        preparacao = preparar_extracao(selecao, tuple(textos), documentos_fornecidos, saida / "entradas", proveniencia=e["proveniencia"])
        entrada = Path(preparacao.manifesto)
        atual = saida / "extracoes" / entrada.parent.name
        processar(entrada, atual)
        _transferir_revisoes(e, atual, saida)
        ocorrencias = ler_json(atual / "ocorrencias.json")
        # Recusas documentais permanecem no detalhe, mas não são resumidas como atribuição.
        from .revisao import revisoes_ativas
        from .modelos import OcorrenciaLocal, DocumentoLocal, RevisaoLocal
        meta = ler_json(atual / "manifesto.json")
        ativas = revisoes_ativas(tuple(RevisaoLocal(**r) for r in ler_json(atual / "revisoes.json")), tuple(OcorrenciaLocal(**o) for o in ocorrencias), tuple(DocumentoLocal(**d) for d in meta["documentos"]))
        for c in selecao.casos:
            e["casos"][c.cnj]["localizacoes"] = [o for o in ocorrencias if o["processo"] == c.cnj and (o["id"] not in ativas or ativas[o["id"]].decisao != "atribuicao_incorreta")]
        e["extracao_atual"] = str(atual)
        if str(atual) not in e["historico_extracoes"]:
            e["historico_extracoes"].append(str(atual))
        e["pendencias"] = list(preparacao.pendencias)
        persistir()
        gravar_json(saida / "indice.json", {"versao": 1, "resultados": [f"fontes/{c.cnj}/coleta.json" for c in selecao.casos if (saida / "fontes" / c.cnj / "coleta.json").is_file()]})
        relatorio = exportar_lote(selecao, e, saida / "relatorios")
        relativo = relatorio.relative_to(saida)
        ponteiro = saida / ".relatorio.html.tmp"
        ponteiro.write_text(f'<!doctype html><meta charset="utf-8"><title>Resultado do lote</title><a href="{escape(str(relativo), quote=True)}">Abrir relatório e planilha do lote</a>', encoding="utf-8")
        os.replace(ponteiro, saida / "relatorio.html")
        return relatorio
