from dataclasses import asdict
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from guicredito.djen.texto import limpar_para_excel
from .modelos import identificador


def exportar_lote(selecao, estado: dict, destino: Path) -> Path:
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    versao = identificador(selecao.id, estado)
    final = destino / versao
    if final.exists():
        manifesto = json.loads((final / "manifesto.json").read_text())
        if all(sha256((final / n).read_bytes()).hexdigest() == h for n, h in manifesto["arquivos"].items()):
            return final / "relatorio.html"
        raise ValueError("Relatório versionado foi alterado")
    linhas = [["Ordem", "Posição original", "Score original", "Processo", "Versão do score", "Estado da aquisição", "Fontes disponíveis", "Documentos individuais", "Fontes lidas", "Local do processo", "Parte: município documental", "Imóvel: município documental", "Pendências / próxima ação"]]
    for c in selecao.casos:
        item = estado.get("casos", {}).get(c.cnj, {})
        locais = item.get("localizacoes", [])
        def municipios(categoria):
            return "; ".join(sorted({f"{o['municipio']}/{o.get('uf') or 'UF não informada'}" for o in locais if o.get("categoria") == categoria and o.get("municipio")})) or "Não informado"
        pendencias = list(item.get("pendencias", []))
        if estado.get("portal_interrompido") and item.get("estado", "aguardando") == "aguardando":
            pendencias.append("Portal interrompido: " + estado["portal_interrompido"] + "; conferir impedimento antes de --tentar-pendentes")
        if not locais:
            pendencias.append("Conferir documentos acessíveis ou fornecer material local")
        linhas.append([c.ordem_lote, c.posicao_original, c.score, c.cnj, c.versao_score, item.get("estado", "aguardando"), len((item.get("coleta") or {}).get("documentos", [])), item.get("documentos_individuais", 0), sum(t["estado_leitura"] == "texto_disponivel" for t in item.get("leituras", [])), municipios("local_processo"), municipios("endereco_parte"), municipios("local_imovel"), "; ".join(dict.fromkeys(pendencias))])
    with TemporaryDirectory(prefix=".relatorio-top30-", dir=destino) as temp:
        pasta = Path(temp) / "pronto"
        pasta.mkdir()
        wb = Workbook()
        ws = wb.active
        ws.title = "Top 30"
        for linha in linhas:
            ws.append([v if type(v) in (int, float) else limpar_para_excel(str(v or "")) for v in linha])
            for celula in ws[ws.max_row]:
                if isinstance(celula.value, str):
                    celula.data_type = "s"
                celula.alignment = Alignment(wrap_text=True, vertical="top")
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="203F50")
            ws.column_dimensions[c.column_letter].width = 26 if c.column < 10 else 44
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        notas = wb.create_sheet("Como ler")
        notas.append(["Cobertura", "Capa/movimentação não equivale a documento individual baixado. Todos os selecionados aparecem, inclusive os pendentes."])
        notas.append(["Escopo", "Fontes externas: processo e município/UF de imóveis. Endereço pessoal detalhado somente em documentos fornecidos. Não comprova residência atual."])
        notas.append(["Detalhes", estado.get("extracao_atual") or "Sem extração disponível"])
        wb.save(pasta / "top30_localizacoes.xlsx")
        html = ['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Lote de localizações</title><style>body{font:15px system-ui;margin:24px;color:#20303b}table{border-collapse:collapse}td,th{padding:8px;border:1px solid #ccd5da;text-align:left;vertical-align:top}th{background:#e8eff2}.tabela{overflow:auto}</style>', '<h1>Lote de localizações documentais</h1>', f'<p>{len(selecao.casos)} processos selecionados. Score original preservado.</p>', '<p>Capa e movimentações não equivalem a documentos individuais. Informação documental não comprova residência atual.</p>', '<p><a href="top30_localizacoes.xlsx">Abrir planilha</a></p>']
        if estado.get("extracao_atual"):
            # Relatório é local; link relativo também funciona se a pasta do lote for movida junta.
            detalhe = os.path.relpath(Path(estado["extracao_atual"]) / "relatorio.html", final)
            html.append(f'<p><a href="{escape(detalhe, quote=True)}">Ver fontes, datas e revisão da extração</a></p>')
        html.extend(f"<p>{escape(str(p))}</p>" for p in estado.get("pendencias", []))
        html.append('<div class="tabela"><table>')
        for i, linha in enumerate(linhas):
            tag = "th" if i == 0 else "td"
            html.append("<tr>" + "".join(f"<{tag}>{escape(str(v)) if v is not None else '—'}</{tag}>" for v in linha) + "</tr>")
        html.append("</table></div></html>")
        (pasta / "relatorio.html").write_text("\n".join(html), encoding="utf-8")
        (pasta / "manifesto.json").write_text(json.dumps({"id": versao, "arquivos": {n: sha256((pasta / n).read_bytes()).hexdigest() for n in ("relatorio.html", "top30_localizacoes.xlsx")}}))
        os.replace(pasta, final)
    return final / "relatorio.html"
