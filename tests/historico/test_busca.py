from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from guicredito.aprofundamento.cliente import destino_permitido
from guicredito.historico.busca import filtrar, ler_lista, polo, url_busca
from tests.historico.conftest import CAPTCHA, NAO_LOCALIZADO, cnj, linha_html, lista_html, processo_html


def test_le_linhas_da_lista():
    html = lista_html([linha_html(i, "JOÃO EXEMPLO DA SILVA") for i in (1, 2, 3)])
    lista = ler_lista(html)
    assert lista.status == "ok"
    assert lista.total == 3
    assert len(lista.linhas) == 3
    l = lista.linhas[0]
    assert l.processo == cnj(1)
    assert l.rotulo == "Exectdo:"
    assert l.nome_parte == "JOÃO EXEMPLO DA SILVA"
    assert l.classe == "Execução de Título Extrajudicial"
    assert l.assunto == "Despesas Condominiais"
    assert l.recebido_em == date(2023, 7, 12)
    assert l.vara == "2ª Vara Cível"
    assert l.foro == "Foro de Exemplo"
    assert l.url.startswith("https://esaj.tjsp.jus.br/cpopg/show.do?processo.codigo=AB0001")


def test_proxima_pagina():
    assert ler_lista(lista_html([linha_html(1, "X Y Z")], proxima=True)).proxima is True
    assert ler_lista(lista_html([linha_html(1, "X Y Z")])).proxima is False


def test_data_invalida_vira_none():
    lista = ler_lista(lista_html([linha_html(1, "X Y Z", data="sem data")]))
    assert lista.linhas[0].recebido_em is None


def test_nao_localizado():
    lista = ler_lista(NAO_LOCALIZADO)
    assert lista.status == "nao_localizado"
    assert lista.linhas == ()


def test_captcha():
    assert ler_lista(CAPTCHA).status == "captcha"


def test_pagina_de_processo():
    assert ler_lista(processo_html()).status == "pagina_de_processo"


def test_pagina_desconhecida():
    assert ler_lista("<html><p>Manutenção programada</p></html>").status == "layout_nao_reconhecido"


def test_filtrar_descarta_nome_parecido():
    nomes = ["EMPRESA EXEMPLO LTDA", "Empresa Exemplo Ltda.", "EMPRESA EXEMPLO TERRAS LTDA"]
    linhas = ler_lista(lista_html([linha_html(i, n) for i, n in enumerate(nomes, 1)])).linhas
    iguais, descartadas = filtrar(linhas, "empresa exemplo ltda")
    assert [l.nome_parte for l in iguais] == ["EMPRESA EXEMPLO LTDA"]
    assert descartadas == 2


@pytest.mark.parametrize("rotulo", ["Exectdo:", "Exectda", "Executado", "Réu", "Ré", "Reqdo", "Requerida", "Embargdo", "Embargado", "Devedor"])
def test_polo_passivo(rotulo):
    assert polo(rotulo) == "passivo"


@pytest.mark.parametrize("rotulo", ["Exeqte", "Exequente", "Autor", "Reqte", "Requerente", "Embargte", "Credor"])
def test_polo_ativo(rotulo):
    assert polo(rotulo) == "ativo"


@pytest.mark.parametrize("rotulo", ["Perito", "TerIntCer", "Reprtate:"])
def test_polo_outro(rotulo):
    assert polo(rotulo) == "outro"


def test_url_busca():
    p1, p2 = url_busca("JOÃO EXEMPLO DA SILVA"), url_busca("JOÃO EXEMPLO DA SILVA", 2)
    q1, q2 = parse_qs(urlsplit(p1).query), parse_qs(urlsplit(p2).query)
    assert urlsplit(p1).path == "/cpopg/search.do"
    assert q1["cbPesquisa"] == ["NMPARTE"] and q1["cdForo"] == ["-1"]
    assert q1["dadosConsulta.valorConsulta"] == ["JOÃO EXEMPLO DA SILVA"]
    assert urlsplit(p2).path == "/cpopg/trocarPagina.do"
    assert q2["paginaConsulta"] == ["2"]
    assert destino_permitido(p1) and destino_permitido(p2)


def test_site_indisponivel():
    html = "<html><p>Atenção Não foi possível executar esta operação. Tente novamente mais tarde.</p></html>"
    assert ler_lista(html).status == "indisponivel"


def test_muitos_processos():
    html = "<html><p>Atenção Foram encontrados muitos processos para os parâmetros informados. Por favor, refine sua busca.</p></html>"
    assert ler_lista(html).status == "muitos_processos"
