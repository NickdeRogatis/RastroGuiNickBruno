"""Read the top debtors from the Casos sheet of the DJEN workbook."""

import re
from pathlib import Path

from guicredito.aprofundamento.cnj import normalizar as normalizar_cnj
from guicredito.djen.texto import normalizar
from guicredito.historico.modelos import CasoDjen, Devedor

PALAVRAS_MINIMAS = 3  # same rule as djen.casos: "JOSÉ SILVA" is too common to search
_SUFIXO = re.compile(r"\s*\[[^\]]*\]\s*$")
_COLUNAS = {"#", "Pontos", "Processo", "Devedor"}


def ler_devedores(planilha: Path, top: int = 30, *, posicoes: list[int] | None = None) -> list[Devedor]:
    from openpyxl import load_workbook

    selecionadas = set(posicoes) if posicoes is not None else None
    encontradas = set()
    wb = load_workbook(planilha, read_only=True, data_only=True)
    try:
        if "Casos" not in wb.sheetnames:
            raise ValueError("A planilha não tem a aba Casos.")
        linhas = iter(wb["Casos"].values)
        cabecalho = next(linhas, ())
        if not _COLUNAS.issubset(cabecalho):
            raise ValueError("A aba Casos precisa das colunas #, Pontos, Processo e Devedor.")
        por_chave: dict[str, tuple[str, list[CasoDjen]]] = {}
        for valores in linhas:
            row = dict(zip(cabecalho, valores))
            posicao = row["#"]
            if not isinstance(posicao, int):
                continue
            incluir = posicao in selecionadas if selecionadas is not None else 1 <= posicao <= top
            if not incluir:
                continue
            encontradas.add(posicao)
            caso = CasoDjen(posicao, int(row["Pontos"] or 0), normalizar_cnj(str(row["Processo"])))
            # The DJEN sheet joins several debtors of one case with "; ".
            for nome in _SUFIXO.sub("", str(row["Devedor"] or "")).split(";"):
                nome = nome.strip()
                chave = normalizar(nome)
                if chave == "nao identificado" or len(chave.split()) < PALAVRAS_MINIMAS:
                    continue
                casos = por_chave.setdefault(chave, (nome, []))[1]
                if caso not in casos:
                    casos.append(caso)
    finally:
        wb.close()
    if selecionadas is not None and (faltam := selecionadas - encontradas):
        raise ValueError(f"Posições não encontradas na planilha: {sorted(faltam)}")
    devedores = [
        Devedor(nome, chave, tuple(sorted(casos, key=lambda c: c.posicao)))
        for chave, (nome, casos) in por_chave.items()
    ]
    return sorted(devedores, key=lambda d: d.casos[0].posicao)
