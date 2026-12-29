"""Testes offline da biblioteca de prompts."""

from __future__ import annotations

from pathlib import Path

import pytest

from biblioteca import (
    adicionar_prompt,
    carregar_biblioteca,
    renderizar,
    validar_prompt,
    versoes,
)

PROMPTS = Path(__file__).resolve().parent / "prompts" / "biblioteca.json"


def test_carrega_biblioteca_do_repo() -> None:
    """A biblioteca versionada no repo é válida e tem 3 prompts."""
    biblioteca = carregar_biblioteca(PROMPTS)
    assert len(biblioteca) == 3


def test_validar_prompt_campos_obrigatorios() -> None:
    """Campo ausente levanta ValueError."""
    with pytest.raises(ValueError, match="obrigatório"):
        validar_prompt({"nome": "x", "versao": "v1"})


def test_validar_prompt_vazio() -> None:
    """Template vazio levanta ValueError."""
    with pytest.raises(ValueError, match="template"):
        validar_prompt({"nome": "x", "versao": "v1", "template": "  "})


def test_carregar_json_invalido(tmp_path: Path) -> None:
    """JSON que não é lista levanta ValueError."""
    arquivo = tmp_path / "bib.json"
    arquivo.write_text('{"nome": "x"}', encoding="utf-8")
    with pytest.raises(ValueError, match="lista"):
        carregar_biblioteca(arquivo)


def test_adicionar_prompt_e_versoes() -> None:
    """Adiciona uma versão e lista em ordem."""
    biblioteca = carregar_biblioteca(PROMPTS)
    adicionar_prompt(biblioteca, "classificacao", "v2", "Classifique: {{texto}}")
    assert versoes(biblioteca, "classificacao") == ["v1", "v2"]


def test_adicionar_prompt_duplicado() -> None:
    """Mesmo nome+versão é rejeitado."""
    biblioteca = carregar_biblioteca(PROMPTS)
    with pytest.raises(ValueError, match="duplicado"):
        adicionar_prompt(biblioteca, "classificacao", "v1", "x {{texto}}")


def test_renderizar() -> None:
    """Substitui os placeholders pelos valores."""
    prompt = {"template": "Cliente {{nome}} reclamou: {{texto}}"}
    assert renderizar(prompt, nome="Ana", texto="atraso") == "Cliente Ana reclamou: atraso"


def test_renderizar_variavel_ausente() -> None:
    """Variável não informada levanta ValueError."""
    with pytest.raises(ValueError, match="texto"):
        renderizar({"template": "Oi {{texto}}"}, nome="Ana")


def test_renderizar_sem_placeholders() -> None:
    """Template sem variáveis retorna texto inalterado."""
    assert renderizar({"template": "texto fixo"}, extra="x") == "texto fixo"
