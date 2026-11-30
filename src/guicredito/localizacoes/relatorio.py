"""Relatórios locais: resumo por entidade e detalhes documentais rastreáveis."""

from html import escape
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from guicredito.djen.texto import limpar_para_excel
from .consolidacao import consolidar
from .modelos import LoteLocal, OcorrenciaLocal, RevisaoLocal
from .revisao import revisoes_ativas

AVISO = "Endereço informado no documento não comprova residência atual, propriedade ou disponibilidade do imóvel."


def tabelas(lote: LoteLocal, ocorrencias: tuple[OcorrenciaLocal, ...], revisoes: tuple[RevisaoLocal, ...]):
    docs = {d.id: d for d in lote.documentos}
    entidades = {e.id: e for e in lote.entidades}
    por_id = {o.id: o for o in ocorrencias}
    ativas = revisoes_ativas(revisoes, ocorrencias, lote.documentos)
    aceitas = tuple(o for o in ocorrencias if o.id not in ativas or ativas[o.id].decisao != "atribuicao_incorreta")
    resumo = [["Processo", "Tipo de entidade", "Entidade", "Município/UF informado", "Situação documental", "Ocorrências", "Pendências"]]
    pendencias = [["Processo", "Documento / entidade", "Pendência"]]
    pendencias.extend([p.processo, p.documento_id, p.motivo] for p in lote.pendencias)
    for r in consolidar(aceitas, lote.entidades):
        entidade = entidades.get(r.entidade_id)
        itens = [por_id[id_] for id_ in r.ocorrencia_ids]
        processo = entidade.processo if entidade else itens[0].processo
        nome = entidade.nome if entidade else "Sem atribuição à entidade selecionada"
        municipios = sorted({f"{o.municipio}/{o.uf or 'UF não informada'}" for o in itens if o.municipio})
        resumo.append([processo, entidade.tipo if entidade else itens[0].categoria, nome, "; ".join(municipios) or "Não determinado", r.situacao, "; ".join(r.ocorrencia_ids), "; ".join(r.pendencias)])
        pendencias.extend([processo, r.entidade_id, p] for p in r.pendencias)
    detalhe = [["Ocorrência", "Processo", "Entidade ID", "Entidade", "Categoria", "Finalidade", "Endereço informado no documento", "Logradouro", "Número", "Complemento", "Bairro", "CEP", "Município", "UF", "Documento", "Caminho", "SHA256", "Data do documento", "Data do evento", "Resultado da diligência", "Página/seção", "Trecho", "Revisão documental", "Motivo da revisão"]]
    for o in ocorrencias:
        d = docs[o.documento_id]
        e = entidades.get(o.entidade_id)
        r = ativas.get(o.id)
        detalhe.append([o.id, o.processo, o.entidade_id, e.nome if e else None, o.categoria, o.finalidade, o.endereco_original, o.logradouro, o.numero, o.complemento, o.bairro, o.cep, o.municipio, o.uf, d.id, d.caminho, d.sha256, d.data_documento, o.data_evento, o.resultado_diligencia, o.pagina_secao, o.trecho, r.decisao if r else "a_conferir", r.motivo if r else None])
        if not d.data_documento:
            pendencias.append([o.processo, d.id, "Data do documento não informada."])
        if not r or r.decisao != "atribuicao_confirmada":
            pendencias.append([o.processo, o.id, "Revisar atribuição/transcrição documental." if not r else r.decisao + ": " + r.motivo])
    detalhe[0].extend(["Origem", "Fonte bruta", "SHA256 bruto", "URL da fonte", "Coletado em", "Vínculo CNJ"])
    for linha, o in zip(detalhe[1:], ocorrencias):
        d = docs[o.documento_id]
        fonte = d.fonte_original or {}
        linha.extend([d.origem, fonte.get("caminho"), fonte.get("sha256_bruto"), fonte.get("url"), fonte.get("coletado_em"), fonte.get("vinculo_cnj")])
    # Histórico permanece disponível, mas revisão de fonte alterada não é aplicada.
    for r in revisoes:
        if r.ocorrencia_id not in por_id or docs[por_id[r.ocorrencia_id].documento_id].sha256 != r.sha256_documento:
            pendencias.append([None, r.ocorrencia_id, "Revisão inativa: ocorrência/fonte alterada ou retirada; conferir nova evidência."])
    vistos = set()
    pendencias = [linha for linha in pendencias if not (tuple(linha) in vistos or vistos.add(tuple(linha)))]
    como = [["Informação", "Como interpretar"],
        ["Limite", AVISO],
        ["Localização do processo", "Foro/comarca explícitos. Não completam endereço de parte ou imóvel."],
        ["Endereço informado no documento", "Declaração na fonte, com sua finalidade e data. Não é endereço atual verificado."],
        ["Localização do imóvel", "Descrição documental ligada à entidade fornecida. Não comprova domínio."],
        ["Revisão", "Confirma ou recusa atribuição/transcrição. Recusas saem do resumo, permanecem no detalhe e no histórico."],
        ["Pendências", "Texto não reconhecido, falta de fonte/data e ambiguidades exigem revisão. Não informado não significa inexistente."],
        ["Origem", "Fornecido pelo usuário: extração documental detalhada. Tribunal público: somente localização do processo e município/UF do imóvel. Sem OCR ou atualização de score."],
    ]
    return {"Resumo": resumo, "Ocorrências": detalhe, "Pendências": pendencias, "Como ler": como}


def exportar(pasta: Path, lote: LoteLocal, ocorrencias: tuple[OcorrenciaLocal, ...], revisoes: tuple[RevisaoLocal, ...]) -> None:
    dados = tabelas(lote, ocorrencias, revisoes)
    wb = Workbook()
    wb.remove(wb.active)
    for nome, linhas in dados.items():
        ws = wb.create_sheet(nome)
        for linha in linhas:
            ws.append([limpar_para_excel(str(v)) if v is not None else None for v in linha])
            for celula in ws[ws.max_row]:
                # Conteúdo externo nunca é fórmula, mesmo se começar com =, +, - ou @.
                if celula.value is not None:
                    celula.data_type = "s"
                celula.alignment = Alignment(vertical="top", wrap_text=True)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="203F50")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for coluna in ws.columns:
            ws.column_dimensions[coluna[0].column_letter].width = min(65, max(18, len(str(coluna[0].value)) + 4))
    wb.save(pasta / "localizacoes.xlsx")
    partes = ['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Localizações documentais</title>',
        '<style>body{font:15px system-ui;margin:32px;color:#20303b}table{border-collapse:collapse;font-size:13px}th,td{border:1px solid #ccd5da;padding:8px;text-align:left;vertical-align:top}th{background:#e8eff2}section{overflow:auto;margin:24px 0}p{max-width:900px}</style>',
        "<h1>Localizações documentais</h1>", f"<p>{escape(AVISO)}</p>", f"<p>Lote: {escape(lote.lote_id)}</p>"]
    for nome, linhas in dados.items():
        partes.append(f"<section><h2>{escape(nome)}</h2><table>")
        for indice, linha in enumerate(linhas):
            tag = "th" if indice == 0 else "td"
            partes.append("<tr>" + "".join(f"<{tag}>{escape(str(v)) if v is not None else '—'}</{tag}>" for v in linha) + "</tr>")
        partes.append("</table></section>")
    partes.append("</html>")
    (pasta / "relatorio.html").write_text("\n".join(partes), encoding="utf-8")
