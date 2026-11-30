from dataclasses import asdict
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from .entrada import ler_manifesto
from .extracao import extrair_ocorrencias
from .modelos import DocumentoLocal, EntidadeLocal, LoteLocal, OcorrenciaLocal, PendenciaLocal, RevisaoLocal, identificador
from .processo import extrair_local_processo
from .relatorio import exportar
from .revisao import registrar_revisoes
from .publicos import extrair_publicas

ARQUIVOS = ("manifesto.json", "ocorrencias.json", "revisoes.json", "localizacoes.xlsx", "relatorio.html")


def _ler(caminho: Path):
    return json.loads(caminho.read_text(encoding="utf-8"))


def _gravar(caminho: Path, dados):
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _identidade(manifesto: Path, lote: LoteLocal) -> str:
    # Hash do conteúdo é deliberadamente separado da identidade da seleção.
    entrada = _ler(manifesto)
    documentos = sorted((d["processo"], d["id"], d["caminho"]) for d in entrada["documentos"])
    return identificador(str(manifesto.resolve()), lote.lote_id, [asdict(e) for e in sorted(lote.entidades, key=lambda e: e.id)], documentos)


def _backup(saida: Path) -> Path:
    return saida.parent / f".{saida.name}.localizacoes.backup"


@contextmanager
def _bloquear(saida: Path):
    saida = Path(saida).absolute()
    if saida.is_symlink():
        raise ValueError("Pasta de saída não pode ser link simbólico")
    saida = saida.resolve()
    saida.parent.mkdir(parents=True, exist_ok=True)
    trava = saida.parent / f".{saida.name}.localizacoes.lock"
    try:
        trava.mkdir()
    except FileExistsError:
        raise ValueError("Lote em uso por outro comando; aguarde e tente novamente. Se houve interrupção, confira a trava antes de removê-la.") from None
    try:
        backup = _backup(saida)
        if backup.exists():
            if backup.is_symlink():
                raise ValueError("Backup não pode ser link simbólico")
            if not saida.exists():
                os.replace(backup, saida)
            elif (_ler(backup / "manifesto.json").get("identidade") == _ler(saida / "manifesto.json").get("identidade")):
                # A troca do diretório já foi concluída antes da interrupção.
                shutil.rmtree(backup)
            else:
                raise ValueError("Backup de outro lote; conferir antes de continuar")
        yield
    finally:
        trava.rmdir()


def _salvar(saida, meta, lote, ocorrencias, revisoes):
    for nome in ARQUIVOS:
        if (saida / nome).is_symlink():
            raise ValueError("Arquivo de saída não pode ser link simbólico")
    # Publicar o conjunto, sob trava. Qualquer falha na troca restaura a versão anterior.
    with TemporaryDirectory(prefix=".localizacoes-", dir=saida.parent) as temp:
        pasta, backup = Path(temp) / "novo", _backup(saida)
        pasta.mkdir()
        if saida.exists():
            for extra in saida.iterdir():
                if extra.name in ARQUIVOS:
                    continue
                if extra.is_dir() and not extra.is_symlink():
                    shutil.copytree(extra, pasta / extra.name, symlinks=True)
                else:
                    shutil.copy2(extra, pasta / extra.name, follow_symlinks=False)
        _gravar(pasta / "manifesto.json", meta)
        _gravar(pasta / "ocorrencias.json", [asdict(o) for o in ocorrencias])
        _gravar(pasta / "revisoes.json", [asdict(r) for r in revisoes])
        exportar(pasta, lote, ocorrencias, revisoes)
        if saida.exists():
            os.replace(saida, backup)
        try:
            os.replace(pasta, saida)
        except BaseException:
            if backup.exists():
                os.replace(backup, saida)
            raise
        if backup.exists():
            shutil.rmtree(backup)


def processar(manifesto: Path, saida: Path) -> Path:
    with _bloquear(saida):
        return _processar(manifesto, saida)


def _processar(manifesto: Path, saida: Path) -> Path:
    manifesto, saida = Path(manifesto).resolve(), Path(saida).absolute()
    lote = ler_manifesto(manifesto)
    if saida.is_symlink():
        raise ValueError("Pasta de saída não pode ser link simbólico")
    saida = saida.resolve()
    entradas = [manifesto, *((manifesto.parent / d["caminho"]).resolve() for d in _ler(manifesto)["documentos"])]
    if any(p in {saida / n for n in ARQUIVOS} for p in entradas):
        raise ValueError("Saída não pode sobrescrever documento de origem")
    identidade = _identidade(manifesto, lote)
    anterior = None
    revisoes = ()
    if saida.exists() and any(saida.iterdir()):
        if not (saida / "manifesto.json").is_file():
            raise ValueError("Pasta não pertence a este módulo ou contém outro lote")
        anterior = _ler(saida / "manifesto.json")
        if anterior.get("identidade") != identidade:
            raise ValueError("Pasta pertence a outro lote; escolher outra saída")
        revisoes = tuple(RevisaoLocal(**r) for r in _ler(saida / "revisoes.json"))
    ocorrencias, pendencias = [], list(lote.pendencias)
    # Inicial primeiro, sem apagar ou dar precedência temporal aos documentos posteriores.
    for d in sorted(lote.documentos, key=lambda d: d.tipo != "peticao_inicial"):
        if d.origem == "tribunal_publico":
            enderecos = extrair_publicas(d, lote.entidades)
        else:
            ocorrencias.extend(extrair_local_processo(d))
            enderecos = extrair_ocorrencias(d, lote.entidades)
        ocorrencias.extend(enderecos)
        if not enderecos:
            pendencias.append(PendenciaLocal(d.processo, d.id, "Nenhum endereço reconhecido; conferir texto e estrutura do documento."))
    ocorrencias = tuple({o.id: o for o in ocorrencias}.values())
    lote = LoteLocal(lote.lote_id, lote.entidades, lote.documentos, tuple(pendencias))
    agora = datetime.now(timezone.utc).isoformat()
    meta = {
        "versao": 1, "identidade": identidade, "lote_id": lote.lote_id,
        "fonte_manifesto": str(manifesto), "selecao": _ler(manifesto),
        "importado_em": anterior["importado_em"] if anterior else agora, "atualizado_em": agora,
        "entidades": [asdict(e) for e in lote.entidades], "documentos": [asdict(d) for d in lote.documentos],
        "pendencias": [asdict(p) for p in lote.pendencias],
        "estatisticas": {"documentos_legiveis": len(lote.documentos), "ocorrencias": len(ocorrencias),
            "sem_atribuicao": sum(o.categoria == "sem_atribuicao" for o in ocorrencias),
            "entidades_sem_ocorrencia": sum(not any(o.entidade_id == e.id for o in ocorrencias) for e in lote.entidades)},
    }
    _salvar(saida, meta, lote, ocorrencias, revisoes)
    return saida / "localizacoes.xlsx"


def revisar(saida: Path, arquivo: Path) -> Path:
    with _bloquear(saida):
        return _revisar(saida, arquivo)


def _revisar(saida: Path, arquivo: Path) -> Path:
    saida = Path(saida).resolve()
    meta = _ler(saida / "manifesto.json")
    manifesto = Path(meta["fonte_manifesto"])
    atual = ler_manifesto(manifesto)
    if _identidade(manifesto, atual) != meta["identidade"] or [asdict(d) for d in atual.documentos] != meta["documentos"]:
        raise ValueError("Fonte ou seleção alterada; reprocessar antes de revisar")
    lote = LoteLocal(meta["lote_id"], tuple(EntidadeLocal(**e) for e in meta["entidades"]), tuple(DocumentoLocal(**d) for d in meta["documentos"]), tuple(PendenciaLocal(**p) for p in meta["pendencias"]))
    ocorrencias = tuple(OcorrenciaLocal(**o) for o in _ler(saida / "ocorrencias.json"))
    historico = tuple(RevisaoLocal(**r) for r in _ler(saida / "revisoes.json"))
    novas = _ler(Path(arquivo))
    if not isinstance(novas, list):
        raise ValueError("Arquivo de revisões deve ser lista JSON")
    try:
        novas = tuple(RevisaoLocal(**r) for r in novas)
    except TypeError:
        raise ValueError("Campos inválidos no arquivo de revisões") from None
    revisoes = registrar_revisoes(historico, novas, ocorrencias, lote.documentos)
    meta["atualizado_em"] = datetime.now(timezone.utc).isoformat()
    _salvar(saida, meta, lote, ocorrencias, revisoes)
    return saida / "localizacoes.xlsx"
