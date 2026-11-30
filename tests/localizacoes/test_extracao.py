from dataclasses import replace

import pytest

from guicredito.localizacoes.entrada import ler_manifesto
from guicredito.localizacoes.extracao import extrair_ocorrencias
from guicredito.localizacoes.modelos import EntidadeLocal


def contexto(entrada, texto):
    lote = ler_manifesto(entrada())
    doc = replace(lote.documentos[0], texto=texto)
    pessoa = next(e for e in lote.entidades if e.tipo == "devedor_pf")
    entidades = (*lote.entidades,
        EntidadeLocal("pj", doc.processo, "devedor_pj", "Empresa Fictícia Ltda"),
        EntidadeLocal("bem", doc.processo, "imovel", "Bem Fictício"),
        EntidadeLocal("parte2", doc.processo, "devedor_pf", "Outra Pessoa Fictícia"))
    return doc, entidades, pessoa


def test_qualificacao_advogado_pj_imovel_nao_se_misturam(entrada):
    doc, entidades, pessoa = contexto(entrada, """Executado: Pessoa Fictícia, residente na Rua Alfa Fictícia, 10, apto 2, Centro, Campinas/SP, CEP 01234-000.
Advogado: Patrono Fictício, escritório na Avenida Beta Fictícia, 20, São Paulo/SP.
Executada: Empresa Fictícia Ltda, com sede na Rua Gama Fictícia, s/n, Santos/SP.
Imóvel: Bem Fictício, situado na Rua Delta Fictícia, 30, Santos/SP.
""")
    ocorrencias = extrair_ocorrencias(doc, entidades)
    assert [(o.entidade_id, o.categoria, o.finalidade) for o in ocorrencias] == [
        (pessoa.id, "endereco_parte", "residencial_declarado"),
        (None, "outro", "nao_informada"),
        ("pj", "endereco_parte", "sede"),
        ("bem", "local_imovel", "imovel_descrito"),
    ]
    assert (ocorrencias[0].cep, ocorrencias[0].complemento, ocorrencias[0].municipio) == ("01234-000", "apto 2", "Campinas")
    assert ocorrencias[2].numero == "s/n"
    assert ocorrencias[0].pagina_secao.endswith("linha 1")


@pytest.mark.parametrize("prefixo,entidade,categoria", [
    ("Executado: Outra Pessoa Fictícia, residente na", "parte2", "endereco_parte"),
    ("Executados: Pessoa Fictícia e Outra Pessoa Fictícia, residentes na", None, "sem_atribuicao"),
    ("Inventariante: Pessoa Fictícia, residente na", None, "outro"),
    ("Executado: Pessoa Fictícia, representado pelo inventariante Outra Pessoa Fictícia, residente na", None, "outro"),
    ("Pessoa Fictícia\n", None, "sem_atribuicao"),
    ("", None, "sem_atribuicao"),
])
def test_atribuicao_exige_papel_e_sujeito_univocos(entrada, prefixo, entidade, categoria):
    doc, entidades, _ = contexto(entrada, prefixo + " Rua Fictícia, 1, Campinas/SP.")
    ocorrencia, = extrair_ocorrencias(doc, entidades)
    assert (ocorrencia.entidade_id, ocorrencia.categoria) == (entidade, categoria)


def test_endereco_multilinha_em_qualificacao_explicita(entrada):
    doc, entidades, pessoa = contexto(entrada, "Executado: Pessoa Fictícia, residente na\nRua Fictícia, 1,\nCampinas/SP, CEP 01234-000.\n\nRodapé do advogado\nRua Outro Lugar, 2, Santos/SP.")
    a, b = extrair_ocorrencias(doc, entidades)
    assert (a.entidade_id, a.municipio) == (pessoa.id, "Campinas")
    assert b.entidade_id is None


def test_correspondencia_nao_vira_residencia_e_pj_nao_ganha_residencial(entrada):
    doc, entidades, _ = contexto(entrada, "Executado: Pessoa Fictícia, endereço de correspondência: Rua Fictícia, 1.\nExecutada: Empresa Fictícia Ltda, residente na Rua Fictícia, 2.")
    a, b = extrair_ocorrencias(doc, entidades)
    assert a.finalidade == "correspondencia"
    assert b.finalidade == "nao_informada"
    assert a.municipio is None


def test_matricula_igual_em_cartorios_diferentes_exige_referencia(entrada):
    doc, entidades, _ = contexto(entrada, "Imóvel: matrícula 123, 1º CRI Fictício, situado na Rua Fictícia, 1.\nImóvel: matrícula 123, situado na Rua Fictícia, 2.")
    entidades += (
        EntidadeLocal("bem1", doc.processo, "imovel", "matrícula 123", "1º CRI Fictício"),
        EntidadeLocal("bem2", doc.processo, "imovel", "matrícula 123", "2º CRI Fictício"),
    )
    a, b = extrair_ocorrencias(doc, entidades)
    assert a.entidade_id == "bem1"
    assert (b.entidade_id, b.categoria) == (None, "sem_atribuicao")


def test_nao_herda_entidade_de_outro_cnj(entrada):
    doc, entidades, _ = contexto(entrada, "Executado: Pessoa Fictícia, residente na Rua Fictícia, 1.")
    entidades = tuple(replace(e, processo="outro") for e in entidades)
    ocorrencia, = extrair_ocorrencias(doc, entidades)
    assert ocorrencia.entidade_id is None


def test_duas_declaracoes_de_residencia_e_bem_separadas(entrada):
    doc, entidades, pessoa = contexto(entrada, "Executado: Pessoa Fictícia, residente na Rua Fictícia, 1.\nImóvel: Bem Fictício, onde o devedor reside, situado na Rua Fictícia, 1.")
    a, b = extrair_ocorrencias(doc, entidades)
    assert (a.entidade_id, b.entidade_id) == (pessoa.id, "bem")
    assert (a.categoria, b.categoria) == ("endereco_parte", "local_imovel")


@pytest.mark.parametrize("resultado", ["positiva", "mudou-se", "desconhecido", "não localizado"])
def test_data_do_evento_antigo_e_resultado_diligencia_sao_preservados(entrada, resultado):
    doc, entidades, _ = contexto(entrada, f"Executado: Pessoa Fictícia, diligência de 15/03/2022, resultado: {resultado}, no endereço Rua Fictícia, 1, Campinas/SP.")
    doc = replace(doc, data_documento="2026-11-29")
    ocorrencia, = extrair_ocorrencias(doc, entidades)
    assert ocorrencia.data_evento == "2022-03-15"
    assert ocorrencia.resultado_diligencia == resultado
    assert ocorrencia.finalidade == "citacao"


def test_endereco_de_advogado_na_mesma_linha_nao_herda_devedor(entrada):
    doc, entidades, pessoa = contexto(entrada, "Executado: Pessoa Fictícia, residente na Rua Alfa Fictícia, 1, Campinas/SP. Endereço do advogado na Rua Beta Fictícia, 2, Santos/SP.")
    a, b = extrair_ocorrencias(doc, entidades)
    assert a.entidade_id == pessoa.id
    assert b.entidade_id is None
    assert "advogado" not in a.endereco_original


def test_rodape_sem_rotulo_nao_herda_sujeito(entrada):
    doc, entidades, _ = contexto(entrada, "Executado: Pessoa Fictícia, parte sem endereço informado.\nEscritório Fictício — OAB/SP 123\nRua Profissional Fictícia, 10, Santos/SP.")
    o, = extrair_ocorrencias(doc, entidades)
    assert o.entidade_id is None


def test_duas_diligencias_na_mesma_linha_preservam_cada_ato(entrada):
    doc, entidades, pessoa = contexto(entrada, "Executado: Pessoa Fictícia, diligência de 01/03/2022, resultado: positiva, na Rua Alfa Fictícia, 1. Executado: Pessoa Fictícia, diligência de 02/04/2023, resultado: negativa, na Rua Beta Fictícia, 2.")
    a, b = extrair_ocorrencias(doc, entidades)
    assert [(o.entidade_id, o.data_evento, o.resultado_diligencia) for o in (a, b)] == [(pessoa.id, "2022-03-01", "positiva"), (pessoa.id, "2023-04-02", "negativa")]
    assert "Beta" not in a.trecho
    assert "Alfa" not in b.trecho


def test_matricula_sem_cartorio_nao_identifica_bem_mesmo_so_havendo_um(entrada):
    doc, entidades, _ = contexto(entrada, "Imóvel: matrícula 123, situado na Rua Fictícia, 1.")
    entidades += (EntidadeLocal("incompleto", doc.processo, "imovel", "matrícula 123"),)
    o, = extrair_ocorrencias(doc, entidades)
    assert (o.entidade_id, o.categoria) == (None, "sem_atribuicao")


def test_uma_descricao_explicita_de_imovel_e_residencia_gera_duas_afirmacoes(entrada):
    doc, entidades, pessoa = contexto(entrada, "Imóvel: Bem Fictício, onde reside a executada Pessoa Fictícia, situado na Rua Fictícia, 1, Santos/SP.")
    ocorrencias = extrair_ocorrencias(doc, entidades)
    assert {(o.entidade_id, o.categoria, o.finalidade) for o in ocorrencias} == {
        ("bem", "local_imovel", "imovel_descrito"),
        (pessoa.id, "endereco_parte", "residencial_declarado"),
    }
    assert len({o.id for o in ocorrencias}) == 2


def test_duas_diligencias_com_sujeito_compartilhado_preservam_atos(entrada):
    doc, entidades, pessoa = contexto(entrada, "Executado: Pessoa Fictícia, diligência positiva em 01/03/2022 na Rua Alfa, 1; diligência negativa em 02/04/2023 na Rua Beta, 2.")
    a, b = extrair_ocorrencias(doc, entidades)
    assert [(o.entidade_id, o.data_evento, o.resultado_diligencia) for o in (a, b)] == [(pessoa.id, "2022-03-01", "positiva"), (pessoa.id, "2023-04-02", "negativa")]


def test_residencia_expressamente_declarada_na_descricao_do_imovel(entrada):
    doc, entidades, pessoa = contexto(entrada, "Imóvel: Bem Fictício, residência expressamente declarada da executada Pessoa Fictícia, situado na Rua Fictícia, 2.")
    ocorrencias = extrair_ocorrencias(doc, entidades)
    assert {(o.entidade_id, o.categoria) for o in ocorrencias} == {("bem", "local_imovel"), (pessoa.id, "endereco_parte")}


def test_qualificacao_interrompida_por_cabecalho_profissional_nao_herda(entrada):
    doc, entidades, _ = contexto(entrada, "Executado: Pessoa Fictícia, residente na\nEscritório Fictício\nRua Profissional, 1.")
    o, = extrair_ocorrencias(doc, entidades)
    assert o.entidade_id is None
