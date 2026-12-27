"""Testes offline de ab_test.py — cliente OpenAI mockado."""

import json
from types import SimpleNamespace
from typing import cast

import pytest
from openai import APIError, OpenAI

import ab_test as ab


def _cliente_fake(respostas: list[str | None]) -> OpenAI:
    it = iter(respostas)

    def criar(**_kwargs):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=next(it)))],
        )

    return cast(OpenAI, SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=criar))))


def test_extrair_json() -> None:
    assert ab._extrair_json('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert ab._extrair_json('lixo {"a": 1} lixo') == '{"a": 1}'


def test_carregar_prompt_e_casos(tmp_path) -> None:
    p = tmp_path / "prompt.md"
    p.write_text("  system prompt  \n", encoding="utf-8")
    assert ab.carregar_prompt(p) == "system prompt"
    c = tmp_path / "cases.json"
    c.write_text(json.dumps([{"texto": "oi", "esperado": "normal"}]), encoding="utf-8")
    assert ab.carregar_casos(c) == [{"texto": "oi", "esperado": "normal"}]


def test_prompts_e_casos_reais_existem() -> None:
    p1 = ab.carregar_prompt(ab.SCRIPT_DIR / "prompts" / "v1.md")
    p2 = ab.carregar_prompt(ab.SCRIPT_DIR / "prompts" / "v2.md")
    casos = ab.carregar_casos(ab.SCRIPT_DIR / "test_cases.json")
    assert p1 and p2 and len(casos) >= 5
    assert all({"texto", "esperado"} <= set(c) for c in casos)


def test_classificar_ok() -> None:
    cls = ab.classificar(
        _cliente_fake(['{"categoria": "spam", "confianca": 0.8}']), "m", "sys", "texto"
    )
    assert cls.categoria == "spam"


def test_rodar_prompt_conta_acertos_e_erros() -> None:
    casos = [
        {"texto": "a", "esperado": "urgente"},
        {"texto": "b", "esperado": "normal"},
        {"texto": "c", "esperado": "spam"},
    ]
    cliente = _cliente_fake([
        '{"categoria": "urgente", "confianca": 0.9}',  # acerta
        '{"categoria": "spam", "confianca": 0.5}',  # erra
        "resposta invalida",  # ERRO
    ])
    resultados, duracao = ab.rodar_prompt(cliente, "m", "sys", casos)
    assert duracao >= 0
    assert [r["obtido"] for r in resultados] == ["urgente", "spam", "ERRO"]
    assert [r["acertou"] for r in resultados] == [True, False, False]
    assert resultados[2]["erro"]
    assert ab.acuracia(resultados) == (1, 3)


def test_rodar_prompt_api_error() -> None:
    def criar(**_kwargs):
        # request mínima: APIError só consulta request.headers
        raise APIError("boom", SimpleNamespace(headers={}), body=None)  # type: ignore[arg-type]

    cliente = cast(OpenAI, SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=criar))))
    resultados, _ = ab.rodar_prompt(cliente, "m", "sys", [{"texto": "a", "esperado": "normal"}])
    assert resultados[0]["obtido"] == "API_ERR"
    assert resultados[0]["acertou"] is False


def test_classificacao_invalida() -> None:
    with pytest.raises(Exception):
        ab.classificar(_cliente_fake(['{"categoria": "x", "confianca": 2}']), "m", "sys", "t")
        # schema inválido deve levantar ValidationError/ValueError
