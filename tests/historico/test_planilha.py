from datetime import date

from openpyxl import load_workbook

from guicredito.historico.modelos import CasoDjen, Devedor, Pessoa, ProcessoPessoa
from guicredito.historico.planilha import COLUNAS_PESSOAS, escrever
from tests.historico.conftest import cnj


def proc(i, polo="passivo", aberto=True, marcas=(), trechos=(), ano=2020, foro="Foro A", status="coletado"):
    return ProcessoPessoa(cnj(i), "lista", polo, "Exectdo:", "Execução", "Cheque", date(ano, 1, 1), "1ª Vara",
                          foro, f"https://esaj.tjsp.jus.br/cpopg/show.do?c={i}", aberto, status, None, marcas, trechos)


def pessoa(truncada=False, total=4):
    d = Devedor("JOÃO EXEMPLO DA SILVA", "joao exemplo da silva", (CasoDjen(1, 69, cnj(1)), CasoDjen(3, 55, cnj(3))))
    processos = (
        proc(1, marcas=("acordo", "penhora", "ativo"), trechos=("Homologo o acordo", "Auto de penhora"), ano=2018),
        proc(2, marcas=("pagamento",), ano=2021, foro="Foro B"),
        proc(3, marcas=("sem_bens", "arquivado"), ano=2022),
        proc(4, polo="ativo", aberto=False, status="nao_aberto", ano=2024),
        proc(5, aberto=False, status="conferir_eproc", ano=2023),
    )
    return Pessoa(d, "consultada", "https://esaj.tjsp.jus.br/cpopg/search.do?x", total, truncada, 1, processos)


def vazia():
    d = Devedor("MARIA EXEMPLO SOUZA", "maria exemplo souza", (CasoDjen(2, 60, cnj(2)),))
    return Pessoa(d, "nao_consultada", "https://esaj.tjsp.jus.br/cpopg/search.do?y", None, False, 0, ())


def linha(ws, n):
    cab = [c.value for c in ws[1]]
    return dict(zip(cab, [c.value for c in ws[n]]))


def test_colunas_e_contagens(tmp_path):
    escrever(tmp_path / "p.xlsx", [pessoa(), vazia()])
    ws = load_workbook(tmp_path / "p.xlsx")["Pessoas"]
    assert [c.value for c in ws[1]] == list(COLUNAS_PESSOAS)
    r = linha(ws, 2)
    assert r["Pessoa"] == "JOÃO EXEMPLO DA SILVA"
    assert r["Casos DJEN"] == "#1 · 69 pts; #3 · 55 pts"
    assert r["Processos no e-SAJ"] == 5
    assert r["Foros diferentes"] == 2
    assert (r["Como passiva"], r["Como ativa"], r["Abertos"]) == (4, 1, 3)
    assert (r["Acordos"], r["Pagamentos"], r["Sem bens"], r["Penhoras"]) == (1, 1, 1, 1)
    assert (r["Ativos"], r["Arquivados/extintos"], r["Conferir no eproc"]) == (1, 1, 1)
    assert (r["Mais antigo"], r["Mais recente"]) == (2018, 2024)
    assert r["Situação da busca"] == "consultada"
    assert ws.cell(2, COLUNAS_PESSOAS.index("Link da busca") + 1).hyperlink.target.endswith("search.do?x")
    assert linha(ws, 3)["Situação da busca"] == "não consultada"


def test_truncada_mostra_mais(tmp_path):
    escrever(tmp_path / "p.xlsx", [pessoa(truncada=True, total=312)])
    assert linha(load_workbook(tmp_path / "p.xlsx")["Pessoas"], 2)["Processos no e-SAJ"] == "5+ (site: 312)"


def test_aba_processos_uma_linha_por_processo(tmp_path):
    escrever(tmp_path / "p.xlsx", [pessoa()])
    ws = load_workbook(tmp_path / "p.xlsx")["Processos"]
    assert ws.max_row == 6
    r = linha(ws, 2)
    assert r["Marcas"] == "acordo, penhora, ativo"
    assert r["Movimento que gerou a marca"] == "Homologo o acordo | Auto de penhora"
    assert r["Processo"] == "0000001-" + cnj(1)[7:9] + ".2020.8.26.0001"
    assert r["Aberto?"] == "sim"


def test_como_ler_tem_avisos(tmp_path):
    escrever(tmp_path / "p.xlsx", [pessoa()])
    texto = " ".join(str(c.value) for row in load_workbook(tmp_path / "p.xlsx")["Como ler"] for c in row if c.value)
    assert "homônimo" in texto and "eproc" in texto and "só nos processos abertos" in texto
