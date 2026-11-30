"""``python -m guicredito.historico consultar|reprocessar``."""

import argparse
from pathlib import Path

from guicredito.aprofundamento.cliente import Cliente
from guicredito.aprofundamento.fluxo import posicoes as ler_posicoes
from guicredito.historico.cache import ClienteGravador
from guicredito.historico.entrada import ler_devedores
from guicredito.historico.fluxo import reprocessar, rodar

_OK = {"consultada", "nenhum_processo", "muitos_processos"}


def _positivo(valor: str) -> int:
    n = int(valor)
    if n < 1:
        raise argparse.ArgumentTypeError("precisa ser 1 ou mais")
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="guicredito.historico",
                                description="Procurar os devedores do topo do DJEN pelo nome no e-SAJ.")
    sub = p.add_subparsers(dest="acao", required=True)
    c = sub.add_parser("consultar", help="Consultar o e-SAJ, uma página por vez.")
    c.add_argument("--planilha", type=Path, required=True, help="Planilha casos_djen_....xlsx")
    selecao = c.add_mutually_exclusive_group()
    selecao.add_argument("--top", type=_positivo, default=30)
    selecao.add_argument("--posicoes", type=ler_posicoes,
                        help="Até 10 posições da coluna #, por exemplo 6-15 ou 1,3,5. Alternativa a --top.")
    c.add_argument("--max-abertos", type=_positivo, default=10)
    c.add_argument("--max-paginas", type=_positivo, default=10)
    c.add_argument("--intervalo", type=float, default=5)
    c.add_argument("--saida", type=Path, default=None,
                   help="Pasta da rodada; repita a mesma para retomar. Padrão: nome da planilha + seleção.")
    r = sub.add_parser("reprocessar", help="Ler de novo as páginas salvas, sem consultar o site.")
    r.add_argument("--saida", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        if a.acao == "consultar":
            selecao_nome = ("posicoes_" + "_".join(map(str, sorted(a.posicoes)))) if a.posicoes else f"top{a.top}"
            saida = a.saida or Path("saida/historico") / f"{a.planilha.stem}_{selecao_nome}"
            devedores = ler_devedores(a.planilha, a.top, posicoes=a.posicoes)
            print(f"Devedores a procurar: {len(devedores)}. Pasta: {saida}", flush=True)
            print("A planilha será salva após cada pessoa. Use Ctrl+C para parar e o mesmo comando para retomar.", flush=True)
            pessoas = rodar(devedores, ClienteGravador(Cliente(a.intervalo), saida), saida, a.max_abertos, a.max_paginas)
        else:
            saida = a.saida
            pessoas = reprocessar(saida)
    except (ValueError, OSError) as e:
        p.error(str(e))
    consultadas = sum(x.situacao_busca == "consultada" for x in pessoas)
    sem = sum(x.situacao_busca == "nenhum_processo" for x in pessoas)
    nao = len(pessoas) - consultadas - sem
    print(f"Pessoas: {len(pessoas)} · consultadas: {consultadas} · sem processo: {sem} · não consultadas: {nao}")
    parada = next((x.situacao_busca for x in pessoas if x.situacao_busca not in _OK | {"nao_consultada"}), None)
    if parada:
        if parada == "interrompida":
            print(f"Interrompido com Ctrl+C. Progresso salvo; retome com a mesma pasta --saida {saida}.")
        else:
            print(f"A rodada parou: {parada}. Progresso salvo; confira o site antes de retomar na mesma pasta.")
    print(f"Planilha: {saida / 'pessoas.xlsx'}")
    return 0 if all(x.situacao_busca in _OK for x in pessoas) else 2


if __name__ == "__main__":
    raise SystemExit(main())
