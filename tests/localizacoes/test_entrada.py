import json

import pytest

from guicredito.localizacoes.entrada import ler_manifesto
from conftest import cnj


def test_importa_fonte_hash_sem_inventar_data_e_ids_estaveis(entrada):
    caminho = entrada()
    lote = ler_manifesto(caminho)
    doc = lote.documentos[0]
    assert doc.data_documento is None
    assert len(doc.sha256) == 64
    assert doc.processo == cnj()
    assert lote == ler_manifesto(caminho)
    assert not lote.pendencias


def test_cnj_divergente_nao_e_atribuido_ao_caso(entrada):
    lote = ler_manifesto(entrada(f"Processo: {cnj(2)}"))
    assert not lote.documentos
    assert "CNJ divergente" in lote.pendencias[0].motivo


def test_cnj_ausente_exige_vinculo_declarado_visivel(entrada):
    assert not ler_manifesto(entrada("Qualificação sem número")).documentos
    lote = ler_manifesto(entrada("Qualificação sem número", vinculo_declarado=True))
    assert lote.documentos[0].vinculo_declarado is True
    assert any("declarado" in p.motivo for p in lote.pendencias)


def test_mesmo_nome_em_dois_casos_nao_funde_entidades(entrada):
    caminho = entrada()
    dados = json.loads(caminho.read_text())
    dados["entidades"].append({**dados["entidades"][0], "processo": cnj(2)})
    caminho.write_text(json.dumps(dados))
    partes = [e for e in ler_manifesto(caminho).entidades if e.tipo == "devedor_pf"]
    assert len(partes) == len({e.id for e in partes}) == 2


@pytest.mark.parametrize("arquivo,motivo", [("ausente.txt", "ausente"), ("imagem.pdf", "Formato"), ("foto.png", "Formato")])
def test_documento_indisponivel_vira_pendencia(entrada, arquivo, motivo):
    lote = ler_manifesto(entrada(caminho=arquivo))
    assert not lote.documentos
    assert motivo in lote.pendencias[0].motivo


@pytest.mark.parametrize("arquivo", ["../externo.txt", "/tmp/externo.txt", "https://exemplo.test/doc.txt"])
def test_nao_le_fora_da_pasta_do_manifesto(entrada, arquivo):
    with pytest.raises(ValueError, match="local|pasta"):
        ler_manifesto(entrada(caminho=arquivo))


def test_symlink_para_fora_e_recusado(entrada, tmp_path):
    caminho = entrada(caminho="link.txt")
    (tmp_path / "link.txt").symlink_to(tmp_path.parent / "externo.txt")
    with pytest.raises(ValueError, match="pasta"):
        ler_manifesto(caminho)


def test_json_com_texto_data_e_pagina(entrada, tmp_path):
    caminho = entrada(caminho="evidencia.json", data_documento="2022-01-15", pagina_secao="p. 2")
    (tmp_path / "evidencia.json").write_text(json.dumps({"texto": f"Processo: {cnj()}\nSem endereço."}))
    doc = ler_manifesto(caminho).documentos[0]
    assert doc.data_documento == "2022-01-15"
    assert doc.pagina_secao == "p. 2"


def test_ids_duplicados_e_data_invalida_sao_erro(entrada):
    with pytest.raises(ValueError, match="data"):
        ler_manifesto(entrada(data_documento="ontem"))
    caminho = entrada()
    dados = json.loads(caminho.read_text())
    dados["documentos"] *= 2
    caminho.write_text(json.dumps(dados))
    with pytest.raises(ValueError, match="duplicado"):
        ler_manifesto(caminho)


def test_cnj_em_citacao_nao_supera_cabecalho_divergente(entrada):
    lote = ler_manifesto(entrada(f"Processo: {cnj(2)}\nCita como precedente os autos {cnj()}."))
    assert not lote.documentos
    assert any("CNJ divergente" in p.motivo for p in lote.pendencias)


def test_documento_json_cnj_tipo_invalido_fica_pendente(entrada, tmp_path):
    caminho = entrada(caminho="invalido.json")
    (tmp_path / "invalido.json").write_text(json.dumps({"texto": "exemplo", "processo": 123}))
    lote = ler_manifesto(caminho)
    assert not lote.documentos
    assert "ilegível" in lote.pendencias[0].motivo


def test_apenas_citacao_de_cnj_exige_vinculo_declarado(entrada):
    caminho = entrada(f"O precedente citado é o processo {cnj()}.")
    assert not ler_manifesto(caminho).documentos
    assert ler_manifesto(entrada(f"O precedente citado é o processo {cnj()}.", vinculo_declarado=True)).documentos


def test_cnj_explicito_no_json_identifica_documento_sem_numero_no_texto(entrada, tmp_path):
    caminho = entrada(caminho="evidencia.json")
    (tmp_path / "evidencia.json").write_text(json.dumps({"texto": "Texto fornecido", "processo": cnj()}))
    assert len(ler_manifesto(caminho).documentos) == 1
