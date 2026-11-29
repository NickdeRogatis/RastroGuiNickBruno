# Análise comparativa — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** Gerar perfis comparáveis e auditáveis dos cinco fundos usando exatamente os 50 casos do piloto.
**Architecture:** Python lê e analisa o cache; JSON conserva proveniência; builder JavaScript com Artifact Tool publica e renderiza Excel. CLI offline na subpasta solicitada.
**Tech Stack:** Python do projeto, sqlite3, pytest; Node e @oai/artifact-tool do runtime provisionado. Openpyxl somente para leitura de verificação.
**Spec:** [DESENHO.md](DESENHO.md).

## Global Constraints

Somente `fundos_npl/analise_comparativa`; banco e origem somente leitura; cinquenta pares, dez por fundo; números da causa não são dívida ou preço; seleção não representativa; referências temporais não demonstram data da compra; sem rede, scheduler ou modelo de recomendação.

## Review Focus

1. Parte nominal ou cessão hipotética confundida com aquisição: testar negativas, pedidos, outro fundo e ausência.
2. Datas de publicação confundidas com compra: testar corte temporal, data candidata e incerteza.
3. Fonte cancelada/substituída e duplicatas inflando proporções: testar heads correntes, unicidade e contagem por caso.
4. Valores brasileiros, ausências e outliers: testar parse estrito e denominador disponível; nunca somar valores da causa.
5. Relatório bonito mas sem lastro: conferir fórmulas, evidências, denominadores e neutralização de texto executável.

## Task 1: Extração e snapshot

Arquivos: `analise.py`, `tests/test_analise.py`, `__init__.py`.
Interfaces: `valor_brl(valor) -> float|None`, `extrair_sinais(texto, termos) -> list[dict]`, `analisar(base, piloto) -> dict` com metadados, casos, evidências, perfis e lacunas.

- [x] Escrever e executar testes RED para dinheiro, sinal versus hipótese e datas.
- [x] Implementar normalização, leitura SQLite por transação de leitura/snapshot e evidências atuais.
- [x] Testar entrada repetida, cancelamento, ausência, isolamento de fundos e exatamente dez casos por fundo.
- [x] Rodar testes GREEN; executar análise real e conferir amostras das extrações dos cinco fundos.

## Task 2: Planilha e CLI

Arquivos: `planilha.mjs`, `__main__.py`, `tests/test_entrega.py`.
Interfaces: CLI `python -m fundos_npl.analise_comparativa [--piloto PATH] [--base PATH] [--saida PATH]`; JSON em `saida/analise.json`, Excel `saida/perfis_fundos_piloto_50.xlsx`.

- [x] Escrever teste de entrega com dados fictícios e conferência independente das contagens/denominadores.
- [x] Gerar seis abas, fórmulas ligadas a Casos, evidências e tipos numéricos/datas corretos; publicar atomicamente.
- [x] Renderizar seis abas com Artifact Tool; reabrir XLSX e conferir indicadores, estrutura e fórmulas.

## Task 3: Aceite real e documentação

Arquivos: `README.md`, `EXECUCAO.md`; saídas reais ignoradas.

- [x] Gerar entrega real dos cinquenta casos e leitura agregada por fundo.
- [x] Revisão independente única conforme executing-plans; corrigir problemas materiais com regressões.
- [x] Executar testes locais e regressão do projeto, registrar comandos e limitações; commit somente desta subpasta.
