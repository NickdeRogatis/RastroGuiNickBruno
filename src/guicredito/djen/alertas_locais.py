"""Versioned local evidence import, validated before any downloads."""
import hashlib
import json
import re
from datetime import date
from pathlib import Path

from .alertas import TIPOS, VERSAO_ALERTAS
from .modelos import AlertaCaso, EvidenciaAlerta, VinculoAlertaRevisado

ETAPAS = {"mencao", "pedido", "divida", "decisao", "situacao", "quitacao", "encerramento", "negacao"}


def evidencia_do_dict(dado):
    campos = dict(dado)
    campos['data_publicacao'] = date.fromisoformat(campos['data_publicacao'])
    campos['data_evento'] = date.fromisoformat(campos['data_evento']) if campos.get('data_evento') is not None else None
    return EvidenciaAlerta(**campos)


def alerta_do_dict(dado):
    return AlertaCaso(**(dado | {'evidencias': tuple(evidencia_do_dict(e) for e in dado['evidencias'])}))


def _cnj(valor):
    if not isinstance(valor, str):
        raise ValueError('CNJ deve ser texto com 20 dígitos')
    digitos = re.sub(r'[^0-9]', '', valor)
    if not re.fullmatch(r'[0-9.\-]+', valor) or len(digitos) != 20:
        raise ValueError('CNJ deve conter 20 dígitos, com ou sem máscara')
    if int(digitos[:7] + digitos[9:] + digitos[7:9]) % 97 != 1:
        raise ValueError('dígito verificador do CNJ inválido')
    return digitos


def _texto(valor, campo):
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f'{campo} deve ser texto não vazio')


def carregar_alertas_locais(caminho: Path | None):
    if caminho is None:
        return (), (), VERSAO_ALERTAS, 'Nenhuma fonte local importada.'
    try:
        bruto = caminho.read_bytes()
        dados = json.loads(bruto)
        if not isinstance(dados, dict) or dados.get('versao') != 1 or set(dados) != {'versao', 'evidencias', 'vinculos'}:
            raise ValueError('esperado objeto com versao: 1, evidencias e vinculos')
        if not isinstance(dados['evidencias'], list) or not isinstance(dados['vinculos'], list):
            raise ValueError('evidencias e vinculos devem ser listas')
        evidencias = []
        for d in dados['evidencias']:
            e = evidencia_do_dict(d | {'processo_origem': _cnj(d['processo_origem'])})
            if e.tipo not in TIPOS or e.etapa not in ETAPAS:
                raise ValueError('tipo ou etapa desconhecidos')
            for campo in ('trecho', 'fonte'):
                _texto(getattr(e,campo), campo)
            for campo in ('sujeito','documento','polo','imovel_id','obrigacao_id'):
                if getattr(e,campo) is not None:
                    _texto(getattr(e,campo),campo)
            if e.polo not in {None, 'devedor', 'credor', 'terceiro'}:
                raise ValueError('polo deve ser devedor, credor ou terceiro')
            if e.tipo == 'condominio' and e.etapa in {'decisao','situacao','encerramento'}:
                raise ValueError('condominio usa divida, quitacao, pedido ou mencao')
            if e.tipo != 'condominio' and e.etapa in {'divida','quitacao'}:
                raise ValueError('RJ/falência não usam divida/quitacao')
            evidencias.append(e)
        vinculos = []
        for d in dados['vinculos']:
            v = VinculoAlertaRevisado(**(d | {
                'caso_alvo': _cnj(d['caso_alvo']), 'processo_origem': _cnj(d['processo_origem']),
                'revisado_em': date.fromisoformat(d['revisado_em']),
            }))
            for campo in ('sujeito_origem','sujeito_alvo','evidencia'):
                _texto(getattr(v,campo),campo)
            if v.polo_alvo not in {'devedor', 'credor'}:
                raise ValueError('polo_alvo deve ser devedor ou credor')
            if v.imovel_id is not None:
                _texto(v.imovel_id, 'imovel_id')
            vinculos.append(v)
        digest = hashlib.sha256(bruto).hexdigest()
        return tuple(evidencias), tuple(vinculos), f'{VERSAO_ALERTAS}:{digest}', f'{caminho.name} (SHA-256 {digest})'
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ValueError(f'Evidências de alertas inválidas em {caminho}: {exc}') from exc


def cobertura_alertas(cadernos, fonte):
    dias = sorted({info.data for info, _ in cadernos})
    intervalo = f'{dias[0]:%d/%m/%Y} a {dias[-1]:%d/%m/%Y}; {len(dias)} cadernos' if dias else 'Nenhum caderno'
    return f'{intervalo}. {fonte} Apenas fontes lidas, sem novas buscas; sem informação não significa ausência.'


def novo_destino(caminho):
    base, numero = caminho.stem, 2
    while caminho.exists():
        caminho = caminho.with_name(f'{base}_rodada_{numero}{caminho.suffix}')
        numero += 1
    return caminho
