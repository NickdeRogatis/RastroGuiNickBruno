from dataclasses import replace

from guicredito.djen.casos import montar_casos, resumir
from guicredito.djen.modelos import Destinatario, Parte
from guicredito.djen import partes
from tests.djen.test_eventos import publicacao


def test_espolio_e_representante_nao_sao_dois_devedores():
    pub = publicacao("EXECUTADO: ESPÓLIO DE JOÃO EXEMPLO, representado por MARIA EXEMPLO ADVOGADO: ADV EXEMPLO")
    c = montar_casos([resumir(pub)])[0]
    assert c.devedor == "ESPÓLIO DE JOÃO EXEMPLO"
    assert partes.classificar_composicao(c.devedores) == (True, False)


def test_composicao_deduplica_documento_e_exclui_representante():
    devedores = (Parte("JOÃO EXEMPLO", False, "12345678901"),
                 Parte("JOÃO EXEMPLO DA SILVA", False, "12345678901"),
                 Parte("MARIA EXEMPLO", False, papel="inventariante"))
    assert partes.classificar_composicao(devedores) == (False, False)
    assert partes.classificar_composicao(devedores + (Parte("LOJA EXEMPLO LTDA", True),)) == (False, True)


def test_preserva_pj_e_documentos_no_polo_passivo():
    pub = publicacao("EXECUTADO: LOJA EXEMPLO LTDA, CNPJ: 12.345.678/0001-90 ADVOGADO: ADV EXEMPLO")
    c = montar_casos([resumir(pub)])[0]
    assert c.devedor == "LOJA EXEMPLO LTDA"
    assert c.devedores[0].documento == "12345678000190"
    assert c.so_empresa


def test_espolio_credor_nao_e_devedor():
    pub = replace(publicacao("Intime-se."), destinatarios=(
        Destinatario("ESPÓLIO DE JOÃO EXEMPLO", "A"), Destinatario("LOJA EXEMPLO LTDA", "P")))
    c = montar_casos([resumir(pub)])[0]
    assert partes.classificar_composicao(c.devedores) == (False, False)


def test_cpf_destinatario_e_cabecalho_nao_duplicam_parte():
    pub = replace(publicacao("EXECUTADO: JOÃO EXEMPLO, CPF: 123.456.789-01 ADVOGADO: ADV EXEMPLO"),
                  destinatarios=(Destinatario("JOÃO EXEMPLO", "P"),))
    c = montar_casos([resumir(pub)])[0]
    assert len(c.devedores) == 1
    assert c.devedores[0].documento == "12345678901"
