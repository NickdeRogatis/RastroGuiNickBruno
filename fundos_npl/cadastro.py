import json
from pathlib import Path
from .modelos import Fundo, Variante


def ler_cadastro(caminho: Path | None = None) -> tuple[Fundo, ...]:
    dados = json.loads((caminho or Path(__file__).with_name('cadastro.json')).read_text())
    fundos = []
    for f in dados:
        cnpj = f['cnpj']
        if not isinstance(cnpj, str) or len(cnpj) != 14 or not cnpj.isdecimal():
            raise ValueError('CNPJ deve ser texto com 14 dígitos')
        variantes = tuple(Variante(t, 'Planilha recebida: metodologia', ampla)
                          for ampla, campo in ((False, 'termos'), (True, 'amplos')) for t in f[campo])
        fundos.append(Fundo(f['id'], f['nome'], cnpj, variantes))
    if len({f.cnpj for f in fundos}) != len(fundos):
        raise ValueError('CNPJ duplicado no cadastro')
    return tuple(fundos)
