import argparse
from pathlib import Path
import sys

from .fluxo import processar, revisar
from .lote import rodar_lote


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Organizar localizações documentais e consultar os maiores scores em lote")
    comandos = parser.add_subparsers(dest="comando", required=True)
    processador = comandos.add_parser("processar", help="Importar TXT/JSON e gerar relatório separado")
    processador.add_argument("--manifesto", type=Path, required=True)
    processador.add_argument("--saida", type=Path, required=True)
    revisor = comandos.add_parser("revisar", help="Registrar revisão de atribuição/transcrição")
    revisor.add_argument("--saida", type=Path, required=True)
    revisor.add_argument("--revisoes", type=Path, required=True)
    lote = comandos.add_parser("lote", help="Selecionar até 30 maiores scores, consultar fontes públicas e extrair localizações")
    lote.add_argument("--planilha", type=Path, required=True)
    lote.add_argument("--saida", type=Path, required=True)
    lote.add_argument("--top", type=int, default=30)
    lote.add_argument("--documentos-fornecidos", type=Path)
    lote.add_argument("--cache", type=Path, help="Índice JSON de aquisições verificáveis")
    lote.add_argument("--tentar-pendentes", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.comando == "lote":
            arquivo = rodar_lote(args.planilha, args.saida, top=args.top, documentos_fornecidos=args.documentos_fornecidos, cache=args.cache, tentar_pendentes=args.tentar_pendentes)
        else:
            arquivo = processar(args.manifesto, args.saida) if args.comando == "processar" else revisar(args.saida, args.revisoes)
    except (OSError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 2
    print(f"Relatório: {arquivo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
