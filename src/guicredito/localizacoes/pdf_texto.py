"""Worker isolado: PDF textual, sem OCR ou execução de conteúdo incorporado."""
import json
from pathlib import Path
import sys


def converter(caminho):
    try:
        from pypdf import PdfReader
    except ImportError:
        return {"estado": "dependencia_ausente", "motivo": "Instale: .venv/bin/python -m pip install -e '.[documentos]'"}
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    except (ImportError, ValueError, OSError):
        pass  # Limites de tamanho/páginas/tempo continuam obrigatórios.
    try:
        pdf = PdfReader(caminho)
        if pdf.is_encrypted:
            return {"estado": "pdf_protegido"}
        if len(pdf.pages) > 200:
            return {"estado": "limite_atingido"}
        paginas = [p.extract_text() or "" for p in pdf.pages]
        return {"estado": "texto_disponivel" if any(p.strip() for p in paginas) else "sem_texto", "paginas": paginas}
    except MemoryError:
        return {"estado": "limite_atingido"}
    except Exception:
        return {"estado": "formato_nao_suportado", "motivo": "PDF ilegível"}


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(json.dumps(converter(sys.argv[1]), ensure_ascii=False), encoding="utf-8")
