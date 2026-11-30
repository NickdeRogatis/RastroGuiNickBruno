# Alertas sem exclusão — Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans task-by-task. Execução pelo agente principal, sem subagentes, conforme preferência de Nick. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Avisar sobre dívida condominial no imóvel-alvo, recuperação judicial e falência, inclusive em processo relacionado, preservando seleção e pontuação.

**Architecture:** Uma camada independente extrai e consolida evidências de alerta. O DJEN preserva referências relevantes antes do filtro de cobrança e associa alertas às oportunidades após montar os casos. Planilha e cache carregam os avisos sem participação no cálculo do score.

**Tech Stack:** Python ≥3.12, dataclasses, biblioteca padrão, openpyxl e pytest; sem nova dependência.

**Spec:** [Regras e estados dos avisos](../specs/2026-11-29-alertas-condominio-rj-falencia-design.md).

## Execução concluída — 29/11/2026

- [x] Tarefa 1: modelos e extração contextual sem participação no score.
- [x] Tarefa 2: identidade, imóvel e cronologia conservadores; testes em `test_alertas.py`.
- [x] Tarefa 3: ambos os modos, JSON validado antes da coleta, cache versionado e testes de invariância em `test_pipeline_alertas.py`.
- [x] Tarefa 4: flags, evidências, legenda, documentação e prévia visual fictícia; suíte completa passou (907 testes).

Os passos abaixo preservam o roteiro original. A importação foi organizada em `djen/alertas_locais.py`; testes de vínculos/cache foram reunidos aos testes de alertas para comparar as duas modalidades. Identidade de unidade/endereço exige vínculo local revisado; extração automática de imóvel usa matrícula/cartório. Negação conflitante fica a conferir. Não houve consultas reais ou alterações de planilhas existentes. Commits por tarefa foram adiados porque os mesmos arquivos contêm mudanças simultâneas de score e outras funcionalidades; a implementação permanece local, sem empacotar trabalho alheio.

## Global Constraints

- Nenhum desses alertas exclui um caso, reduz pontos ou muda sua posição. Os demais filtros existentes continuam independentes.
- Evidência confirmada exige sujeito/imóvel pertinente e rastreabilidade; nome igual não confirma vínculo entre processos.
- Preservar cronologia e diferenciar fato atual na fonte, indício, histórico e ausência de informação.
- Dados reais somente em `dados/` ou `saida/`, ignorados pelo Git. Testes fictícios e sem rede.
- Não implementar mudanças de score, novas consultas online ou alterações no fluxo de contatos.
- Os módulos de score estão sendo alterados nesta cópia. Antes da execução, reler seus contratos e preservar o trabalho existente; não reverter mudanças de outra tarefa.

## Review Focus

1. Outro imóvel da mesma pessoa, matrícula coincidente em cartórios diferentes e alvo não definido: não confirmar dívida do alvo — tarefas 1–2.
2. Homônimo, credor em RJ, sociedade/grupo e terceiro citado: não atribuir a condição ao devedor errado — tarefas 1–2.
3. Pedido, texto negado e sigla RJ geográfica: não confirmar situação processual — tarefa 1.
4. Quitação/encerramento posteriores, data aproximada e fatos contraditórios: preservar histórico e exigir revisão quando necessário — tarefa 2.
5. Classe fora de cobrança, cache antigo e período parcial: não perder evidência relacionada nem declarar ausência de alertas como confirmação negativa — tarefas 3–4.

## Tarefa 1 — Evidência e extração sem efeitos comerciais

**Arquivos:** criar `src/guicredito/djen/alertas.py`, alterar `src/guicredito/djen/modelos.py`; criar `tests/djen/test_alertas.py`.

**Contratos:** `EvidenciaAlerta(tipo, etapa, processo_origem, sujeito, documento, polo, imovel_id, data_evento, data_publicacao, trecho, fonte)` imutável. Tipos: `condominio`, `recuperacao_judicial`, `falencia`. Datas do fato podem ser ausentes; nunca substituir silenciosamente pela publicação. `extrair_alertas(pub: Publicacao) -> tuple[EvidenciaAlerta, ...]` trabalha sobre texto original e normalizado, preservando o trecho original.

- [ ] Escrever testes parametrizados: dívida expressa/unidade identificada gera evidência de condomínio; endereço condominial não gera confirmação; pedido gera etapa de pedido; decisão identificada gera sua etapa; RJ geográfica e negação não geram confirmação. Fato de terceiro mantém o sujeito citado.
- [ ] Executar `pytest tests/djen/test_alertas.py -q` pelo interpretador configurado no PyCharm e observar falhas do contrato novo.
- [ ] Implementar extração contextual, sem acrescentar esses avisos ao bloco de descontos nem alterar `pontuacao.py`. Etapas previstas: dívida identificada, alegação, quitação, pedido, decisão identificada, situação expressa, encerramento e reversão. Guardar incerteza na consolidação, sem adivinhar etapas por palavra solta.
- [ ] Repetir testes até passar; commit apenas dos arquivos desta tarefa.

## Tarefa 2 — Vínculo e consolidação dos estados

**Arquivos:** `djen/alertas.py`, `djen/modelos.py`; criar `tests/djen/test_alertas_vinculos.py`.

**Contratos:** `VinculoAlertaRevisado(caso_alvo, processo_origem, sujeito_origem, sujeito_alvo, polo_alvo, imovel_id, evidencia, revisado_em)`; `AlertaCaso(tipo, estado, sujeito, polo, imovel_id, evidencias, motivo)`; `carregar_vinculos_alertas(caminho: Path) -> tuple[VinculoAlertaRevisado, ...]`; `consolidar_alertas(casos: list[Caso], evidencias: tuple[EvidenciaAlerta, ...], vinculos: tuple[VinculoAlertaRevisado, ...], referencia: date) -> list[Caso]`. Adicionar `Caso.alertas` com tupla vazia por padrão. Estados internos: `confirmado`, `conferir`, `historico`, `sem_informacao`.

- [ ] Escrever testes de mesma identidade confirmada em dois processos, homônimo sem confirmação, credor em RJ e codevedor: assertar sujeito/polo e que nenhuma outra parte recebe a condição.
- [ ] Escrever testes de dívida em imóvel diferente, matrícula + cartório diferentes, vários imóveis sem alvo definido, quitação integral posterior e pagamento parcial: somente alvo confirmado recebe dívida atual; quitação da mesma obrigação vira histórico; parcial não quita.
- [ ] Escrever testes de encerramento/reversão posteriores, fatos sem data e conflito de evidências: não decidir situação atual por publicação recente de fato antigo; conflito vira `conferir` com ambas as fontes.
- [ ] Rodar testes e observar falhas; implementar vínculo por documento consistente ou revisão documentada, validando CNJ, partes presentes nas evidências e identificação do imóvel. Arquivo inexistente ou inválido não confirma nada. Não reutilizar o vínculo específico de acordos para outros fins.
- [ ] Verificar que `consolidar_alertas` retorna os mesmos CNJs na mesma ordem, com campos de pontuação intactos; todos os testes passam. Commit da tarefa.

## Tarefa 3 — Integrar fontes, ambos os modos DJEN e cache

**Arquivos:** `src/guicredito/djen/pipeline.py`, `src/guicredito/dg_mais_de_600_mil/{pipeline,cli,estado}.py`; criar `tests/djen/test_pipeline_alertas.py` e `tests/dg_mais_de_600_mil/test_alertas_cache.py`.

**Interface de entrada:** opção `--evidencias-alertas ARQUIVO.json`, opcional e local, em ambos os modos. Schema versionado `versao: 1`, `evidencias: [...]` com os campos de `EvidenciaAlerta`, `vinculos: [...]` com os de `VinculoAlertaRevisado`. Validar tipos, datas, CNJs e campos obrigatórios antes de processar a rodada. Não aceitar estado confirmado sem evidência/vínculo suficiente. Prover exemplo fictício na documentação.

- [ ] Testar fixture com oportunidade de cobrança e publicação relacionada de classe RJ fora do filtro: confirmar alerta quando o vínculo estiver documentado; sem vínculo manter a referência a conferir; a classe RJ isolada não vira oportunidade.
- [ ] Testar modo normal e filtro de R$ 600 mil: com/sem alertas, mesma lista de CNJs, pontos, ordem e contagens de exclusão; aplicar corte financeiro como antes. Cobertura inclui período e origem das evidências.
- [ ] Testar serialização e leitura dos alertas no cache, chave dependente da versão do extrator e hash do JSON local, invalidando derivados antigos sem apagar páginas/cadernos. Mudança do JSON exige reprocessamento local, sem download automático só por invalidação.
- [ ] Executar testes e observar falhas; coletar evidências relevantes antes do descarte por classe, indexando por documento/CNJ sem produto cartesiano. Guardar apenas evidências necessárias, não texto integral de todo o diário. Consolidar após montar os casos e preservar as regras comerciais existentes.
- [ ] Executar os testes dos dois modos e cache; commit da tarefa.

## Tarefa 4 — Planilha legível e validação de ponta a ponta

**Arquivos:** `src/guicredito/djen/planilha.py`, `src/guicredito/dg_mais_de_600_mil/planilha.py`, `READING.md`, `COMANDOS_GUICREDITO.md`; criar `tests/djen/test_planilha_alertas.py`.

- [ ] Testar as três colunas ao fim da aba Casos, com os estados da spec e filtros utilizáveis. Preservar nomes/posições das colunas já consumidas pelas outras etapas. Resumir os avisos em Alertas sem alterar pontos.
- [ ] Testar a aba Evidências dos alertas: origem própria e relacionada, sujeito/polo, imóvel e datas distinguíveis, link/trecho e motivo do vínculo. Nenhum alerta confirmado pode sair sem sua evidência. Sem alerta: escrever “Sem informação nas fontes lidas”.
- [ ] Executar testes e observar falhas; implementar as saídas nos dois modos e a legenda em Como ler, incluindo ausência de exclusão/penalidade e limites de cobertura. Manter scores, classificações e dados anteriores.
- [ ] Rodar suíte completa pelo interpretador do projeto, reportando separadamente falhas de trabalhos simultâneos. Gerar workbook fictício e conferir visualmente as colunas/legendas. Não fazer consultas reais nem sobrescrever planilhas anteriores.
- [ ] Documentar execução e schema de evidências; commit da tarefa. Encerrar com exemplo de caso mantido na lista com condomínio e RJ/falência sinalizados e origem relacionada verificável.

## Critério de aceite

O mesmo caso permanece com os mesmos pontos e posição; o usuário consegue filtrar os três tipos de aviso, identificar quem/o que foi atingido, conferir a fonte e distinguir confirmação, pendência e histórico. O comportamento não depende de encontrar a palavra “condomínio” ou “RJ” isoladamente.
