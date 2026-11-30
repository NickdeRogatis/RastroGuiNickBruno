from urllib.parse import quote

import pytest

from guicredito.localizacoes.aquisicao_modelos import CasoSelecionado
from guicredito.localizacoes.coleta import coletar_caso, descobrir_documentos, diagnostico_acesso
from conftest import cnj, pagina, ClientePublicoFalso

BASE = "https://esaj.tjsp.jus.br/cpopg/"


def test_capa_e_movimentacoes_sao_fontes_distintas(tmp_path):
    caso = CasoSelecionado(cnj(), 99, 1, 1, "v2")
    r = coletar_caso(caso, ClientePublicoFalso([pagina()]), tmp_path)
    assert {d.tipo for d in r.documentos} == {"capa", "movimentacoes"}
    assert r.estado == "sem_documentos_publicos"
    assert all(d.origem == "tribunal_publico" and d.sha256_bruto for d in r.documentos)
    assert not r.interromper_portal


def test_link_explicito_com_cnj_e_arquivo_publico_e_descoberto():
    url = BASE + "decisao.pdf?numeroProcesso=" + cnj()
    html = pagina(extra=f'<a href="{url}">Documento: decisão</a>')
    recursos = descobrir_documentos(html, cnj(), BASE + "show.do")
    assert len(recursos) == 1
    assert recursos[0]["url"] == url
    assert recursos[0]["cnj"] == cnj()


@pytest.mark.parametrize("url", [
    BASE + "decisao.pdf?numeroProcesso=" + cnj(2),
    "https://exemplo.test/documento.pdf?numeroProcesso=" + cnj(),
    BASE + "decisao.pdf", BASE + "autenticar.do?numeroProcesso=" + cnj(),
    "javascript:abrirDocumento()",
])
def test_links_sem_vinculo_ou_destino_reconhecido_nao_sao_baixados(url):
    assert descobrir_documentos(pagina(extra=f'<a href="{url}">Documento</a>'), cnj(), BASE + "show.do") == ()


@pytest.mark.parametrize("html,estado,interrompe", [
    ("<form><input type=password>Informe a senha do processo</form>", "acesso_restrito", True),
    ("<p>Digite os caracteres da imagem</p>", "captcha", True),
    ("<p>Processo migrado para eproc</p>", "eproc_pendente_validacao", False),
    (pagina(cnj(2)), "cnj_divergente", False),
    ("<p>Layout inesperado</p>", "layout_nao_reconhecido", True),
])
def test_estados_nao_sao_sucesso(html, estado, interrompe, tmp_path):
    r = coletar_caso(CasoSelecionado(cnj(), 99, 1, 1, "v2"), ClientePublicoFalso([html]), tmp_path)
    assert r.estado == estado
    assert bool(r.interromper_portal) == interrompe
    assert not r.documentos


def test_modal_oculto_de_senha_na_capa_nao_bloqueia_consulta_publica(tmp_path):
    html = pagina(extra='<form id="popupSenha" style="display: none;"><input type="password">Informe a senha do processo</form>')
    r = coletar_caso(CasoSelecionado(cnj(), 99, 1, 1, "v2"), ClientePublicoFalso([html]), tmp_path)
    assert r.estado == "sem_documentos_publicos"
    assert not r.interromper_portal
    assert diagnostico_acesso('<form><input type="password">Informe a senha do processo</form>') == "acesso_restrito"
