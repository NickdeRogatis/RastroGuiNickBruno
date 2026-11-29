from pathlib import Path

import pytest
from openpyxl import Workbook

from fundos_npl.cadastro import ler_cadastro
from fundos_npl.entrada import ler_planilha, selecionar_piloto
from fundos_npl.identidade import normalizar_cnj, vincular_fundo
from fundos_npl.modelos import Parte, Evidencia, Consulta
from fundos_npl.estado import Repositorio


def numero(seq=1, tribunal='826'):
    base = f'{seq:07d}2025{tribunal}0100'
    dv = 98 - int(base + '00') % 97
    return base[:7] + f'{dv:02d}' + base[7:]


def planilha(path, n=1):
    w = Workbook()
    w.remove(w.active)
    for sheet in ('Acordos', 'A conferir', 'Tratativas'):
        s = w.create_sheet(sheet)
        s.append(['Fundo', 'CNPJ do fundo', 'Nº do processo', 'Tribunal', 'Classe',
                  'Situação do acordo', 'Data da evidência', 'Outras partes (principais)', 'Consulta'])
        for f, fundo in enumerate(ler_cadastro()):
            for j in range(n):
                s.append([fundo.nome, fundo.cnpj, numero(100*f+j+1), 'TJSP', 'Execução',
                          sheet, None, 'PESSOA EXEMPLO; BANCO EXEMPLO', 'Abrir'])
                s.cell(s.max_row, 9).hyperlink = 'https://comunica.pje.jus.br/consulta'
    w.save(path)


def test_importa_tres_abas_e_preserva_origem_sem_alterar(tmp_path):
    p = tmp_path / 'entrada.xlsx'
    planilha(p)
    before = p.read_bytes()
    result = ler_planilha(p, ler_cadastro())
    assert len(result.registros) == 15
    assert {r.aba for r in result.registros} == {'Acordos', 'A conferir', 'Tratativas'}
    assert all(r.linha == 2 + i % 5 for i, r in enumerate(result.registros))
    assert result.registros[0].hyperlinks['Consulta'].startswith('https://')
    assert p.read_bytes() == before


def test_cnpj_texto_e_cnj_nacional():
    assert len(ler_cadastro()) == 5
    assert all(isinstance(f.cnpj, str) and len(f.cnpj) == 14 for f in ler_cadastro())
    assert normalizar_cnj(numero(1, '824')) == numero(1, '824')
    with pytest.raises(ValueError):
        normalizar_cnj('123')
    with pytest.raises(ValueError):
        normalizar_cnj('0' * 20)


def test_identidade_documento_conflitante_e_numero_romano():
    fundo = ler_cadastro()[3]
    assert vincular_fundo(fundo, (Parte('ALTERNATIVE ASSETS II', None, 'A'),), '') == 'sem_correspondencia'
    assert vincular_fundo(fundo, (Parte('ALTERNATIVE ASSETS I', '11111111111111', 'A'),), '') == 'pendente'
    assert vincular_fundo(fundo, (Parte('ALTERNATIVE ASSETS I', fundo.cnpj, 'A'),), '') == 'documental'
    assert vincular_fundo(fundo, (Parte('ALTERNATIVE ASSETS I', None, 'A'),), '') == 'nominal'
    cf = ler_cadastro()[4]
    assert vincular_fundo(cf, (Parte('CF', None, 'A'),), '') == 'sem_correspondencia'
    assert vincular_fundo(ler_cadastro()[0], (), 'Menção ao MIRUNA') == 'pendente'


def test_piloto_dez_por_fundo_sem_cnj_repetido(tmp_path):
    p = tmp_path / 'entrada.xlsx'
    planilha(p, 12)
    regs = ler_planilha(p, ler_cadastro()).registros
    sample = selecionar_piloto(regs, 10)
    assert len(sample) == 50
    assert len({(r.fundo_id, r.cnj) for r in sample}) == 50
    assert all(sum(r.fundo_id == f.id for r in sample) == 10 for f in ler_cadastro())


def test_repositorio_idempotencia_e_versoes(tmp_path):
    p = tmp_path / 'entrada.xlsx'
    planilha(p)
    repo = Repositorio(tmp_path / 'base.sqlite')
    imported = ler_planilha(p, ler_cadastro())
    assert repo.importar(imported)['linhas_novas'] == 15
    assert repo.importar(imported)['linhas_novas'] == 0
    q = Consulta('q', 'djen', 'miruna', {}, None, None, None, 'concluida', None)
    for version in ('v1', 'v1', 'v2'):
        e = Evidencia('djen', '123', version, numero(), {'texto': version}, '', '2026-11-29T10:00:00Z', False)
        repo.salvar_pagina(q, (e,), version.encode())
    assert repo.db.execute('select count(*) from evidencias where fonte="djen"').fetchone()[0] == 2
    assert repo.evidencias_atuais(numero())[-1].versao == 'v2'
    assert len(repo.consultas_pendentes()) == 0


def test_falha_preserva_cursor_e_nao_apaga_evidencia(tmp_path):
    repo = Repositorio(tmp_path / 'base.sqlite')
    e = Evidencia('djen', '123', 'v1', numero(), {'texto': 'Ato'}, '', '2026-11-29', False)
    repo.salvar_pagina(Consulta('q','djen',None,{},None,None,'2','parcial','budget'), (e,), b'page')
    repo.salvar_pagina(Consulta('q','djen',None,{},None,None,'2','erro','timeout'), (), b'')
    assert repo.consultas_pendentes()[0].cursor == '2'
    assert len(repo.evidencias_atuais(numero())) == 1
