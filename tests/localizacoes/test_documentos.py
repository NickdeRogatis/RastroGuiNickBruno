from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import pytest
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

from guicredito.localizacoes.aquisicao_modelos import DocumentoAdquirido
from guicredito.localizacoes.documentos import converter_documento, baixar_documento
from guicredito.localizacoes.transporte import ClienteLote
from guicredito.aprofundamento.cliente import FalhaConsulta
from conftest import cnj, pagina, ClientePublicoFalso


def fonte(tmp_path, bruto, extensao="txt", **campos):
    arq = tmp_path / f"fonte.{extensao}"
    arq.write_bytes(bruto)
    dados = dict(id="doc1", cnj=cnj(), origem="fornecido_usuario", tipo="peticao_inicial", caminho_bruto=str(arq), sha256_bruto=sha256(bruto).hexdigest(), url=None, recurso_id="d1", vinculo_cnj="declarado_usuario", data_documento=None, coletado_em=None)
    return DocumentoAdquirido(**(dados | campos))


def pdf(tmp_path, protegido=False, vazio=False, texto=None):
    writer = PdfWriter()
    for numero in (1, 2):
        page = writer.add_blank_page(400, 400)
        if not vazio:
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
            stream = DecodedStreamObject()
            conteudo = texto if texto is not None else f"Processo: {cnj()} - pagina {numero}"
            stream.set_data(f"BT /F1 12 Tf 10 10 Td ({conteudo}) Tj ET".encode())
            page[NameObject("/Contents")] = writer._add_object(stream)
    if protegido:
        writer.encrypt("senha-ficticia")
    arq = tmp_path / "origem.pdf"
    writer.write(arq)
    return arq.read_bytes()


def test_pdf_textual_por_pagina_preserva_origem_e_dois_hashes(tmp_path):
    doc = fonte(tmp_path, pdf(tmp_path), "pdf")
    r = converter_documento(doc, tmp_path / "texto")
    assert r.estado_leitura == "texto_disponivel"
    assert len(r.paginas) == 2
    assert "pagina 1" in r.paginas[0] and "pagina 2" in r.paginas[1]
    assert r.documento.sha256_bruto == doc.sha256_bruto
    assert r.sha256_texto == sha256(Path(r.caminho_texto).read_bytes()).hexdigest()


@pytest.mark.parametrize("protegido,vazio,estado", [(True, False, "pdf_protegido"), (False, True, "sem_texto")])
def test_pdf_nao_legivel_nao_e_sucesso(tmp_path, protegido, vazio, estado):
    doc = fonte(tmp_path, pdf(tmp_path, protegido, vazio), "pdf")
    assert converter_documento(doc, tmp_path / "texto").estado_leitura == estado


def test_html_preserva_blocos_e_remove_scripts(tmp_path):
    doc = fonte(tmp_path, f"<p>Processo: {cnj()}</p><p>Executado: Pessoa Fictícia</p><script>segredo()</script><p>Rua Fictícia, 1.</p>".encode(), "html")
    r = converter_documento(doc, tmp_path / "texto")
    assert "segredo" not in r.paginas[0]
    assert "Pessoa Fictícia\n" in r.paginas[0]


@pytest.mark.parametrize("bruto,ext,estado", [
    (b'<form><input type="password">Login</form>', "pdf", "acesso_restrito"),
    (b"imagem ficticia", "png", "formato_nao_suportado"),
    (f"Processo: {cnj(2)}\nRua Fictícia, 1".encode(), "txt", "cnj_divergente"),
])
def test_conteudo_invalido_vira_pendencia(tmp_path, bruto, ext, estado):
    r = converter_documento(fonte(tmp_path, bruto, ext), tmp_path / "texto")
    assert r.estado_leitura == estado


def test_hash_alterado_recusa_texto(tmp_path):
    doc = fonte(tmp_path, b"texto")
    Path(doc.caminho_bruto).write_bytes(b"modificado")
    assert converter_documento(doc, tmp_path / "texto").estado_leitura == "evidencia_invalida"


def test_limites_de_tamanho_e_tempo(tmp_path, monkeypatch):
    doc = fonte(tmp_path, b"x" * (20_000_001))
    assert converter_documento(doc, tmp_path / "texto").estado_leitura == "limite_atingido"
    doc = fonte(tmp_path, pdf(tmp_path), "pdf")
    def excedido(*a, **k):
        raise subprocess.TimeoutExpired("pdf", 60)
    monkeypatch.setattr(subprocess, "run", excedido)
    assert converter_documento(doc, tmp_path / "texto").estado_leitura == "limite_atingido"


def test_download_salva_original_e_rejeita_login(tmp_path):
    url = "https://esaj.tjsp.jus.br/cpopg/decisao.pdf?numeroProcesso=" + cnj()
    recurso = dict(cnj=cnj(), url=url, recurso_id="decisao", tipo="documento_publico")
    doc = baixar_documento(recurso, ClientePublicoFalso(documentos={url: pdf(tmp_path)}), tmp_path / "baixados")
    assert doc.origem == "tribunal_publico"
    assert Path(doc.caminho_bruto).read_bytes().startswith(b"%PDF")
    with pytest.raises(FalhaConsulta, match="restrito"):
        baixar_documento(recurso, ClientePublicoFalso(documentos={url: b'<input type="password">'}), tmp_path)


def test_orcamento_conta_requisicoes_e_impede_301a():
    c = ClienteLote()
    c.requisicoes = 300
    with pytest.raises(FalhaConsulta) as erro:
        c.get("https://esaj.tjsp.jus.br/cpopg/open.do")
    assert erro.value.status == "limite_atingido"


def test_pdf_fornecido_precisa_de_cabecalho_ou_vinculo_declarado(tmp_path):
    doc = fonte(tmp_path, pdf(tmp_path, texto="Peticao sem numero principal"), "pdf", vinculo_cnj="cabecalho")
    assert converter_documento(doc, tmp_path / "texto").estado_leitura == "cnj_nao_comprovado"
    assert converter_documento(replace(doc, vinculo_cnj="declarado_usuario"), tmp_path / "texto").estado_leitura == "texto_disponivel"


def test_pdf_com_mais_de_200_paginas_e_recusado(tmp_path):
    writer = PdfWriter()
    for _ in range(201):
        writer.add_blank_page(400, 400)
    path = tmp_path / "grande.pdf"
    writer.write(path)
    assert converter_documento(fonte(tmp_path, path.read_bytes(), "pdf"), tmp_path / "texto").estado_leitura == "limite_atingido"


def test_cliente_real_nao_habilita_download_sem_rota_comprovada(monkeypatch):
    c = ClienteLote()
    def proibido(*args, **kwargs):
        pytest.fail("Não deve abrir rede para rota documental não validada")
    monkeypatch.setattr(c.opener, "open", proibido)
    with pytest.raises(FalhaConsulta) as erro:
        c.get_bytes("https://esaj.tjsp.jus.br/cpopg/decisao.pdf?numeroProcesso=" + cnj())
    assert erro.value.status == "rota_documental_nao_validada"
    assert c.requisicoes == 0
