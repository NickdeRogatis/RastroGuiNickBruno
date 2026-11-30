import json
from pathlib import Path

from openpyxl import load_workbook
import pytest

from guicredito.localizacoes.lote import rodar_lote
from guicredito.localizacoes.__main__ import main
from guicredito.aprofundamento.cliente import FalhaConsulta
from conftest import cnj, pagina, ClientePublicoFalso


def estado(saida):
    return json.loads((saida / "estado.json").read_text())


def test_35_candidatos_processa_30_e_reporta_cobertura(ranking, tmp_path):
    planilha = ranking()
    original = planilha.read_bytes()
    cliente = ClientePublicoFalso([pagina(cnj(i)) for i in range(1, 31)])
    saida = tmp_path / "lote"
    relatorio = rodar_lote(planilha, saida, cliente=cliente)
    assert relatorio.is_file()
    e = estado(saida)
    assert len(e["casos"]) == 30 and cnj(31) not in e["casos"]
    assert len(cliente.urls) == 30
    assert planilha.read_bytes() == original
    xlsx = relatorio.parent / "top30_localizacoes.xlsx"
    wb = load_workbook(xlsx)
    assert wb["Top 30"].max_row == 31
    assert all(c.data_type != "f" for ws in wb for row in ws for c in row)
    html = relatorio.read_text()
    assert "São Paulo" in html and "Santos" in html
    assert "Rua Fictícia" not in html
    assert e["casos"][cnj()]["documentos_individuais"] == 0


def test_bloqueio_no_setimo_persiste_e_nao_repete_sem_opcao(ranking, tmp_path):
    p = ranking()
    cliente = ClientePublicoFalso([*[pagina(cnj(i)) for i in range(1, 7)], "<p>Digite os caracteres da imagem</p>"])
    saida = tmp_path / "lote"
    rodar_lote(p, saida, cliente=cliente)
    assert len(cliente.urls) == 7
    e = estado(saida)
    assert e["portal_interrompido"] == "captcha"
    assert len(e["casos"]) == 30
    assert e["casos"][cnj(6)]["estado"] == "sem_documentos_publicos"
    assert e["casos"][cnj(8)]["estado"] == "aguardando"
    sem_rede = ClientePublicoFalso()
    rodar_lote(p, saida, cliente=sem_rede)
    assert not sem_rede.urls
    assert estado(saida)["portal_interrompido"] == "captcha"


def test_retomada_sem_repetir_e_revisao_preservada(ranking, tmp_path):
    p = ranking(n=2)
    saida = tmp_path / "lote"
    rodar_lote(p, saida, cliente=ClientePublicoFalso([pagina(cnj()), pagina(cnj(2))]))
    e = estado(saida)
    caminho = Path(e["extracao_atual"])
    ocorrencias = json.loads((caminho / "ocorrencias.json").read_text())
    meta = json.loads((caminho / "manifesto.json").read_text())
    o = ocorrencias[0]
    doc = next(d for d in meta["documentos"] if d["id"] == o["documento_id"])
    revisoes = [{"ocorrencia_id": o["id"], "decisao": "atribuicao_confirmada", "motivo": "Conferência fictícia", "revisado_em": "2026-11-29T12:00:00+00:00", "sha256_documento": doc["sha256"]}]
    (caminho / "revisoes.json").write_text(json.dumps(revisoes))
    rodar_lote(p, saida, cliente=ClientePublicoFalso())
    assert json.loads((caminho / "revisoes.json").read_text()) == revisoes
    assert estado(saida)["extracao_atual"] == str(caminho)


def test_tentar_pendentes_revalida_captcha_antes_de_outros(ranking, tmp_path):
    p = ranking(n=3)
    saida = tmp_path / "lote"
    rodar_lote(p, saida, cliente=ClientePublicoFalso(["captcha"]))
    c = ClientePublicoFalso()
    c.iniciar = lambda: "<p>captcha</p>"
    rodar_lote(p, saida, cliente=c, tentar_pendentes=True)
    assert not c.urls
    assert estado(saida)["portal_interrompido"] == "captcha"


def test_outra_planilha_recusada_antes_da_rede(ranking, tmp_path):
    p = ranking(n=1)
    saida = tmp_path / "lote"
    rodar_lote(p, saida, cliente=ClientePublicoFalso([pagina()]))
    p = ranking(n=2)
    with pytest.raises(ValueError, match="seleção|planilha|lote"):
        rodar_lote(p, saida, cliente=ClientePublicoFalso())


def test_hash_cache_alterado_nao_vira_dado_valido(ranking, tmp_path):
    p = ranking(n=1)
    saida = tmp_path / "lote"
    rodar_lote(p, saida, cliente=ClientePublicoFalso([pagina()]))
    e = estado(saida)
    arquivo = e["casos"][cnj()]["coleta"]["documentos"][0]["caminho_bruto"]
    Path(arquivo).write_text("adulterado")
    rodar_lote(p, saida, cliente=ClientePublicoFalso())
    e = estado(saida)
    assert e["casos"][cnj()]["estado"] == "evidencia_invalida"
    assert e["casos"][cnj()]["localizacoes"] == []


def test_documento_novo_cria_versao_e_copia_so_revisao_compativel(ranking, entrada, tmp_path):
    p = ranking(n=1)
    saida = tmp_path / "lote"
    rodar_lote(p, saida, cliente=ClientePublicoFalso([pagina()]))
    anterior = Path(estado(saida)["extracao_atual"])
    oc = json.loads((anterior / "ocorrencias.json").read_text())[0]
    fonte = next(d for d in json.loads((anterior / "manifesto.json").read_text())["documentos"] if d["id"] == oc["documento_id"])
    revisao = {"ocorrencia_id": oc["id"], "decisao": "atribuicao_confirmada", "motivo": "Fictício", "revisado_em": "2026-11-29T12:00:00+00:00", "sha256_documento": fonte["sha256"]}
    (anterior / "revisoes.json").write_text(json.dumps([revisao]))
    m = entrada(f"Processo: {cnj()}\nExecutado: Pessoa Fictícia, residente na Rua Nova Fictícia, 1, Campinas/SP.")
    rodar_lote(p, saida, documentos_fornecidos=m, cliente=ClientePublicoFalso())
    atual = Path(estado(saida)["extracao_atual"])
    assert atual != anterior
    assert revisao in json.loads((atual / "revisoes.json").read_text())
    assert anterior.is_dir()


def test_cli_lote_existe_e_placeholder_tem_erro_claro(tmp_path, capsys):
    assert main(["lote", "--planilha", str(tmp_path / "ARQUIVO_DA_RODADA.xlsx"), "--saida", str(tmp_path / "saida")]) == 2
    assert "Planilha não encontrada" in capsys.readouterr().err


def test_documento_individual_adquirido_convertido_e_extraido(ranking, tmp_path):
    url = "https://esaj.tjsp.jus.br/cpopg/decisao.html?numeroProcesso=" + cnj()
    c = ClientePublicoFalso([pagina(extra=f'<a href="{url}">Documento de decisão</a>')])
    def baixar(u):
        c.urls.append(u)
        return f'<p>Processo: {cnj()}</p><p>Imóvel: matrícula 999, 2º CRI Fictício, situado na Rua Fictícia, 1, Taubaté/SP.</p>'.encode(), "text/html", u
    c.get_bytes = baixar
    saida = tmp_path / "lote"
    rodar_lote(ranking(n=1), saida, cliente=c)
    caso = estado(saida)["casos"][cnj()]
    assert caso["documentos_individuais"] == 1
    assert any(o["municipio"] == "Taubaté" for o in caso["localizacoes"])
    assert any(t["documento"]["tipo"] == "documento_publico" and t["estado_leitura"] == "texto_disponivel" for t in caso["leituras"])


def test_falha_de_download_retoma_recurso_sem_reconsultar_capa(ranking, tmp_path):
    url = "https://esaj.tjsp.jus.br/cpopg/decisao.html?numeroProcesso=" + cnj()
    c = ClientePublicoFalso([pagina(extra=f'<a href="{url}">Documento de decisão</a>')])
    def falhar(u):
        raise FalhaConsulta("erro_rede", "indisponível")
    c.get_bytes = falhar
    p, saida = ranking(n=1), tmp_path / "lote"
    rodar_lote(p, saida, cliente=c)
    assert estado(saida)["portal_interrompido"] == "erro_rede"
    retomada = ClientePublicoFalso()  # get de capa falharia: não há resposta nova.
    retomada.get_bytes = lambda u: (f"<p>Processo: {cnj()}</p><p>Comarca de Santos/SP</p>".encode(), "text/html", u)
    rodar_lote(p, saida, tentar_pendentes=True, cliente=retomada)
    assert estado(saida)["casos"][cnj()]["documentos_individuais"] == 1


def test_cache_exportado_pode_ser_reutilizado_em_outro_lote(ranking, tmp_path):
    p = ranking(n=1)
    a, b, c = (tmp_path / n for n in ("a", "b", "c"))
    rodar_lote(p, a, cliente=ClientePublicoFalso([pagina()]))
    rodar_lote(p, b, cache=a / "indice.json", cliente=ClientePublicoFalso())
    rodar_lote(p, c, cache=b / "indice.json", cliente=ClientePublicoFalso())
    assert estado(c)["casos"][cnj()]["localizacoes"]


def test_cache_com_bloqueio_impede_consultas_inclusive_anteriores_ao_bloqueado(ranking, tmp_path):
    p = ranking(n=2)
    a, b = tmp_path / "a", tmp_path / "b"
    rodar_lote(p, a, cliente=ClientePublicoFalso([pagina(), "captcha"]))
    (a / "indice.json").write_text(json.dumps({"versao": 1, "resultados": [f"fontes/{cnj(2)}/coleta.json"]}))
    sem_rede = ClientePublicoFalso([pagina()])
    rodar_lote(p, b, cache=a / "indice.json", cliente=sem_rede)
    assert not sem_rede.urls
    assert estado(b)["portal_interrompido"] == "captcha"


@pytest.mark.parametrize("alteracao", ["cnj", "hash", "link"])
def test_cache_recursos_exige_vinculo_com_capa_validada(ranking, tmp_path, alteracao):
    from guicredito.localizacoes.estado_lote import carregar_coleta
    from guicredito.localizacoes.selecao import selecionar_top
    url = "https://esaj.tjsp.jus.br/cpopg/decisao.html?numeroProcesso=" + cnj()
    p, saida = ranking(n=1), tmp_path / "lote"
    c = ClientePublicoFalso([pagina(extra=f'<a href="{url}">Documento</a>')])
    c.get_bytes = lambda u: (b"<p>Documento sem texto util</p>", "text/html", u)
    rodar_lote(p, saida, cliente=c)
    registro = estado(saida)["casos"][cnj()]["coleta"]
    r = registro["recursos"][0]
    if alteracao == "cnj":
        r.update(cnj=cnj(2), url=url.replace(cnj(), cnj(2)))
    elif alteracao == "hash":
        r["sha256_pagina_pai"] = "0" * 64
    else:
        r["url"] = url.replace("decisao", "nao_presente_na_capa")
    with pytest.raises(ValueError, match="recurso|Recurso"):
        carregar_coleta(registro, selecionar_top(p).casos[0])


def test_lote_em_uso_impede_segunda_gravacao_antes_de_rede(ranking, tmp_path):
    from guicredito.localizacoes.fluxo import _bloquear
    p, saida = ranking(n=1), tmp_path / "lote"
    c = ClientePublicoFalso()
    with _bloquear(saida):
        with pytest.raises(ValueError, match="uso"):
            rodar_lote(p, saida, cliente=c)
    assert not c.urls


def test_mudar_entidade_nao_transfere_confirmacao_antiga(ranking, entrada, tmp_path):
    p, saida = ranking(n=1), tmp_path / "lote"
    m = entrada(f"Processo: {cnj()}\nExecutado: Pessoa Fictícia, residente na Rua Fictícia, 1, Campinas/SP.")
    rodar_lote(p, saida, documentos_fornecidos=m, cliente=ClientePublicoFalso([pagina()]))
    antiga = Path(estado(saida)["extracao_atual"])
    o = next(o for o in json.loads((antiga / "ocorrencias.json").read_text()) if o["categoria"] == "endereco_parte")
    d = next(d for d in json.loads((antiga / "manifesto.json").read_text())["documentos"] if d["id"] == o["documento_id"])
    revisao = {"ocorrencia_id": o["id"], "decisao": "atribuicao_confirmada", "motivo": "Conferência fictícia", "revisado_em": "2026-11-29T12:00:00+00:00", "sha256_documento": d["sha256"]}
    (antiga / "revisoes.json").write_text(json.dumps([revisao]))
    dados = json.loads(m.read_text())
    dados["entidades"][0]["nome"] = "Outra Pessoa Fictícia"
    m.write_text(json.dumps(dados))
    rodar_lote(p, saida, documentos_fornecidos=m, cliente=ClientePublicoFalso())
    atual = Path(estado(saida)["extracao_atual"])
    assert atual != antiga
    assert revisao not in json.loads((atual / "revisoes.json").read_text())
    assert json.loads((antiga / "revisoes.json").read_text()) == [revisao]
