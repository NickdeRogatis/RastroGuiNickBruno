import json
from datetime import date

from guicredito.aprofundamento.cliente import FalhaConsulta
from guicredito.aprofundamento.cnj import url_consulta
from guicredito.historico.busca import url_busca
from guicredito.historico.cache import ClienteGravador
from guicredito.historico.fluxo import pesquisar, reprocessar, rodar
from guicredito.historico.modelos import CasoDjen, Devedor
from tests.historico.conftest import CAPTCHA, EPROC, NAO_LOCALIZADO, cnj, linha_html, lista_html, processo_html

JOAO = "JOÃO EXEMPLO DA SILVA"


def devedor(nome=JOAO, chave="joao exemplo da silva", posicao=1, djen=1):
    return Devedor(nome, chave, (CasoDjen(posicao, 60, cnj(djen)),))


class ClienteFalso:
    def __init__(self, respostas):
        self.respostas = respostas
        self.urls = []

    def get(self, url):
        self.urls.append(url)
        r = self.respostas[url]
        if isinstance(r, Exception):
            raise r
        return r


def abertos(*nums, **kw):
    return {url_consulta(cnj(i)): processo_html(i, **kw) for i in nums}


def test_conta_so_nome_igual(tmp_path):
    lista = lista_html([linha_html(1, JOAO), linha_html(2, "João Exemplo da Silva"), linha_html(3, "JOÃO EXEMPLO DA SILVA JUNIOR")])
    c = ClienteFalso({url_busca(JOAO): lista, **abertos(1, 2)})
    p = pesquisar(devedor(), c, tmp_path, 10, 10)
    assert p.situacao_busca == "consultada"
    assert len(p.processos) == 2
    assert p.descartadas == 1
    assert p.total_site == 3


def test_teto_de_paginas_marca_truncada(tmp_path):
    respostas = {
        url_busca(JOAO): lista_html([linha_html(1, JOAO)], total=75, proxima=True),
        url_busca(JOAO, 2): lista_html([linha_html(2, JOAO)], total=75, proxima=True),
        **abertos(1, 2),
    }
    c = ClienteFalso(respostas)
    p = pesquisar(devedor(), c, tmp_path, 10, 2)
    assert p.truncada is True
    assert url_busca(JOAO, 3) not in c.urls
    assert len(p.processos) == 2


def test_abre_no_maximo_n_passivos_mais_o_djen(tmp_path):
    linhas = [linha_html(i, JOAO, data=f"01/01/{2000 + i} - Vara") for i in range(1, 13)]
    linhas.append(linha_html(13, JOAO, rotulo="Exeqte", data="01/01/2025 - Vara"))
    c = ClienteFalso({url_busca(JOAO): lista_html(linhas), **abertos(*range(1, 14))})
    p = pesquisar(devedor(djen=1), c, tmp_path, 10, 10)
    abertos_ = {x.processo for x in p.processos if x.aberto}
    assert len(abertos_) == 11
    assert cnj(1) in abertos_  # the DJEN case is the oldest, opened anyway
    assert cnj(13) not in abertos_  # active side is counted, not opened
    assert {x.processo for x in p.processos if not x.aberto} == {cnj(2), cnj(13)}


def test_data_ilegivel_vai_para_o_fim(tmp_path):
    linhas = [linha_html(2, JOAO, data="sem data"), linha_html(3, JOAO, data="01/01/2020 - Vara")]
    c = ClienteFalso({url_busca(JOAO): lista_html(linhas), **abertos(1, 2, 3)})
    p = pesquisar(devedor(djen=1), c, tmp_path, 1, 10)
    assert {x.processo for x in p.processos if x.aberto} == {cnj(1), cnj(3)}


def test_caso_djen_fora_da_lista_e_aberto(tmp_path):
    c = ClienteFalso({url_busca(JOAO): lista_html([linha_html(2, JOAO)]), **abertos(1, 2)})
    p = pesquisar(devedor(djen=1), c, tmp_path, 10, 10)
    djen = next(x for x in p.processos if x.processo == cnj(1))
    assert djen.origem == "djen" and djen.aberto is True and djen.polo == "passivo"


def test_pagina_de_processo_vira_uma_linha(tmp_path):
    c = ClienteFalso({url_busca(JOAO): processo_html(5), **abertos(1, 5)})
    p = pesquisar(devedor(djen=1), c, tmp_path, 10, 10)
    assert {x.processo for x in p.processos} == {cnj(1), cnj(5)}
    assert next(x for x in p.processos if x.processo == cnj(5)).polo == "passivo"


def test_pagina_de_processo_de_outra_pessoa_nao_conta(tmp_path):
    outra = processo_html(5, partes=(("Exectdo", "MARIA EXEMPLO SOUZA"),))
    c = ClienteFalso({url_busca(JOAO): outra, **abertos(1)})
    p = pesquisar(devedor(djen=1), c, tmp_path, 10, 10)
    assert [x.processo for x in p.processos] == [cnj(1)]
    assert p.descartadas == 1


def test_nenhum_processo(tmp_path):
    c = ClienteFalso({url_busca(JOAO): NAO_LOCALIZADO, **abertos(1)})
    p = pesquisar(devedor(djen=1), c, tmp_path, 10, 10)
    assert p.situacao_busca == "nenhum_processo"
    assert [x.origem for x in p.processos] == ["djen"]


def test_marcas_nos_abertos(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO)]),
                 **abertos(1, movimentos=(("01/02/2024", "Homologo o acordo celebrado"),))}
    p = pesquisar(devedor(djen=1), ClienteFalso(respostas), tmp_path, 10, 10)
    assert p.processos[0].marcas == ("acordo", "ativo")
    assert p.processos[0].trechos == ("Homologo o acordo celebrado",)


def test_eproc_vira_conferir(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO)]), url_consulta(cnj(1)): EPROC}
    p = pesquisar(devedor(djen=1), ClienteFalso(respostas), tmp_path, 10, 10)
    assert p.processos[0].status == "conferir_eproc"
    assert p.processos[0].marcas == ()


def test_erro_num_processo_segue(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO), linha_html(2, JOAO)]),
                 url_consulta(cnj(1)): "<html><p>Página em manutenção</p></html>", **abertos(2)}
    c = ClienteFalso(respostas)
    p = pesquisar(devedor(djen=1), c, tmp_path, 10, 10)
    assert p.situacao_busca == "consultada"
    por_num = {x.processo: x for x in p.processos}
    assert por_num[cnj(1)].status == "layout_nao_reconhecido"
    assert por_num[cnj(2)].aberto is True


def _tres_pessoas():
    return [devedor(), devedor("MARIA EXEMPLO SOUZA", "maria exemplo souza", 2, 2),
            devedor("PEDRO EXEMPLO LIMA", "pedro exemplo lima", 3, 3)]


def test_captcha_na_lista_para_e_grava_parcial(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO)]), **abertos(1),
                 url_busca("MARIA EXEMPLO SOUZA"): CAPTCHA}
    c = ClienteFalso(respostas)
    escritas = []
    pessoas = rodar(_tres_pessoas(), c, tmp_path, escrever=lambda caminho, ps: escritas.append(ps))
    assert [p.situacao_busca for p in pessoas] == ["consultada", "captcha", "nao_consultada"]
    assert (tmp_path / "pessoas" / "01.json").exists()
    assert [p.situacao_busca for p in escritas[-1]] == ["consultada", "captcha", "nao_consultada"]
    assert url_busca("PEDRO EXEMPLO LIMA") not in c.urls


def test_captcha_num_processo_tambem_para(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO)]), url_consulta(cnj(1)): CAPTCHA}
    c = ClienteFalso(respostas)
    pessoas = rodar(_tres_pessoas(), c, tmp_path, escrever=lambda *a: None)
    assert [p.situacao_busca for p in pessoas] == ["captcha", "nao_consultada", "nao_consultada"]


def test_falha_de_rede_para(tmp_path):
    c = ClienteFalso({url_busca(JOAO): FalhaConsulta("erro_rede", "x")})
    pessoas = rodar(_tres_pessoas()[:1], c, tmp_path, escrever=lambda *a: None)
    assert pessoas[0].situacao_busca == "erro_rede"


def test_reprocessar_nao_faz_requisicao(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO), linha_html(2, JOAO)]), **abertos(1, 2)}
    gravador = ClienteGravador(ClienteFalso(respostas), tmp_path)
    antes = rodar([devedor()], gravador, tmp_path, escrever=lambda *a: None)
    assert json.loads((tmp_path / "entrada.json").read_text(encoding="utf-8"))
    depois = reprocessar(tmp_path, escrever=lambda *a: None)
    assert depois == antes
    for arquivo in (tmp_path / "html").glob("*.html"):
        if "AB0002" not in arquivo.read_text(encoding="utf-8") and cnj(2)[:7] in arquivo.read_text(encoding="utf-8"):
            arquivo.unlink()
    de_novo = reprocessar(tmp_path, escrever=lambda *a: None)
    por_num = {x.processo: x for x in de_novo[0].processos}
    assert por_num[cnj(2)].status == "nao_baixado"
    assert por_num[cnj(1)].aberto is True


def test_site_indisponivel_num_processo_para(tmp_path):
    respostas = {url_busca(JOAO): lista_html([linha_html(1, JOAO)]),
                 url_consulta(cnj(1)): FalhaConsulta("indisponivel", "x")}
    pessoas = rodar(_tres_pessoas()[:2], ClienteFalso(respostas), tmp_path, escrever=lambda *a: None)
    assert [p.situacao_busca for p in pessoas] == ["indisponivel", "nao_consultada"]


def test_mesma_posicao_duas_pessoas_dois_arquivos(tmp_path):
    a = devedor()
    b = devedor("MARIA EXEMPLO SOUZA", "maria exemplo souza", 1, 1)
    respostas = {url_busca(JOAO): NAO_LOCALIZADO, url_busca("MARIA EXEMPLO SOUZA"): NAO_LOCALIZADO, **abertos(1)}
    rodar([a, b], ClienteFalso(respostas), tmp_path, escrever=lambda *a: None)
    assert len(list((tmp_path / "pessoas").glob("*.json"))) == 2


def test_nome_comum_demais_nao_para(tmp_path):
    muitos = "<html><p>Foram encontrados muitos processos para os parâmetros informados. Por favor, refine sua busca.</p></html>"
    respostas = {url_busca(JOAO): muitos, **abertos(1, 2),
                 url_busca("MARIA EXEMPLO SOUZA"): lista_html([linha_html(2, "MARIA EXEMPLO SOUZA")])}
    pessoas = rodar(_tres_pessoas()[:2], ClienteFalso(respostas), tmp_path, escrever=lambda *a: None)
    assert [p.situacao_busca for p in pessoas] == ["muitos_processos", "consultada"]
    assert pessoas[0].processos[0].origem == "djen" and pessoas[0].processos[0].aberto
