"""Prepara versões imutáveis; nunca promove cache externo a documento fornecido."""
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path

from .aquisicao_modelos import DocumentoAdquirido, Preparacao
from .documentos import converter_documento
from .entrada import ler_manifesto
from .modelos import identificador
from .publicos import projetar


def hash_texto(texto: str) -> str:
    return sha256(" ".join(texto.split()).encode()).hexdigest()


def preparar_extracao(selecao, textos, documentos_fornecidos, destino: Path, *, proveniencia=None) -> Preparacao:
    destino = Path(destino).resolve()
    cnjs = {c.cnj for c in selecao.casos}
    pendencias, entidades = [], []
    todos = list(textos)
    if documentos_fornecidos is not None:
        entrada = Path(documentos_fornecidos).resolve()
        lote = ler_manifesto(entrada)  # Valida tipos, datas, CNJs e confinamento antes de qualquer leitura adicional.
        entidades.extend(asdict(e) for e in lote.entidades if e.processo in cnjs)
        itens = json.loads(entrada.read_text(encoding="utf-8"))["documentos"]
        from guicredito.aprofundamento.cnj import normalizar
        pdf_ids = {identificador(normalizar(i["processo"]), "documento", i["id"]) for i in itens if Path(i["caminho"]).suffix.lower() == ".pdf"}
        pendencias.extend(p.motivo for p in lote.pendencias if not (p.documento_id in pdf_ids and p.motivo.startswith("Formato não suportado")))
        for d in lote.documentos:
            if d.processo not in cnjs:
                pendencias.append("Documento fornecido fora da seleção; ignorado.")
                continue
            doc = DocumentoAdquirido(d.id, d.processo, d.origem, d.tipo, str((entrada.parent / d.caminho).resolve()), d.sha256, None, d.id, "declarado_usuario" if d.vinculo_declarado else "cabecalho", d.data_documento, None)
            todos.append(converter_documento(doc, destino / "conversoes_fornecidas"))
        # PDF é uma extensão de entrada do lote; o comando local TXT/JSON permanece compatível.
        for item in itens:
            processo = normalizar(item["processo"])
            caminho = (entrada.parent / item["caminho"]).resolve()
            if processo not in cnjs or caminho.suffix.lower() != ".pdf":
                continue
            if not caminho.is_file():
                pendencias.append(f"{processo}: PDF fornecido ausente")
                continue
            if caminho.stat().st_size > 20_000_000:
                pendencias.append(f"{processo}: limite_atingido — PDF excede 20 MB")
                continue
            doc = DocumentoAdquirido(identificador(processo, item["id"]), processo, item.get("origem", "fornecido_usuario"), item["tipo"], str(caminho), sha256(caminho.read_bytes()).hexdigest(), None, item["id"], "declarado_usuario" if item.get("vinculo_declarado") else "cabecalho", item.get("data_documento"), None)
            todos.append(converter_documento(doc, destino / "conversoes_fornecidas"))
    brutos_externos = {t.documento.sha256_bruto for t in todos if t.documento.origem == "tribunal_publico"}
    textos_externos = {hash_texto("\n".join(t.paginas)) for t in todos if t.documento.origem == "tribunal_publico" and t.paginas}
    brutos_externos.update((proveniencia or {}).get("brutos", []))
    textos_externos.update((proveniencia or {}).get("textos", []))
    # Inclui o bruto TXT/JSON externo: projeções de capa/movimentos podem ter texto diferente.
    for t in todos:
        if t.documento.origem == "tribunal_publico":
            try:
                bruto = Path(t.documento.caminho_bruto).read_text(encoding="utf-8-sig")
                textos_externos.add(hash_texto(bruto))
                if Path(t.documento.caminho_bruto).suffix == ".json":
                    texto = json.loads(bruto).get("texto")
                    if isinstance(texto, str):
                        textos_externos.add(hash_texto(texto))
            except (UnicodeError, ValueError, OSError):
                pass
    documentos, arquivos = [], {}
    for t in todos:
        d = t.documento
        if d.cnj not in cnjs:
            pendencias.append("Documento fora da seleção; ignorado.")
            continue
        if t.estado_leitura != "texto_disponivel":
            pendencias.append(f"{d.cnj}: {t.estado_leitura}" + (f" — {t.motivo}" if t.motivo else ""))
            continue
        origem = d.origem
        if origem == "fornecido_usuario" and (d.sha256_bruto in brutos_externos or hash_texto("\n".join(t.paginas)) in textos_externos):
            origem = "tribunal_publico"
            pendencias.append("Arquivo reapresentado tem origem externa conhecida; escopo público preservado.")
        for pagina, texto in enumerate(t.paginas, 1):
            locais = projetar(texto, d.cnj) if origem == "tribunal_publico" else []
            if origem == "tribunal_publico":
                texto = "\n".join(f"Resumo público: {o['categoria']} — {o['municipio']}/{o['uf'] or 'UF não informada'}" for o in locais) or "Nenhuma localização pública geral reconhecida nesta fonte."
                for o in locais:
                    if o["categoria"] == "local_imovel" and o["referencia"]:
                        entidades.append({"id": identificador(d.cnj, "imovel", o["referencia"]), "processo": d.cnj, "tipo": "imovel", "nome": "Imóvel documentado", "referencia": o["referencia"]})
            id_ = identificador(d.id, origem, pagina)
            caminho = f"fontes/{id_}.json"
            arquivos[caminho] = {"processo": d.cnj, "texto": texto}
            documentos.append({"id": id_, "processo": d.cnj, "tipo": d.tipo, "caminho": caminho, "data_documento": d.data_documento, "pagina_secao": f"página {pagina}", "origem": origem, "localizacoes_publicas": locais,
                "fonte_original": {"caminho": d.caminho_bruto, "sha256_bruto": d.sha256_bruto, "sha256_texto": t.sha256_texto, "url": d.url, "coletado_em": d.coletado_em, "vinculo_cnj": d.vinculo_cnj}})
    # Cada caso aparece, mesmo sem partes ou documentos disponíveis.
    entidades.extend({"id": "processo", "processo": c.cnj, "tipo": "processo", "nome": "Localização do processo"} for c in selecao.casos)
    entidades = list({(e["processo"], "processo" if e["tipo"] == "processo" else e["id"]): e for e in entidades}.values())
    documentos = list({(d["processo"], d["id"]): d for d in documentos}.values())
    versao = identificador(selecao.id, entidades, documentos, arquivos)
    pasta = destino / versao
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, dados in arquivos.items():
        arquivo = pasta / nome
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        conteudo = json.dumps(dados, ensure_ascii=False, indent=2)
        if arquivo.exists() and arquivo.read_text(encoding="utf-8") != conteudo:
            raise ValueError("Fonte preparada foi alterada; não sobrescrever versão imutável")
        arquivo.write_text(conteudo, encoding="utf-8")
    manifesto = pasta / "entrada.json"
    dados = {"lote_id": versao, "entidades": entidades, "documentos": documentos}
    conteudo = json.dumps(dados, ensure_ascii=False, indent=2)
    if manifesto.exists() and manifesto.read_text(encoding="utf-8") != conteudo:
        raise ValueError("Manifesto preparado foi alterado")
    manifesto.write_text(conteudo, encoding="utf-8")
    return Preparacao(str(manifesto), tuple(todos), tuple(dict.fromkeys(pendencias)))
