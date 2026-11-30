from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from guicredito.localizacoes.aquisicao_modelos import DocumentoAdquirido
from guicredito.localizacoes.documentos import converter_documento
from guicredito.localizacoes.preparacao import preparar_extracao
from guicredito.localizacoes.selecao import selecionar_top
from guicredito.localizacoes.fluxo import processar
from conftest import cnj


def publica(tmp_path, texto, tipo="documento_publico"):
    path = tmp_path / "externo.txt"
    path.write_text(texto)
    doc = DocumentoAdquirido("externo", cnj(), "tribunal_publico", tipo, str(path), sha256(path.read_bytes()).hexdigest(), "https://esaj.tjsp.jus.br/cpopg/show.do", "externo", "cabecalho", None, "2026-11-29T12:00:00+00:00")
    return converter_documento(doc, tmp_path / "textos")


def test_publica_so_exporta_processo_e_municipio_do_imovel(ranking, tmp_path):
    sel = selecionar_top(ranking(n=1))
    t = publica(tmp_path, f"Processo: {cnj()}\nComarca de São Paulo/SP\nExecutado: Pessoa Fictícia, residente na Rua Residencial Privada, 99, Campinas/SP.\nImóvel: matrícula 123, 1º CRI Fictício, situado na Rua Patrimonial Fictícia, 2, Santos/SP.")
    p = preparar_extracao(sel, (t,), None, tmp_path / "preparacao")
    processar(Path(p.manifesto), tmp_path / "resultado")
    ocorrencias = json.loads((tmp_path / "resultado/ocorrencias.json").read_text())
    assert {(o["categoria"], o["municipio"]) for o in ocorrencias} == {("local_processo", "São Paulo"), ("local_imovel", "Santos")}
    for nome in ("manifesto.json", "ocorrencias.json", "relatorio.html"):
        texto = (tmp_path / "resultado" / nome).read_text()
        assert "Rua Residencial Privada" not in texto
        assert "Rua Patrimonial Fictícia" not in texto
        assert "Campinas" not in texto


def test_documento_fornecido_mantem_extracao_detalhada(entrada, ranking, tmp_path):
    m = entrada(f"Processo: {cnj()}\nExecutado: Pessoa Fictícia, residente na Rua Fornecida Fictícia, 1, Campinas/SP.")
    p = preparar_extracao(selecionar_top(ranking(n=1)), (), m, tmp_path / "prep")
    processar(Path(p.manifesto), tmp_path / "resultado")
    o = json.loads((tmp_path / "resultado/ocorrencias.json").read_text())
    assert o[0]["categoria"] == "endereco_parte"
    assert o[0]["municipio"] == "Campinas"


def test_cache_reapresentado_como_fornecido_continua_externo(entrada, ranking, tmp_path):
    texto = f"Processo: {cnj()}\nExecutado: Pessoa Fictícia, residente na Rua Privada Fictícia, 1."
    t = publica(tmp_path, texto)
    m = entrada(texto.replace("residente na", "residente   na"))
    p = preparar_extracao(selecionar_top(ranking(n=1)), (t,), m, tmp_path / "prep")
    processar(Path(p.manifesto), tmp_path / "resultado")
    assert json.loads((tmp_path / "resultado/ocorrencias.json").read_text()) == []
    assert any("origem externa" in s for s in p.pendencias)


def test_documento_fornecido_de_outro_caso_nao_entra(entrada, ranking, tmp_path):
    m = entrada()
    dados = json.loads(m.read_text())
    dados["entidades"][0]["processo"] = cnj(2)
    dados["documentos"][0]["processo"] = cnj(2)
    (tmp_path / "inicial.txt").write_text(f"Processo: {cnj(2)}\nExecutado: Pessoa Fictícia, residente na Rua Fora, 1.")
    m.write_text(json.dumps(dados))
    p = preparar_extracao(selecionar_top(ranking(n=1)), (), m, tmp_path / "prep")
    assert not json.loads(Path(p.manifesto).read_text())["documentos"]
    assert any("fora da seleção" in v for v in p.pendencias)


def test_preparacao_versionada_estavel_e_documento_alterado_nova_versao(ranking, tmp_path):
    sel = selecionar_top(ranking(n=1))
    t = publica(tmp_path, f"Processo: {cnj()}\nComarca de São Paulo/SP")
    p = preparar_extracao(sel, (t,), None, tmp_path / "prep")
    assert preparar_extracao(sel, (t,), None, tmp_path / "prep").manifesto == p.manifesto
    outro = publica(tmp_path, f"Processo: {cnj()}\nComarca de Santos/SP")
    assert preparar_extracao(sel, (outro,), None, tmp_path / "prep").manifesto != p.manifesto


def test_pdf_declarado_externo_preserva_origem(entrada, ranking, tmp_path):
    from test_documentos import pdf
    m = entrada()
    dados = json.loads(m.read_text())
    (tmp_path / "inicial.pdf").write_bytes(pdf(tmp_path, texto="Executado: Pessoa Ficticia, residente na Rua Privada, 99, Campinas/SP."))
    dados["documentos"][0].update(caminho="inicial.pdf", origem="tribunal_publico", vinculo_declarado=True)
    m.write_text(json.dumps(dados))
    p = preparar_extracao(selecionar_top(ranking(n=1)), (), m, tmp_path / "prep")
    preparado = json.loads(Path(p.manifesto).read_text())
    assert preparado["documentos"]
    assert all(d["origem"] == "tribunal_publico" for d in preparado["documentos"])
    processar(Path(p.manifesto), tmp_path / "resultado")
    assert json.loads((tmp_path / "resultado/ocorrencias.json").read_text()) == []


def test_referencia_do_imovel_publico_nao_carrega_logradouro(ranking, tmp_path):
    t = publica(tmp_path, f"Processo: {cnj()}\nImóvel: matrícula 123, 1º CRI situado na Rua Patrimonial Reservada, 99, Santos/SP.")
    p = preparar_extracao(selecionar_top(ranking(n=1)), (t,), None, tmp_path / "prep")
    processar(Path(p.manifesto), tmp_path / "resultado")
    meta = (tmp_path / "resultado/manifesto.json").read_text()
    assert "Rua Patrimonial Reservada" not in meta
    assert "Santos" in meta


def test_capa_com_foro_de_municipio_sem_inferir_regional_ou_uf(ranking, tmp_path):
    from guicredito.localizacoes.publicos import projetar
    assert projetar("Órgão: Foro de Ubatuba", cnj()) == [{"categoria": "local_processo", "municipio": "Ubatuba", "uf": None, "referencia": None}]
    assert projetar("Órgão: Foro Central Cível", cnj()) == []
    assert projetar("Órgão: Foro Regional II - Santo Amaro", cnj()) == []
