import json
import socket
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from openpyxl import load_workbook
import pytest

from guicredito.localizacoes.fluxo import processar, revisar
from guicredito.localizacoes import fluxo
from guicredito.localizacoes.__main__ import main
from conftest import cnj


def ler(pasta, nome):
    return json.loads((pasta / nome).read_text(encoding="utf-8"))


def lote_tres_locais(entrada):
    caminho = entrada(f"""Processo: {cnj()}
Comarca de São Paulo/SP
Executado: Pessoa Fictícia, residente na Rua Fictícia, 10, Campinas/SP.
Imóvel: Bem Fictício, situado na Rua Mar Fictício, 20, Santos/SP.
Advogado: Patrono Fictício, escritório na Rua Escritório Fictício, 30, São Paulo/SP.
""", data_documento="2022-03-15", pagina_secao="p. 1: qualificação")
    dados = json.loads(caminho.read_text())
    dados["entidades"].append({"id": "bem", "processo": cnj(), "tipo": "imovel", "nome": "Bem Fictício"})
    caminho.write_text(json.dumps(dados, ensure_ascii=False))
    return caminho


def test_fluxo_offline_tres_locais_fonte_data_e_origem_intacta(entrada, tmp_path, monkeypatch):
    def rede_proibida(*args, **kwargs):
        raise AssertionError("Não pode usar rede")
    monkeypatch.setattr(socket, "socket", rede_proibida)
    caminho = lote_tres_locais(entrada)
    antes = {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    saida = tmp_path / "saida"
    assert processar(caminho, saida) == saida / "localizacoes.xlsx"
    assert all(p.read_bytes() == b for p, b in antes.items())
    dados = ler(saida, "ocorrencias.json")
    assert {(o["categoria"], o["municipio"]) for o in dados} >= {
        ("local_processo", "São Paulo"), ("endereco_parte", "Campinas"), ("local_imovel", "Santos")}
    assert all(o["documento_id"] and o["pagina_secao"] for o in dados)
    meta = ler(saida, "manifesto.json")
    assert meta["documentos"][0]["data_documento"] == "2022-03-15"
    assert meta["importado_em"].startswith("20")
    wb = load_workbook(saida / "localizacoes.xlsx")
    assert wb.sheetnames == ["Resumo", "Ocorrências", "Pendências", "Como ler"]
    texto = (saida / "relatorio.html").read_text()
    assert "Endereço informado no documento" in texto
    assert "Onde mora hoje" not in texto
    assert "Campinas" in texto and "Santos" in texto


def nova_revisao(saida, tmp_path):
    o = next(o for o in ler(saida, "ocorrencias.json") if o["categoria"] == "endereco_parte")
    docs = {d["id"]: d for d in ler(saida, "manifesto.json")["documentos"]}
    r = {"ocorrencia_id": o["id"], "decisao": "atribuicao_incorreta", "motivo": "Atribuição recusada na revisão fictícia", "revisado_em": "2026-11-29T12:00:00+00:00", "sha256_documento": docs[o["documento_id"]]["sha256"]}
    arquivo = tmp_path / "minha_revisao.json"
    arquivo.write_text(json.dumps([r]))
    return arquivo


def test_retomada_preserva_revisao_e_nao_duplica(entrada, tmp_path):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    antes = ler(saida, "ocorrencias.json")
    revisar(saida, nova_revisao(saida, tmp_path))
    revisoes = ler(saida, "revisoes.json")
    processar(caminho, saida)
    assert ler(saida, "ocorrencias.json") == antes
    assert ler(saida, "revisoes.json") == revisoes
    # A recusa permanece no detalhe, mas não é resumida como localização atribuída.
    wb = load_workbook(saida / "localizacoes.xlsx")
    resumo = list(wb["Resumo"].values)
    assert not any("Campinas" in str(c) for linha in resumo[1:] for c in linha)
    assert any("Campinas" in str(c) for linha in wb["Ocorrências"].values for c in linha)


def test_fonte_alterada_exige_reconferencia_e_preserva_historico(entrada, tmp_path):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    arquivo = nova_revisao(saida, tmp_path)
    revisar(saida, arquivo)
    fonte = tmp_path / "inicial.txt"
    fonte.write_text(fonte.read_text().replace("Campinas", "Taubaté"))
    with pytest.raises(ValueError, match="alterad|reprocess"):
        revisar(saida, arquivo)
    processar(caminho, saida)
    assert len(ler(saida, "revisoes.json")) == 1
    assert "inativa" in (saida / "relatorio.html").read_text()


def test_nao_reutiliza_pasta_de_outro_lote(entrada, tmp_path):
    caminho = entrada()
    saida = tmp_path / "saida"
    processar(caminho, saida)
    dados = json.loads(caminho.read_text())
    dados["lote_id"] = "outro"
    caminho.write_text(json.dumps(dados))
    with pytest.raises(ValueError, match="outro lote"):
        processar(caminho, saida)


def test_html_escapado_excel_nao_executa_formula(entrada, tmp_path):
    caminho = entrada(f"Processo: {cnj()}\nRua <script>alert(1)</script>, 1.", pagina_secao="=HYPERLINK(\"x\")")
    dados = json.loads(caminho.read_text())
    dados["entidades"][0]["nome"] = "=1+2"
    caminho.write_text(json.dumps(dados))
    saida = tmp_path / "saida"
    processar(caminho, saida)
    html = (saida / "relatorio.html").read_text()
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    wb = load_workbook(saida / "localizacoes.xlsx")
    assert all(c.data_type != "f" for ws in wb for linha in ws for c in linha)


def test_sem_enderecos_e_formato_nao_suportado_explicam_pendencias(entrada, tmp_path):
    caminho = entrada(caminho="inicial.pdf")
    saida = tmp_path / "saida"
    processar(caminho, saida)
    assert ler(saida, "ocorrencias.json") == []
    texto = (saida / "relatorio.html").read_text()
    assert "Formato não suportado" in texto
    assert "nao_informado" in texto


def test_cli_processar_revisar_e_entrada_invalida(entrada, tmp_path):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    assert main(["processar", "--manifesto", str(caminho), "--saida", str(saida)]) == 0
    arquivo = nova_revisao(saida, tmp_path)
    assert main(["revisar", "--saida", str(saida), "--revisoes", str(arquivo)]) == 0
    assert main(["processar", "--manifesto", str(tmp_path / "ausente"), "--saida", str(saida)]) == 2


def test_mudar_identidade_da_entidade_nao_reaplica_revisao(entrada, tmp_path):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    revisar(saida, nova_revisao(saida, tmp_path))
    dados = json.loads(caminho.read_text())
    dados["entidades"][0]["nome"] = "Outro Sujeito"
    caminho.write_text(json.dumps(dados))
    with pytest.raises(ValueError, match="outro lote|entidade"):
        processar(caminho, saida)


def test_metadados_da_fonte_alterados_invalidam_revisao(entrada, tmp_path):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    revisar(saida, nova_revisao(saida, tmp_path))
    dados = json.loads(caminho.read_text())
    dados["documentos"][0]["data_documento"] = "2023-01-01"
    caminho.write_text(json.dumps(dados))
    processar(caminho, saida)
    assert "Revisão inativa" in (saida / "relatorio.html").read_text()


def test_falha_na_publicacao_mantem_lote_anterior(entrada, tmp_path, monkeypatch):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    arquivo = nova_revisao(saida, tmp_path)
    antes = {p.name: p.read_bytes() for p in saida.iterdir()}
    substituir = fluxo.os.replace

    def falha_na_entrega(origem, destino):
        origem, destino = map(type(saida), (origem, destino))
        if destino == saida or destino == saida / "localizacoes.xlsx":
            # Falhar uma única vez permite rollback da versão anterior.
            monkeypatch.setattr(fluxo.os, "replace", substituir)
            raise OSError("falha simulada de publicação")
        return substituir(origem, destino)

    monkeypatch.setattr(fluxo.os, "replace", falha_na_entrega)
    with pytest.raises(OSError, match="simulada"):
        revisar(saida, arquivo)
    assert {p.name: p.read_bytes() for p in saida.iterdir()} == antes


def test_segunda_gravacao_simultanea_e_recusada_sem_perder_revisao(entrada, tmp_path, monkeypatch):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    arquivo = nova_revisao(saida, tmp_path)
    entrou, liberar = Event(), Event()
    exportar = fluxo.exportar

    def exportacao_lenta(*args):
        entrou.set()
        assert liberar.wait(5)
        return exportar(*args)

    monkeypatch.setattr(fluxo, "exportar", exportacao_lenta)
    with ThreadPoolExecutor(max_workers=1) as pool:
        primeira = pool.submit(revisar, saida, arquivo)
        assert entrou.wait(5)
        try:
            with pytest.raises(ValueError, match="em uso"):
                revisar(saida, arquivo)
        finally:
            liberar.set()
        primeira.result()
    assert len(ler(saida, "revisoes.json")) == 1


def test_rollback_indisponivel_preserva_backup_e_proxima_execucao_recupera(entrada, tmp_path, monkeypatch):
    caminho = lote_tres_locais(entrada)
    saida = tmp_path / "saida"
    processar(caminho, saida)
    arquivo = nova_revisao(saida, tmp_path)
    original = (saida / "revisoes.json").read_bytes()
    substituir = fluxo.os.replace

    def falha_em_destino(origem, destino):
        if type(saida)(destino) in {saida, saida / "localizacoes.xlsx"}:
            raise OSError("destino temporariamente indisponível")
        return substituir(origem, destino)

    monkeypatch.setattr(fluxo.os, "replace", falha_em_destino)
    with pytest.raises(OSError):
        revisar(saida, arquivo)
    backup = saida.parent / f".{saida.name}.localizacoes.backup"
    assert (backup / "revisoes.json").read_bytes() == original
    monkeypatch.setattr(fluxo.os, "replace", substituir)
    processar(caminho, saida)
    assert (saida / "revisoes.json").read_bytes() == original
