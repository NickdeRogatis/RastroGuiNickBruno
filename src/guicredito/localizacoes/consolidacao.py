from collections import defaultdict

from guicredito.djen.texto import normalizar
from .modelos import EntidadeLocal, OcorrenciaLocal, ResumoLocal


def consolidar(ocorrencias: tuple[OcorrenciaLocal, ...], entidades: tuple[EntidadeLocal, ...] = ()) -> tuple[ResumoLocal, ...]:
    grupos = defaultdict(dict)
    for e in entidades:
        grupos[e.id] = {}
    for o in ocorrencias:
        grupos[o.entidade_id or f"sem:{o.id}"][o.id] = o
    resumos = []
    for chave, grupo in grupos.items():
        valores = tuple(grupo.values())
        entidade_id = valores[0].entidade_id if valores else chave
        pendencias = []
        if not valores:
            situacao = "nao_informado"
            pendencias.append("Não informado no material interpretado; não prova ausência de endereço.")
        elif entidade_id is None:
            situacao = "sem_atribuicao"
            pendencias.append("Conferir sujeito e finalidade no documento; não atribuir por proximidade.")
        else:
            if all(o.categoria == "local_processo" for o in valores):
                municipios = {normalizar(o.municipio) for o in valores if o.municipio}
                ufs = {o.uf for o in valores if o.uf}
                divergente = len(municipios) > 1 or len(ufs) > 1
            else:
                divergente = len({normalizar(o.endereco_original) for o in valores}) > 1
            situacao = "divergente" if divergente else "informado_no_documento"
            if situacao == "divergente":
                pendencias.append("Fontes com informações diferentes; nenhuma confirma residência atual.")
        if any(o.data_evento is None for o in valores):
            pendencias.append("Há ocorrência sem data do evento; data de importação não a substitui.")
        if any(o.municipio is None for o in valores):
            pendencias.append("Município não determinado em parte do material.")
        resumos.append(ResumoLocal(entidade_id, tuple(grupo), situacao, tuple(pendencias)))
    return tuple(resumos)
