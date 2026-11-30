"""Congela até 30 casos da aba Casos sem modificar score ou planilha."""
from datetime import datetime, timezone
from hashlib import sha256
from math import isfinite
from pathlib import Path

from openpyxl import load_workbook

from guicredito.aprofundamento.cnj import normalizar
from .aquisicao_modelos import CasoSelecionado, SelecaoLote
from .modelos import identificador


def selecionar_top(planilha: Path, top: int = 30) -> SelecaoLote:
    if type(top) is not int or not 1 <= top <= 30:
        raise ValueError("--top deve ser inteiro de 1 a 30")
    planilha = Path(planilha).resolve()
    if not planilha.is_file():
        raise ValueError(f"Planilha não encontrada: {planilha}. Informe um arquivo real em --planilha.")
    digest = sha256(planilha.read_bytes()).hexdigest()
    wb = load_workbook(planilha, read_only=True, data_only=False)
    observacoes = []
    try:
        if "Casos" not in wb:
            raise ValueError("Planilha precisa da aba Casos")
        linhas = iter(wb["Casos"].values)
        cab = next(linhas, ())
        campos = {"#", "Pontos", "Processo"}
        if not campos.issubset(cab) or any(cab.count(c) > 1 for c in cab if c is not None):
            raise ValueError("Cabeçalho/colunas inválidas ou duplicadas na aba Casos")
        candidatos, posicoes = {}, {}
        for numero, valores in enumerate(linhas, 2):
            if not any(v is not None for v in valores):
                continue
            row = dict(zip(cab, valores))
            posicao, score = row.get("#"), row.get("Pontos")
            if type(posicao) is not int or posicao < 1:
                raise ValueError(f"Posição inválida na linha {numero}")
            if type(score) not in (float, int) or not isfinite(score):
                raise ValueError(f"Score ausente, não numérico ou fórmula na linha {numero}")
            cnj = normalizar(str(row.get("Processo") or ""))
            versao = row.get("Versão do score")
            if versao is not None and (not isinstance(versao, str) or versao.startswith("=")):
                raise ValueError(f"Versão do score inválida na linha {numero}")
            item = (cnj, score, posicao, versao, tuple(valores))
            if cnj in candidatos:
                if candidatos[cnj] != item:
                    raise ValueError(f"CNJ duplicado com informações conflitantes na linha {numero}")
                observacoes.append(f"Duplicata idêntica reduzida a uma: linha {numero}")
                continue
            if posicao in posicoes:
                raise ValueError(f"Posição repetida na linha {numero}")
            candidatos[cnj], posicoes[posicao] = item, cnj
        ordenados = sorted(candidatos.values(), key=lambda c: (-c[1], c[2], c[0]))[:top]
        casos = tuple(CasoSelecionado(c[0], c[1], c[2], i, c[3]) for i, c in enumerate(ordenados, 1))
    finally:
        wb.close()
    return SelecaoLote(identificador(digest, top, [(c.cnj, c.score, c.posicao_original) for c in casos]), str(planilha), digest, datetime.now(timezone.utc).isoformat(), casos, tuple(observacoes))
