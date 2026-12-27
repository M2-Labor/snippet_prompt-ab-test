"""Compara dois prompts (v1 e v2) em um conjunto de casos com resposta esperada."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Literal

from openai import APIError, OpenAI
from pydantic import BaseModel, Field, ValidationError

SCRIPT_DIR = Path(__file__).resolve().parent


class Classificacao(BaseModel):
    """Schema esperado da resposta do LLM."""

    categoria: Literal["urgente", "normal", "spam"]
    confianca: float = Field(ge=0.0, le=1.0)


def _extrair_json(texto: str) -> str:
    """Remove cercas de markdown e texto antes/depois do JSON."""
    texto = texto.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", texto)
    if match:
        texto = match.group(1).strip()
    inicio = texto.find("{")
    fim = texto.rfind("}")
    if inicio != -1 and fim != -1 and fim > inicio:
        return texto[inicio : fim + 1]
    return texto


def carregar_prompt(caminho: Path) -> str:
    """Lê o conteúdo de um arquivo de prompt."""
    return caminho.read_text(encoding="utf-8").strip()


def carregar_casos(caminho: Path) -> list[dict]:
    """Lê test_cases.json e retorna lista de dicts {texto, esperado}."""
    return json.loads(caminho.read_text(encoding="utf-8"))


def classificar(
    cliente: OpenAI, modelo: str, system_prompt: str, texto: str
) -> Classificacao:
    """Roda uma classificação e valida o JSON retornado.

    Raises:
        ValueError: Se o LLM devolver algo fora do schema.
        APIError: Em falha de rede, rate limit ou autenticação.
    """
    resposta = cliente.chat.completions.create(
        model=modelo,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": texto},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    conteudo = resposta.choices[0].message.content
    if not conteudo:
        raise ValueError("LLM retornou conteúdo vazio")
    dados = json.loads(_extrair_json(conteudo))
    return Classificacao.model_validate(dados)


def rodar_prompt(
    cliente: OpenAI, modelo: str, system_prompt: str, casos: list[dict]
) -> tuple[list[dict], float]:
    """Roda um prompt sobre todos os casos.

    Returns:
        (lista de resultados por caso, tempo total em segundos).
    """
    resultados = []
    inicio = time.perf_counter()

    for caso in casos:
        try:
            r = classificar(cliente, modelo, system_prompt, caso["texto"])
            resultados.append({
                "texto": caso["texto"],
                "esperado": caso["esperado"],
                "obtido": r.categoria,
                "confianca": r.confianca,
                "acertou": r.categoria == caso["esperado"],
                "erro": None,
            })
        except (ValueError, ValidationError) as e:
            resultados.append({
                "texto": caso["texto"],
                "esperado": caso["esperado"],
                "obtido": "ERRO",
                "confianca": 0.0,
                "acertou": False,
                "erro": str(e),
            })
        except APIError as e:
            resultados.append({
                "texto": caso["texto"],
                "esperado": caso["esperado"],
                "obtido": "API_ERR",
                "confianca": 0.0,
                "acertou": False,
                "erro": str(e),
            })

    return resultados, time.perf_counter() - inicio


def acuracia(resultados: list[dict]) -> tuple[int, int]:
    """Retorna (acertos, total)."""
    return sum(1 for r in resultados if r["acertou"]), len(resultados)


def main() -> None:
    """Orquestra: carrega prompts, roda os dois em todos os casos, compara."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        sys.exit("Defina OPENROUTER_API_KEY no ambiente (veja .env.example)")

    modelo = os.environ.get("MODELO", "deepseek/deepseek-v4.1-flash-1214")

    cliente = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    prompts_dir = SCRIPT_DIR / "prompts"
    p1 = carregar_prompt(prompts_dir / "v1.md")
    p2 = carregar_prompt(prompts_dir / "v2.md")
    casos = carregar_casos(SCRIPT_DIR / "test_cases.json")

    print(f"Modelo:  {modelo}")
    print(f"Casos:   {len(casos)}")
    print(f"Prompts: v1 ({len(p1)} chars) vs v2 ({len(p2)} chars)")
    print(f"Chamadas API: {len(casos) * 2}")
    print()

    r1, t1 = rodar_prompt(cliente, modelo, p1, casos)
    r2, t2 = rodar_prompt(cliente, modelo, p2, casos)

    a1, total = acuracia(r1)
    a2, _ = acuracia(r2)

    print("=== Acurácia ===")
    print(f"v1: {a1}/{total} ({100 * a1 / total:.0f}%) em {t1:.2f}s")
    print(f"v2: {a2}/{total} ({100 * a2 / total:.0f}%) em {t2:.2f}s")
    print()

    print("=== Comparação por caso ===")
    print(f"{'TEXTO':<52} | {'ESP':<8} | {'V1':<8} | {'V2':<8} | Δ")
    print("-" * 96)
    for c1, c2 in zip(r1, r2):
        if c2["acertou"] and not c1["acertou"]:
            delta = "✓ melhorou"
        elif c1["acertou"] and not c2["acertou"]:
            delta = "✗ piorou"
        else:
            delta = "="
        print(
            f"{c1['texto'][:52]:<52} | {c1['esperado']:<8} | "
            f"{c1['obtido']:<8} | {c2['obtido']:<8} | {delta}"
        )

    ganhos = [(c1, c2) for c1, c2 in zip(r1, r2) if c2["acertou"] and not c1["acertou"]]
    if ganhos:
        print(f"\n=== v2 melhorou sobre v1 em {len(ganhos)} caso(s) ===")
        for c1, c2 in ganhos:
            print(f"- '{c1['texto']}' → v1: {c1['obtido']} | v2: {c2['obtido']}")

    perdas = [(c1, c2) for c1, c2 in zip(r1, r2) if c1["acertou"] and not c2["acertou"]]
    if perdas:
        print(f"\n=== v2 piorou sobre v1 em {len(perdas)} caso(s) ===")
        for c1, c2 in perdas:
            print(f"- '{c1['texto']}' → v1: {c1['obtido']} | v2: {c2['obtido']}")


if __name__ == "__main__":
    main()