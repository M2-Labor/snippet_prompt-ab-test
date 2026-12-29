"""Biblioteca de prompts versionados com validação e renderização.

Absorve a proposta 30 (biblioteca de prompts IA First) no snippet de A/B test.
Cada prompt tem nome, versão e template com placeholders ``{{variavel}}``.
Stdlib only.
"""

from __future__ import annotations

import json
import re
from collections.abc import MutableSequence
from pathlib import Path
from typing import Any

_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")
_CAMPOS = ("nome", "versao", "template")


def validar_prompt(prompt: dict[str, Any]) -> None:
    """Valida estrutura mínima de um prompt.

    Args:
        prompt: Dicionário do prompt.

    Raises:
        ValueError: Se faltar campo ou se nome/versão/template forem vazios.
    """
    for campo in _CAMPOS:
        if campo not in prompt:
            raise ValueError(f"campo obrigatório ausente: {campo}")
        if not str(prompt[campo]).strip():
            raise ValueError(f"{campo} não pode ser vazio")


def carregar_biblioteca(caminho: str | Path) -> list[dict[str, Any]]:
    """Carrega e valida uma biblioteca de prompts em JSON.

    Args:
        caminho: Caminho do arquivo JSON (lista de prompts).

    Returns:
        Lista de prompts validados.

    Raises:
        ValueError: Se o JSON não for uma lista ou algum prompt for inválido.
    """
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    if not isinstance(dados, list):
        raise ValueError("biblioteca deve ser uma lista de prompts")
    for prompt in dados:
        if not isinstance(prompt, dict):
            raise ValueError("cada prompt deve ser um objeto")
        validar_prompt(prompt)
    return dados


def adicionar_prompt(
    biblioteca: MutableSequence[dict[str, Any]],
    nome: str,
    versao: str,
    template: str,
) -> dict[str, Any]:
    """Adiciona um prompt novo à biblioteca.

    Args:
        biblioteca: Lista de prompts (mutada).
        nome: Nome do prompt.
        versao: Versão do prompt.
        template: Texto com placeholders ``{{chave}}``.

    Returns:
        Prompt adicionado.

    Raises:
        ValueError: Se a dupla nome+versão já existir ou campos forem vazios.
    """
    novo = {"nome": nome, "versao": versao, "template": template}
    validar_prompt(novo)
    if any(p["nome"] == nome and p["versao"] == versao for p in biblioteca):
        raise ValueError(f"prompt duplicado: {nome}@{versao}")
    biblioteca.append(novo)
    return novo


def versoes(biblioteca: list[dict[str, Any]], nome: str) -> list[str]:
    """Lista as versões de um prompt.

    Args:
        biblioteca: Lista de prompts.
        nome: Nome procurado.

    Returns:
        Lista ordenada de versões.
    """
    return sorted(str(p["versao"]) for p in biblioteca if p["nome"] == nome)


def renderizar(prompt: dict[str, Any], **variaveis: Any) -> str:
    """Substitui ``{{variavel}}`` no template do prompt.

    Args:
        prompt: Prompt com campo ``template``.
        **variaveis: Valores das variáveis.

    Returns:
        Template renderizado.

    Raises:
        ValueError: Se faltar variável usada no template.
    """
    template = str(prompt["template"])
    usadas = set(_PLACEHOLDER.findall(template))
    faltando = sorted(usadas - set(variaveis))
    if faltando:
        raise ValueError(f"variáveis ausentes: {', '.join(faltando)}")
    return _PLACEHOLDER.sub(lambda m: str(variaveis[m.group(1)]), template)
