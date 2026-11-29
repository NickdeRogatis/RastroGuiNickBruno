"""Fictional e-SAJ HTML built from the real page structure (checked 25/11/2026)."""
import pytest

from guicredito.aprofundamento.cnj import formatar


def cnj(i=1, ano=2020):
    base = f"{i:07d}{ano}8260001"
    dd = 98 - int(base + "00") % 97
    return f"{i:07d}{dd:02d}{ano}8260001"


def linha_html(i, nome, rotulo="Exectdo:", data="12/07/2023 - 2ª Vara Cível", classe="Execução de Título Extrajudicial", ano=2020):
    return f'''<li><div id="divProcesso{i}">
    <div class="row unj-ai-c home__lista-de-processos"><div class="nuProcesso col-md-3">
    <a href="/cpopg/show.do?processo.codigo=AB{i:04d}&amp;processo.foro=1&amp;paginaConsulta=1" class="linkProcesso">
    {formatar(cnj(i, ano))}  </a></div>
    <div class="col-md-3"><label class="unj-label tipoDeParticipacao">{rotulo}</label>
    <div class="unj-base-alt nomeParte"> {nome} </div></div>
    <div class="col-md-4"><div class="classeProcesso">{classe}</div>
    <div class="assuntoPrincipalProcesso">Despesas Condominiais</div></div>
    <div class="col-md-3"><label class="unj-label labelRecebidoEm">Recebido em:</label>
    <div class="dataLocalDistribuicaoProcesso">{data}</div></div></div></div></li>'''


def lista_html(linhas, total=None, proxima=False, foro="Foro de Exemplo"):
    total = len(linhas) if total is None else total
    prox = ('<a class="unj-pagination__next icon-next" href="/cpopg/trocarPagina.do?paginaConsulta=2" '
            'title="Próxima página"></a>') if proxima else ""
    return f'''<html><span class="resultadoPaginacao unj-font unj-lh-32 unj-caption">
    {total} Processos encontrados</span><ul class="unj-pagination">{prox}</ul>
    <div id="listagemDeProcessos"><h2 class="unj-subtitle unj-mt-20 foroDosProcessos">{foro}</h2>
    <ul class="unj-list-row">{"".join(linhas)}</ul></div></html>'''


def processo_html(i=1, ano=2020, situacao="Em andamento", movimentos=(("20/11/2026", "Decisão"),), partes=(("Exectdo", "JOÃO EXEMPLO DA SILVA"),)):
    movs = "".join(f"<tr><td>{d}</td><td></td><td>{t}</td></tr>" for d, t in movimentos)
    pts = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in partes)
    return f'''<html><span id="numeroProcesso">{formatar(cnj(i, ano))}</span>
    <div id="classeProcesso">Execução de Título Extrajudicial</div>
    <span id="situacaoProcesso">{situacao}</span>
    <table id="tableTodasPartes">{pts}</table>
    <table id="tabelaTodasMovimentacoes">{movs}</table></html>'''


NAO_LOCALIZADO = "<html><p>Não existem informações disponíveis para os parâmetros informados.</p></html>"
CAPTCHA = "<html><p>Confirme que você não é um robô: Não sou um robô</p></html>"
EPROC = "<html><p>Este processo foi migrado para o sistema eproc e tramita no eproc.</p></html>"


@pytest.fixture
def h():
    import sys
    return sys.modules[__name__]
