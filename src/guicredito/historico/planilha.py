"""Write ``pessoas.xlsx``: one row per debtor, one row per case, and Como ler.

Counts of marks (acordo, pagamento...) are over the opened cases only.
No score: this sheet is the raw material for a good/bad payer score.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.worksheet import Worksheet

from guicredito.djen.texto import formatar_cnj
from guicredito.historico.modelos import Pessoa

COLUNAS_PESSOAS = (
    "Pessoa", "Casos DJEN", "Processos no e-SAJ", "Foros diferentes", "Como passiva", "Como ativa",
    "Abertos", "Acordos", "Pagamentos", "Sem bens", "Penhoras", "Ativos", "Arquivados/extintos",
    "Conferir no eproc", "Mais antigo", "Mais recente", "Situação da busca", "Link da busca",
)
COLUNAS_PROCESSOS = (
    "Pessoa", "Processo", "Polo", "Rótulo no site", "Classe", "Assunto", "Recebido em", "Foro", "Vara",
    "Aberto?", "Situação", "Marcas", "Movimento que gerou a marca", "Link",
)
_SITUACAO = {"consultada": "consultada", "nenhum_processo": "nenhum processo", "nao_consultada": "não consultada",
             "muitos_processos": "nome comum demais (o site não lista)"}
_COMO_LER = (
    ("O que é", "Os devedores dos casos de maior pontuação do DJEN, procurados pelo nome no e-SAJ (1º grau do TJSP). Não há nota: são os números para pensar um score de bom ou mau pagador."),
    ("Processos no e-SAJ", "Processos em que o nome da parte é igual ao do devedor (sem acento e sem diferença de maiúsculas). Nomes parecidos ficam fora. \"N+ (site: T)\" quer dizer que a lista foi cortada no limite de páginas."),
    ("Foros diferentes", "Em quantos foros o nome aparece. Muitos foros podem indicar homônimo."),
    ("Como passiva / ativa", "Polo pelo rótulo do site: executado, réu, requerido... é passiva; exequente, autor, requerente... é ativa."),
    ("Abertos", "Processos abertos para ler as movimentações: até 10 em que a pessoa é passiva, os mais recentes, e sempre o processo do DJEN."),
    ("Acordos, Pagamentos, Sem bens, Penhoras", "Contados só nos processos abertos. Petição ou pedido não conta, só decisão ou certidão. A aba Processos mostra o movimento que gerou cada marca."),
    ("Ativos, Arquivados/extintos", "Situação dos processos abertos, pela etiqueta do site ou pelas movimentações."),
    ("Conferir no eproc", "Processos que passaram para o eproc. O eproc tem captcha e não é consultado automaticamente: abra no navegador."),
    ("Aviso: homônimo", "Nome igual pode ser outra pessoa. Sem CPF não dá para confirmar. Confira antes de concluir qualquer coisa."),
    ("Aviso: o que falta", "\"0 acordos\" quer dizer nenhum acordo só nos processos abertos, não na vida da pessoa. Processos do eproc, de outros tribunais e do 2º grau não aparecem."),
    ("Situação da busca", "consultada; nenhum processo; nome comum demais (o e-SAJ pede para refinar e não lista nada: provável homônimo); não consultada (a rodada parou antes); captcha ou bloqueado (o site barrou e a rodada parou)."),
)


def _ano(processos, funcao):
    anos = [p.recebido_em.year for p in processos if p.recebido_em]
    return funcao(anos) if anos else None


def _linha_pessoa(p: Pessoa) -> list[object]:
    ps = p.processos
    abertos = [x for x in ps if x.aberto]
    da_lista = sum(x.origem == "lista" for x in ps)
    conta = lambda marca: sum(marca in x.marcas for x in abertos)  # noqa: E731
    return [
        p.devedor.nome,
        "; ".join(f"#{c.posicao} · {c.pontos} pts" for c in p.devedor.casos),
        f"{da_lista}+ (site: {p.total_site})" if p.truncada else da_lista,
        len({x.foro for x in ps if x.foro}),
        sum(x.polo == "passivo" for x in ps),
        sum(x.polo == "ativo" for x in ps),
        len(abertos),
        conta("acordo"), conta("pagamento"), conta("sem_bens"), conta("penhora"), conta("ativo"),
        sum(bool({"arquivado", "extinto"} & set(x.marcas)) for x in abertos),
        sum(x.status == "conferir_eproc" for x in ps),
        _ano(ps, min), _ano(ps, max),
        _SITUACAO.get(p.situacao_busca, p.situacao_busca),
        "abrir busca",
    ]


def _cabecalho(ws: Worksheet, colunas) -> None:
    ws.append(list(colunas))
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"


def escrever(caminho: Path, pessoas: list[Pessoa]) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Pessoas"
    _cabecalho(ws, COLUNAS_PESSOAS)
    link = COLUNAS_PESSOAS.index("Link da busca") + 1
    for p in pessoas:
        ws.append(_linha_pessoa(p))
        ws.cell(ws.max_row, link).hyperlink = p.url_busca
    for i, largura in enumerate((34, 22, 18), start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = largura

    wp = wb.create_sheet("Processos")
    _cabecalho(wp, COLUNAS_PROCESSOS)
    col_link = COLUNAS_PROCESSOS.index("Link") + 1
    for p in pessoas:
        for x in p.processos:
            wp.append([
                p.devedor.nome, formatar_cnj(x.processo), x.polo, x.rotulo, x.classe, x.assunto,
                x.recebido_em, x.foro, x.vara, "sim" if x.aberto else "não",
                x.situacao or ("conferir no eproc" if x.status == "conferir_eproc" else x.status),
                ", ".join(x.marcas), " | ".join(x.trechos), "abrir" if x.url else "",
            ])
            if x.url:
                wp.cell(wp.max_row, col_link).hyperlink = x.url
            wp.cell(wp.max_row, 7).number_format = "DD/MM/YYYY"
    for i, largura in enumerate((34, 28, 10, 12, 30, 24, 12, 22, 28, 8, 16, 30, 60), start=1):
        wp.column_dimensions[wp.cell(1, i).column_letter].width = largura

    wc = wb.create_sheet("Como ler")
    for titulo, texto in _COMO_LER:
        wc.append([titulo, texto])
        wc.cell(wc.max_row, 1).font = Font(bold=True)
        wc.cell(wc.max_row, 2).alignment = Alignment(wrap_text=True)
    wc.column_dimensions["A"].width = 38
    wc.column_dimensions["B"].width = 100
    wb.save(caminho)
