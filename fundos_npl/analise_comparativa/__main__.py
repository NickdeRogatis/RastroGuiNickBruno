"""Executar análise local dos cinquenta casos, sem chamadas de rede."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path
from .analise import analisar

PASTA=Path(__file__).resolve().parent


def gerar_planilha(dados, saida, renderizar=True):
    saida=Path(saida).resolve()
    saida.mkdir(parents=True,exist_ok=True)
    arquivo=saida/'analise.json'
    temporario=saida/'analise.json.tmp'
    temporario.write_text(json.dumps(dados,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temporario.replace(arquivo)
    deps=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
    node=deps/'bin/node'
    if not node.exists() or not (deps/'node_modules/@oai/artifact-tool').is_dir():
        raise RuntimeError('Artifact Tool não está disponível no runtime provisionado. A análise JSON foi salva; consulte o README para o requisito de exportação.')
    runtime=PASTA/'.runtime'
    runtime.mkdir(exist_ok=True)
    link=runtime/'node_modules'
    if not link.exists(): link.symlink_to(deps/'node_modules',target_is_directory=True)
    if link.resolve()!=(deps/'node_modules').resolve():
        raise RuntimeError('O runtime aponta para dependências diferentes das provisionadas.')
    builder=runtime/'planilha.mjs'
    shutil.copyfile(PASTA/'planilha.mjs',builder)
    subprocess.run([str(node),str(builder),str(arquivo),str(saida),'render' if renderizar else 'sem-render'],check=True)
    return saida/'perfis_fundos_piloto_50.xlsx'


def main(argv=None):
    raiz=PASTA.parent
    p=argparse.ArgumentParser(description='Comparar os cinco fundos nos cinquenta casos do piloto, usando apenas dados locais.')
    p.add_argument('--base',type=Path,default=raiz/'dados/rastreamento.sqlite')
    p.add_argument('--piloto',type=Path,default=raiz/'saida/piloto_50_7a30ef4df3_2026-11-29')
    p.add_argument('--saida',type=Path,default=PASTA/'saida')
    a=p.parse_args(argv)
    print('Lendo snapshot do cache e os 50 casos selecionados...',flush=True)
    dados=analisar(a.base,a.piloto)
    print(f"Comparando {len(dados['casos'])} casos; {len(dados['evidencias'])} trechos e registros de suporte.",flush=True)
    arquivo=gerar_planilha(dados,a.saida)
    print(f'Planilha: {arquivo}',flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
