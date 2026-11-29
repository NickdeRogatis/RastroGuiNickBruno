import hashlib
import re
from datetime import date, datetime
from pathlib import Path
from openpyxl import load_workbook
from .identidade import normalizar_cnj
from .modelos import Fundo, RegistroImportado, ResultadoImportacao


def ler_planilha(caminho: Path, fundos: tuple[Fundo, ...]) -> ResultadoImportacao:
    cnpjs = {f.cnpj: f.id for f in fundos}
    w = load_workbook(caminho, data_only=True)
    registros = []
    try:
        for aba in ('Acordos', 'A conferir', 'Tratativas'):
            if aba not in w:
                raise ValueError(f'Aba ausente: {aba}')
            s = w[aba]
            headers = [c.value for c in s[1]]
            if not {'CNPJ do fundo', 'Nº do processo'}.issubset(headers):
                raise ValueError(f'Cabeçalho inválido: {aba}')
            for cells in s.iter_rows(min_row=2):
                if not any(c.value is not None for c in cells):
                    continue
                vals = {h: c.value.isoformat() if isinstance(c.value, (date, datetime)) else c.value
                        for h, c in zip(headers, cells) if h}
                links = {h: c.hyperlink.target for h, c in zip(headers, cells) if h and c.hyperlink and c.hyperlink.target}
                pendencias = []
                fundo_id = cnpjs.get(re.sub(r'\D', '', str(vals.get('CNPJ do fundo') or '')), '')
                if not fundo_id:
                    pendencias.append('fundo_desconhecido')
                original = str(vals.get('Nº do processo') or '')
                try:
                    cnj = normalizar_cnj(original)
                except ValueError:
                    cnj = None
                    pendencias.append('cnj_invalido')
                registros.append(RegistroImportado(fundo_id, original, cnj, aba, cells[0].row,
                                                   vals, links, tuple(pendencias)))
    finally:
        w.close()
    return ResultadoImportacao(hashlib.sha256(caminho.read_bytes()).hexdigest(), tuple(registros))


def selecionar_piloto(registros, por_fundo: int = 10):
    """Deterministic recent sample, first diversifying settlement state, then court/class."""
    selecionados = []
    for fundo_id in dict.fromkeys(r.fundo_id for r in registros if r.fundo_id):
        rows = sorted((r for r in registros if r.fundo_id == fundo_id and r.cnj and not r.pendencias),
                      key=lambda r: (r.valores.get('Data da evidência') or '', r.cnj), reverse=True)
        vistos = set()
        escolhidos = []
        for campo in ('Situação do acordo', 'Tribunal', 'Classe', None):
            categorias = set()
            for r in rows:
                cat = r.valores.get(campo) or r.aba if campo else r.cnj
                if r.cnj in vistos or cat in categorias:
                    continue
                escolhidos.append(r)
                vistos.add(r.cnj)
                categorias.add(cat)
                if len(escolhidos) == por_fundo:
                    break
            if len(escolhidos) == por_fundo:
                break
        if len(escolhidos) < por_fundo:
            raise ValueError(f'{fundo_id}: apenas {len(escolhidos)} casos elegíveis')
        selecionados.extend(escolhidos)
    return tuple(selecionados)
