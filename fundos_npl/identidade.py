import re
import unicodedata
from .modelos import Fundo, Parte


def normalizar(texto: str) -> str:
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', texto.casefold())
                           if not unicodedata.combining(c)).split())


def normalizar_cnj(valor: str) -> str:
    if not re.fullmatch(r'(?:\d{20}|\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4})', valor.strip()):
        raise ValueError('Número CNJ incompleto')
    n = re.sub(r'\D', '', valor)
    if int(n[:7] + n[9:] + n[7:9]) % 97 != 1:
        raise ValueError('Dígito verificador CNJ inválido')
    return n


def formatar_cnj(n: str) -> str:
    n = normalizar_cnj(n)
    return f'{n[:7]}-{n[7:9]}.{n[9:13]}.{n[13]}.{n[14:16]}.{n[16:]}'


def contem(texto: str, termo: str) -> bool:
    return bool(re.search(r'(?<!\w)' + re.escape(normalizar(termo)) + r'(?!\w)', normalizar(texto)))


def vincular_fundo(fundo: Fundo, partes: tuple[Parte, ...], texto: str) -> str:
    nominal = False
    conflito = False
    for p in partes:
        documento = re.sub(r'\D', '', p.documento or '')
        if documento == fundo.cnpj:
            return 'documental'
        if any(v.validada and not v.ampla and contem(p.nome, v.texto) for v in fundo.variantes):
            conflito |= bool(documento)
            nominal |= not documento
    if conflito:
        return 'pendente'
    if nominal:
        return 'nominal'
    if any(v.validada and contem(texto + ' ' + ' '.join(p.nome for p in partes), v.texto)
           for v in fundo.variantes):
        return 'pendente'
    return 'sem_correspondencia'
