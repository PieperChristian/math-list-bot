"""Catalogo de assuntos de matematica e suas fontes de exercicios.

Cada assunto aponta para uma LISTA de URLs. A ordem importa: o scraper tenta
a primeira fonte e, se ela falhar (timeout, site fora do ar, estrutura
inesperada), avanca automaticamente para a proxima, ate conseguir coletar
exercicios ou esgotar as opcoes. Ter mais de uma fonte por assunto oferece
redundancia e torna a automacao mais resiliente.
"""

# Mapeia a chave interna do assunto -> lista ordenada de fontes (fallback).
ASSUNTOS: dict[str, list[str]] = {
    "porcentagem": [
        "https://www.todamateria.com.br/exercicios-de-porcentagem/",
        "https://beduka.com/blog/exercicios/exercicios-de-porcentagem/",
    ],
    "equacao_1_grau": [
        "https://www.todamateria.com.br/equacao-do-1-grau-com-uma-incognita-exercicios/",
        "https://www.todamateria.com.br/equacao-do-1-grau-exercicios/",
    ],
    "juros_simples": [
        "https://www.todamateria.com.br/exercicios-de-juros-simples/",
    ],
    "trigonometria": [
        "https://www.todamateria.com.br/exercicios-de-trigonometria/",
    ],
    "conjuntos": [
        "https://www.todamateria.com.br/exercicios-sobre-conjuntos/",
    ],
    "probabilidade": [
        "https://www.todamateria.com.br/exercicios-sobre-probabilidade/",
    ],
}

# Nomes amigaveis para exibir no menu e no cabecalho do texto formatado.
NOMES_EXIBICAO: dict[str, str] = {
    "porcentagem": "Porcentagem",
    "equacao_1_grau": "Equacao do 1o Grau",
    "juros_simples": "Juros Simples",
    "trigonometria": "Trigonometria",
    "conjuntos": "Conjuntos",
    "probabilidade": "Probabilidade",
}


def listar_assuntos() -> list[str]:
    """Retorna as chaves dos assuntos disponiveis, em ordem de definicao."""
    return list(ASSUNTOS.keys())


def obter_fontes(assunto: str) -> list[str]:
    """Retorna a lista de URLs (fontes) de um assunto.

    Args:
        assunto: chave interna do assunto (ex.: ``"porcentagem"``).

    Returns:
        Lista de URLs. Vazia se o assunto nao existir no catalogo.
    """
    return ASSUNTOS.get(assunto, [])


def nome_exibicao(assunto: str) -> str:
    """Retorna o nome amigavel de um assunto para exibicao.

    Faz um fallback razoavel (troca ``_`` por espaco e capitaliza) caso a
    chave nao tenha um nome cadastrado em :data:`NOMES_EXIBICAO`.
    """
    return NOMES_EXIBICAO.get(assunto, assunto.replace("_", " ").title())
