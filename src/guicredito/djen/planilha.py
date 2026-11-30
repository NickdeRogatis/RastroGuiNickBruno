"""Write the three-tab workbook that ``pipeline`` returns a path to.

``escrever_planilha`` creates ``saida/casos_djen_{inicio}_a_{fim}.xlsx``.
Casos is one row per ``CasoPontuado`` from ``pontuacao``, in that order.
The Processo cell uses ``texto.formatar_cnj`` and links to the newest act.
Signal columns print the labels from ``sinais``: wear, then assets
(settlement in another case, real estate, final judgment, vehicle), then
discounts and alerts. Green is 75 points or more. Yellow is 50 to 74.

Publicações is the full text of those same cases, from the second zip
read in ``pipeline``. ``texto.limpar_para_excel`` strips characters Excel
refuses, and a cell that would pass 32,767 characters is cut.

Como ler explains each Casos column, repeats the points from
``pontuacao``, and lists the funnel counts stored on ``ResumoRodada``.
"""

from pathlib import Path
from math import ceil

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.worksheet import Worksheet

from guicredito.djen.modelos import (
    Bloco,
    Caso,
    CasoPontuado,
    Publicacao,
    ResumoRodada,
    TipoCredor,
)
from guicredito.djen.texto import formatar_cnj, limpar_para_excel
from guicredito.djen.alertas import TIPOS, ROTULOS, ESTADOS

_LIMITE_EXCEL = 32767
_SUFIXO_CORTE = "[texto cortado]"
_QUEBRA = Alignment(wrap_text=True, vertical="top")
_NEGRITO = Font(bold=True)

_COLUNAS = (
    "#",
    "Pontos",
    "Processo",
    "Início",
    "Comarca",
    "Classe",
    "Credor",
    "Tipo de credor",
    "Devedor",
    "Sinais de desgaste",
    "Sinais de patrimônio",
    "Alertas",
    "Última publicação",
    "Publicações no período",
    "Trecho principal",
    "Versão do score", "Fase do imóvel", "Pontos de acordo", "Pontos de imóvel",
    "Pontos de espólio", "Pontos de codevedor", "Descontos", "Data do acordo",
    "Processo do acordo", "Pendências",
    *ROTULOS.values(),
)
_EXPLICACAO = (
    "Posição na lista, da maior pontuação para a menor.",
    "Score v2: máximo teórico 98; não é probabilidade. Sem faixas de qualidade até calibração.",
    "Número CNJ com máscara. O link abre a publicação mais recente.",
    "Ano da dívida: o mais antigo entre o processo e os autos de origem citados.",
    "Comarca expressa no órgão; sem indicação explícita, preserva o rótulo original. Não informa endereço da parte ou do imóvel.",
    "Classe processual da publicação mais recente.",
    "Credor de maior precedência: fundo, depois banco, empresa e pessoa.",
    "Fundo ⚑, Pessoa ou Empresa. Vazio se não houver credor. Bancos ficam fora.",
    'Devedores identificados, PF ou PJ; composição passiva não prova aval ou sociedade.',
    "Rótulos dos sinais de desgaste.",
    "Acordo em outro processo, imóvel, trânsito em julgado e veículo.",
    "Descontos e alertas (⚠).",
    "Data e tipo da publicação mais recente no período.",
    "Quantas publicações desse processo entraram no período.",
    "Evidência de contribuição efetiva; sem bônus, mostra justificativa ou alerta.",
    "Versão das regras aplicadas.", "Fase consolidada por eventos; incerto exige revisão.",
    "Maior acordo recente confirmado: 20, 30 ou 40.", "Bônus imobiliário exclusivo: 0, 20 ou 25.",
    "Espólio no polo passivo: 5.", "Dois devedores distintos: 5 por caso.",
    "Descontos legados e de fase tardia, sem duplicar avaliação e leilão.",
    "Data do evento; aproximação pela publicação explicitada quando utilizada.",
    "CNJ de origem do acordo pontuado.", "Identidade e ambiguidades a conferir.",
    "Dívida condominial vinculada ao imóvel-alvo; menção a condomínio não basta. Veja evidências e imóvel.",
    "Situação de recuperação judicial da parte identificada; pedido é indício. Veja sujeito, polo e fonte.",
    "Situação de falência da parte identificada; pedido é indício. Veja sujeito, polo e fonte.",
)
_PONTOS = (
    "Acordo vigente no próprio processo exclui o caso; descumprimento posterior permite reentrada.",
    "Acordo externo nos últimos cinco anos: identidade confirmada 20; com imóvel ligado ao acordo 30; com resultado patrimonial comprovado 40. Apenas o maior nível. Nome igual não confirma identidade.",
    "Imóvel identificado antes da avaliação 25; penhora específica sem avaliação 20. Não se somam.",
    "Avaliação realizada/aguardando homologação: sem bônus de imóvel e desconto 20. Leilão designado/realizado/deserto: sem bônus de imóvel e desconto 30. Apenas a maior penalidade de fase.",
    "Penhora levantada por decisão retira o bônus do imóvel atingido; fases ambíguas exigem revisão.",
    "Espólio devedor 5; codevedor confirmado 5 por caso; PJ neutra e admitida na seleção.",
    "Trânsito em julgado 15; cumprimento sem essa confirmação 10. Veículo 3.",
    "Credor (máx. 5): Empresa, Pessoa ou Fundo 5. Credor banco fica fora da planilha.",
    "Desgaste, bem de família e penhora genérica não somam pontos; continuam visíveis como sinais/alertas.",
    "Mantidos descontos: superendividamento −10; sem bens/art. 921 −10; prescrição −10; Defensoria −5; gratuidade do devedor −5; devedor não identificado −15.",
    "Mantido filtro legado de idade por ano: não é cálculo exato em meses.",
    "Total mínimo zero, máximo teórico 98; não é probabilidade de compra. Sem faixas de qualidade até calibração.",
)


def _texto(valor: object) -> object:
    if not isinstance(valor, str):
        return valor
    limpo = limpar_para_excel(valor)
    if len(limpo) <= _LIMITE_EXCEL:
        return limpo
    return limpo[: _LIMITE_EXCEL - len(_SUFIXO_CORTE)] + _SUFIXO_CORTE


def _escrever(ws: Worksheet, valores: list[object]) -> None:
    ws.append([_texto(valor) for valor in valores])


def _cabecalho(ws: Worksheet, colunas: tuple[str, ...] | list[str]) -> None:
    _escrever(ws, list(colunas))
    for cell in ws[1]:
        cell.font = _NEGRITO
    ultima = ws.cell(1, len(colunas)).column_letter
    ws.auto_filter.ref = f"A1:{ultima}{max(ws.max_row, 1)}"
    ws.freeze_panes = "A2"


def _rotulos(caso: Caso, blocos: tuple[Bloco, ...]) -> str:
    return "; ".join(
        sinal.rotulo
        for bloco in blocos
        for sinal in caso.sinais
        if sinal.bloco is bloco
    )


def _patrimonio(item: CasoPontuado) -> str:
    c, p = item.caso, item.pontos
    rotulos = []
    if p.acordo_anterior:
        rotulos.append("acordo recente em outro processo")
    if p.imovel:
        rotulos.append("imóvel " + c.resumo_imovel.fase)
    if p.transito:
        rotulos.append("trânsito em julgado" if p.transito == 15 else "cumprimento de sentença")
    if p.veiculo:
        rotulos.append("veículo")
    if p.espolio:
        rotulos.append("espólio devedor")
    if p.codevedor:
        rotulos.append("codevedor confirmado")
    return "; ".join(rotulos)


def _alertas(caso: Caso) -> str:
    rotulos = [_rotulos(caso, (Bloco.DESCONTO, Bloco.ALERTA))]
    rotulos.extend(s.rotulo for s in caso.sinais if s.chave in {"bem_de_familia", "penhora"})
    if not caso.resumo_imovel.desconto:
        rotulos.extend("leilão mencionado: bem/fase a conferir" for s in caso.sinais if s.chave == "leilao_negativo")
    if caso.resumo_imovel.desconto:
        rotulos.append(f"fase tardia: {caso.resumo_imovel.fase} ({caso.resumo_imovel.desconto})")
    rotulos.extend(f"{ROTULOS[a.tipo]}: {ESTADOS[a.estado]} — {a.sujeito or 'sujeito a conferir'} "
                   f"({a.polo or 'polo a conferir'})" + (f"; {a.imovel_id}" if a.imovel_id else "")
                   for a in caso.alertas)
    return "; ".join(r for r in rotulos if r)


def _trecho_principal(item: CasoPontuado) -> str:
    caso, pontos = item.caso, item.pontos
    candidatos = []
    if pontos.acordo_anterior:
        candidatos.extend((pontos.acordo_anterior, s.trecho) for s in caso.sinais if s.chave == "acordo_outro_processo")
    if pontos.imovel:
        candidatos.extend((pontos.imovel, e.trecho) for e in caso.resumo_imovel.evidencias_pontuadas
                          if e.chave in {"imovel_identificado", "imovel_penhorado"})
    candidatos.extend((s.pontos, s.trecho) for s in caso.sinais
                      if (s.bloco is Bloco.TRANSITO and pontos.transito) or (s.bloco is Bloco.VEICULO and pontos.veiculo))
    if candidatos:
        return '"' + max(candidatos, key=lambda x: x[0])[1] + '"'
    if caso.resumo_imovel.evidencias_pontuadas:
        return '"' + caso.resumo_imovel.evidencias_pontuadas[-1].trecho + '"'
    return _alertas(caso)


def _tipo_credor(caso: Caso) -> str:
    if caso.tipo_credor is None:
        return ""
    if caso.tipo_credor is TipoCredor.FUNDO:
        return "Fundo ⚑"
    return caso.tipo_credor.value


def _devedor(caso: Caso) -> str:
    if caso.devedor is None:
        return "não identificado"
    return caso.devedor


def _valores_score(item: CasoPontuado) -> list[object]:
    caso = item.caso
    return [
                item.pontos.versao, caso.resumo_imovel.fase,
                item.pontos.acordo_anterior, item.pontos.imovel, item.pontos.espolio,
                item.pontos.codevedor, item.pontos.descontos,
                (f"{caso.acordo_evidencias[0].data_evento:%d/%m/%Y}" +
                 (" (aproximada pela publicação)" if caso.acordo_evidencias[0].data_aproximada else "")) if caso.acordo_evidencias else "",
                formatar_cnj(caso.acordo_evidencias[0].processo) if caso.acordo_evidencias else "",
                "; ".join((*caso.pendencias, *caso.resumo_imovel.pendencias)),
    ]


def _valores_alertas(caso: Caso) -> list[str]:
    valores = []
    for tipo in TIPOS:
        estados = {a.estado for a in caso.alertas if a.tipo == tipo}
        # A confirmed event for one subject remains visible even when another
        # subject needs review. The evidence tab preserves each separate state.
        estado = next((e for e in ("confirmado", "conferir", "historico") if e in estados), "sem_informacao")
        valores.append(ESTADOS[estado])
    return valores


def _legenda_alertas(ws: Worksheet, cobertura: str) -> None:
    inicio = ws.max_row + 1
    _escrever(ws, [])
    _escrever(ws, ["Alertas informativos", "Condomínio, recuperação judicial e falência não excluem casos e não alteram a pontuação nem a ordem."])
    explicacoes = (
        "Fato explícito na fonte até a data da rodada, com sujeito e vínculo identificados; não é certidão atualizada.",
        "Pedido, menção ou vínculo/cronologia insuficientes para confirmar; exige revisão.",
        "Quitação/encerramento posterior documentado do mesmo débito/procedimento; evidências anteriores preservadas.",
        "Nada pertinente identificado no material lido; não significa ausência de dívida, RJ ou falência.",
    )
    for estado, explicacao in zip(ESTADOS.values(), explicacoes, strict=True):
        _escrever(ws, [estado, explicacao])
    _escrever(ws, ["Leitura por parte/imóvel", "A coluna resume o estado mais relevante: confirmado, conferir, histórico. Consulte Alertas e Evidências dos alertas para cada sujeito, polo, imóvel, etapa e fonte."])
    _escrever(ws, ["Datas dos alertas", "Data do fato vazia = desconhecida; data da publicação não substitui automaticamente a data do fato."])
    _escrever(ws, ["Cobertura dos alertas", cobertura])
    for row in ws.iter_rows(min_row=inicio, max_row=ws.max_row):
        ws.row_dimensions[row[0].row].height = max(18, 15 * max(
            ceil(len(str(c.value or "")) / (38 if c.column == 1 else 78)) for c in row))
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")


def _aba_evidencias_alertas(ws: Worksheet, casos: list[CasoPontuado]) -> None:
    larguras = (28, 30, 42, 32, 16, 32, 28, 20, 18, 22, 75, 48, 65, 25)
    colunas = ("Caso-alvo", "Tipo", "Estado", "Sujeito", "Polo", "Imóvel", "Processo de origem",
               "Etapa", "Data do fato", "Data da publicação", "Trecho", "Fonte", "Motivo do vínculo", "Dívida identificada")
    _cabecalho(ws, colunas)
    for item in casos:
        for a in item.caso.alertas:
            for e in a.evidencias:
                _escrever(ws, [formatar_cnj(item.caso.numero_processo), ROTULOS[a.tipo], ESTADOS[a.estado],
                               a.sujeito or "a conferir", a.polo or "a conferir", a.imovel_id or "não identificado",
                               formatar_cnj(e.processo_origem), e.etapa, e.data_evento, e.data_publicacao,
                               e.trecho, e.fonte, a.motivo, e.obrigacao_id or ""])
                for cell in ws[ws.max_row]:
                    # Imported text is evidence, never an Excel formula.
                    if isinstance(cell.value, str):
                        cell.data_type = "s"
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                for col in (9, 10):
                    ws.cell(ws.max_row, col).number_format = "DD/MM/YYYY"
                ws.row_dimensions[ws.max_row].height = max(30, min(300, 16 * max(
                    ceil(len(str(cell.value or "")) / (largura - 3))
                    for cell, largura in zip(ws[ws.max_row], larguras, strict=True))))
    for i, largura in enumerate(larguras, 1):
        ws.column_dimensions[ws.cell(1,i).column_letter].width = largura
    ws.auto_filter.ref = f"A1:N{ws.max_row}"


def _aba_casos(ws: Worksheet, casos: list[CasoPontuado]) -> None:
    _cabecalho(ws, _COLUNAS)
    for indice, item in enumerate(casos, start=1):
        caso = item.caso
        _escrever(
            ws,
            [
                indice,
                item.pontos.total,
                formatar_cnj(caso.numero_processo),
                caso.ano_divida,
                caso.comarca,
                caso.classe,
                caso.credor or "",
                _tipo_credor(caso),
                _devedor(caso),
                _rotulos(caso, (Bloco.DESGASTE,)),
                _patrimonio(item),
                _alertas(caso),
                f"{caso.ultima_data:%d/%m} · {caso.ultimo_tipo}",
                caso.n_publicacoes,
                _trecho_principal(item),
                *_valores_score(item),
                *_valores_alertas(caso),
            ],
        )
        processo = ws.cell(indice + 1, 3)
        processo.hyperlink = caso.link
        for coluna in range(10, len(_COLUNAS) + 1):
            ws.cell(indice + 1, coluna).alignment = _QUEBRA
    ultima = ws.cell(1, len(_COLUNAS)).column_letter
    ws.auto_filter.ref = f"A1:{ultima}{ws.max_row}"
    larguras = (6, 10, 28, 10, 28, 40, 32, 18, 32, 36, 36, 36, 24, 16, 48, 30, 20, 16, 16, 16, 16, 16, 32, 28, 55, 44, 44, 44)
    for indice, largura in enumerate(larguras, start=1):
        ws.column_dimensions[ws.cell(1, indice).column_letter].width = largura


def _aba_publicacoes(
    ws: Worksheet,
    casos: list[CasoPontuado],
    publicacoes: dict[str, list[Publicacao]],
) -> None:
    _cabecalho(ws, ["Processo", "Data", "Tipo", "Órgão", "Texto"])
    for item in casos:
        pubs = sorted(publicacoes.get(item.caso.numero_processo, []), key=lambda pub: pub.data)
        for pub in pubs:
            _escrever(
                ws,
                [
                    formatar_cnj(pub.numero_processo),
                    pub.data,
                    pub.tipo,
                    pub.orgao,
                    pub.texto,
                ],
            )
            ws.cell(ws.max_row, 5).alignment = _QUEBRA
    ws.auto_filter.ref = f"A1:E{ws.max_row}"
    for letra, largura in zip("ABCDE", (28, 14, 18, 40, 80), strict=True):
        ws.column_dimensions[letra].width = largura


def _aba_como_ler(ws: Worksheet, resumo: ResumoRodada) -> None:
    _escrever(ws, ["Coluna", "O que significa"])
    for coluna, explicacao in zip(_COLUNAS, _EXPLICACAO, strict=True):
        _escrever(ws, [coluna, explicacao])
    _escrever(ws, [])
    _escrever(ws, ["Como os pontos são calculados"])
    for linha in _PONTOS:
        _escrever(ws, [linha])
    _escrever(ws, [])
    _escrever(ws, [f"Período: {resumo.inicio:%d/%m/%Y} a {resumo.fim:%d/%m/%Y}"])
    _escrever(ws, ["Cadernos usados"])
    if resumo.cadernos:
        for caderno in resumo.cadernos:
            _escrever(
                ws,
                [
                    (
                        f"{caderno.data:%d/%m/%Y} versão {caderno.versao}, "
                        f"{caderno.total_comunicacoes} publicações"
                    )
                ],
            )
    else:
        _escrever(ws, ["Nenhum caderno usado."])
    if resumo.dias_sem_caderno:
        dias = ", ".join(dia.strftime("%d/%m/%Y") for dia in resumo.dias_sem_caderno)
        _escrever(ws, [f"Dias sem caderno: {dias}"])
    else:
        _escrever(ws, ["Dias sem caderno: nenhum"])
    _escrever(ws, [])
    _escrever(ws, ["Publicações lidas", resumo.publicacoes_lidas])
    _escrever(ws, ["Publicações de cobrança", resumo.publicacoes_cobranca])
    _escrever(ws, ["Processos", resumo.processos])
    _escrever(ws, ["Fora por serem só empresa", resumo.processos_so_empresa])
    _escrever(ws, ["Fora por credor banco", resumo.processos_banco])
    _escrever(ws, ["Fora por acordo homologado no próprio processo", resumo.processos_acordo])
    _escrever(ws, ["Fora por ter menos de 1 ano", resumo.processos_recentes])
    _escrever(ws, ["Dias de histórico lidos", resumo.dias_historico])
    _escrever(ws, ["Na planilha", resumo.casos_na_planilha])
    _escrever(ws, ["Versão do score", resumo.versao_score])
    _escrever(ws, ["Cobertura histórica", resumo.cobertura_historica])
    _escrever(ws, [])
    _escrever(ws, [f"Gerado em {resumo.gerado_em:%d/%m/%Y %H:%M}"])
    _legenda_alertas(ws, resumo.cobertura_alertas)
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 88
    for cell in ws["B"]:
        cell.alignment = _QUEBRA


def escrever_planilha(
    caminho: Path,
    casos: list[CasoPontuado],
    publicacoes: dict[str, list[Publicacao]],
    resumo: ResumoRodada,
) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    aba_casos = wb.active
    aba_casos.title = "Casos"
    _aba_casos(aba_casos, casos)
    _aba_publicacoes(wb.create_sheet("Publicações"), casos, publicacoes)
    _aba_como_ler(wb.create_sheet("Como ler"), resumo)
    _aba_evidencias_alertas(wb.create_sheet("Evidências dos alertas"), casos)
    wb.save(caminho)
