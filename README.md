# prompt-ab-test

![Banner](assets/banner.svg)

[![CI](https://github.com/M2-Labor/snippet_prompt-ab-test/actions/workflows/ci.yml/badge.svg)](https://github.com/M2-Labor/snippet_prompt-ab-test/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE) ![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white) ![Tests](https://img.shields.io/badge/tests-16%20passed-brightgreen)

Compara dois prompts (v1 e v2) em um conjunto de casos com resposta esperada.

**Objetivo:** medir quantitativamente se o prompt v2 (com few-shot + definição de
categorias) melhora a acurácia sobre o v1 (baseline), em vez de "achar" que melhorou.

## Pré-requisito

Chave da OpenRouter em `OPENROUTER_API_KEY` (veja `.env.example`).

## Rodar

Modo automático (cria `.venv`, instala `requirements.txt` e roda):

```bash
python run.py
```

Ou manual:

```bash
pip install -r requirements.txt
```

**Linux/macOS:**

```bash
export OPENROUTER_API_KEY="sk-or-v1-..."
python ab_test.py
```

**Windows (PowerShell):**

```powershell
$env:OPENROUTER_API_KEY="sk-or-v1-..."
python ab_test.py
```

Opcional: sobrescrever o modelo padrão:

```bash
export MODELO="nvidia/nemotron-3.5-super-vl:free"
python ab_test.py
```

**Nota:** este snippet faz `len(test_cases) × 2` chamadas à API. Com 10 casos = 20 chamadas.
Modelos gratuitos têm limite de 20 req/min — se receber `429`, aguarde 1 minuto ou use um modelo pago.

## O que prova

- Comparo prompts de forma **quantitativa** (acurácia v1 vs v2), não qualitativa
- Tenho um **conjunto de teste versionado** (`test_cases.json`) com resposta esperada
- Tenho **prompts versionados** (`prompts/v1.md`, `prompts/v2.md`) — não hardcoded
- Reuso o schema Pydantic do `llm-structured-output` (mesma validação, então a comparação é justa)
- Identifico **onde** v2 melhorou sobre v1 e **onde** piorou
- Meço latência por prompt

## Output real

```texto
Modelo:  deepseek/deepseek-v4.1-flash-1214
Casos:   10
Prompts: v1 (167 chars) vs v2 (703 chars)
Chamadas API: 20

=== Acurácia ===
v1: 9/10 (90%) em 11.31s
v2: 10/10 (100%) em 9.63s

=== Comparação por caso ===

TEXTO                                                | ESP      | V1       | V2       | Δ
------------------------------------------------------------------------------------------------
meu pedido atrasou 5 dias e ninguém responde         | urgente  | urgente  | urgente  | =
tudo certo, obrigado pelo atendimento                | normal   | normal   | normal   | =
PROMOÇÃO IMPERDÍVEL clique aqui e ganhe prêmio       | spam     | spam     | spam     | =
preciso cancelar minha assinatura hoje               | urgente  | urgente  | urgente  | =
qual o horário de funcionamento?                     | normal   | normal   | normal   | =
quero meu dinheiro de volta, produto veio quebrado   | urgente  | normal   | urgente  | ✓ melhorou
vocês têm loja física em São Paulo?                  | normal   | normal   | normal   | =
GANHE R$ 500 POR DIA TRABALHANDO DE CASA             | spam     | spam     | spam     | =
meu acesso foi bloqueado e não consigo entrar        | urgente  | urgente  | urgente  | =
bom dia, tudo bem?                                   | normal   | normal   | normal   | =

=== v2 melhorou sobre v1 em 1 caso(s) ===

- 'quero meu dinheiro de volta, produto veio quebrado' → v1: normal | v2: urgente
```

## Análise

**v2 melhorou a acurácia de 9/10 para 10/10 (+10 p.p.)** e, ao contrário do que
se poderia esperar, foi **mais rápido** (9.63s vs 11.31s) — provavelmente porque
o few-shot reduziu o reasoning necessário do modelo.

**O caso que v2 corrigiu** foi `"quero meu dinheiro de volta, produto veio quebrado"`:
v1 classificou como `normal` (não reconheceu "dinheiro de volta" como urgência),
v2 classificou como `urgente` — a definição explícita de categorias em v2
(`urgente: ... reembolso`) resolveu.

**Observação importante — o caso `"preciso cancelar minha assinatura hoje"` passou
no v1 aqui, embora tenha falhado no v1 do `llm-structured-output`** (mesmo prompt, mesmo modelo,
`temperature=0`). Isso indica **não-determinismo** do provedor: `temperature=0` reduz
mas não elimina variabilidade. Para uma comparação estatisticamente robusta seria
preciso rodar cada prompt N vezes e comparar médias — não foi o escopo deste snippet.

**v2 não piorou em nenhum caso** (`Δ = =` em 9/10, `✓ melhorou` em 1/10). O few-shot
adicionou definições explícitas de `urgente` que incluíram `reembolso`, o que explica
o ganho concentrado nesse tipo de caso.

**Limitação da conclusão:** com `n=10` e apenas 1 erro no baseline, o ganho de
+10 p.p. tem significância estatística baixa (1 caso). Para uma decisão real de
adoção de prompt, o próximo passo seria ampliar o test set para 50–100 casos e
rodar cada prompt 3× para medir variância.

## Biblioteca de prompts (proposta 30 absorvida)

`prompts/biblioteca.json` versiona prompts reutilizáveis (`classificacao`,
`resumo`, `extracao_prazo`) com placeholders `{{variavel}}`; `biblioteca.py`
valida, adiciona versões, lista versões e renderiza com erro explícito para
variável ausente (9 testes offline em `test_biblioteca.py`).

## Limitação

- Test set pequeno (10 casos) — não é estatisticamente robusto
- Só uma métrica (acurácia) — não mede precisão por classe, calibração da confiança, custo
- Um único modelo por execução — para comparar modelos, rode com `MODELO` diferentes
- Sem seed — o LLM pode não ser 100% determinístico mesmo com `temperature=0`
- Sem paralelismo — 20 chamadas sequenciais (poderia ser `asyncio`)

## Estrutura

```texto
04-prompt-ab-test/
├── ab_test.py           # runner do AB test
├── prompts/
│   ├── v1.md            # prompt baseline (mesmo do llm-structured-output)
│   └── v2.md            # prompt com few-shot + definição de categorias
├── test_cases.json      # 10 casos com resposta esperada
├── requirements.txt     # openai, pydantic
├── .env.example         # OPENROUTER_API_KEY, MODELO (opcional)
├── .gitignore           # inclui .env e .venv/
└── README.md
```
