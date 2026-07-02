"""Limpeza e formatacao do texto raspado (logica Python pura, sem Selenium).

Recebe o resultado cru da raspagem (:class:`scraper.ResultadoRaspagem`) e
produz um texto final padronizado, pronto para publicacao:

  * cabecalho com o nome do assunto, data/hora de geracao e fonte usada;
  * numeracao sequencial e padronizada das questoes (1, 2, 3...),
    independentemente da numeracao original da fonte;
  * alternativas indentadas de forma consistente;
  * tratamento gracioso de questoes sem alternativas (ex.: quando as opcoes
    estao em imagem no site de origem);
  * nota de rodape explicando por que a coleta terminou (paywall ou limite).

Este modulo NAO importa Selenium em tempo de execucao (so anotacoes de tipo),
o que o mantem leve e facil de testar isoladamente.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # apenas para checagem de tipos; nao roda em producao
    from scraper import Questao, ResultadoRaspagem

# Largura das linhas decorativas do cabecalho/rodape.
_LARGURA = 64
_LINHA_FORTE = "=" * _LARGURA
_LINHA_FRACA = "-" * _LARGURA

# Nota usada quando uma questao nao possui alternativas em formato texto.
_NOTA_SEM_ALTERNATIVAS = "[alternativas não disponíveis em formato texto]"


def limpar_texto(texto: str) -> str:
    """Normaliza um trecho de texto cru vindo da raspagem.

    Colapsa espacos/quebras multiplas em um unico espaco, remove espacos nas
    pontas e elimina residuos comuns da interface do site (ex.: o rotulo
    "Editar" que acompanha algumas questoes do Toda Materia).

    Args:
        texto: trecho cru.

    Returns:
        Texto limpo e normalizado.
    """
    # Colapsa qualquer sequencia de espacos em branco (inclui quebras de linha).
    texto = re.sub(r"\s+", " ", texto).strip()
    # Remove um eventual "Editar" solto no fim do enunciado.
    texto = re.sub(r"\s*Editar\s*$", "", texto).strip()
    return texto


def formatar_questao(questao: Questao, indice: int) -> str:
    """Formata UMA questao com numeracao padronizada.

    Args:
        questao: a questao crua.
        indice: numero sequencial (1-based) a exibir, padronizando a lista.

    Returns:
        Bloco de texto da questao (enunciado + alternativas ou nota).
    """
    enunciado = limpar_texto(questao.enunciado)
    linhas = [f"{indice}) {enunciado}"]

    alternativas = [limpar_texto(alt) for alt in questao.alternativas]
    alternativas = [alt for alt in alternativas if alt]

    if alternativas:
        for alt in alternativas:
            linhas.append(f"   {alt}")
    else:
        # Tratamento gracioso: questao sem alternativas em texto (ex.: opcoes
        # que estao em imagem no site de origem).
        linhas.append(f"   {_NOTA_SEM_ALTERNATIVAS}")

    return "\n".join(linhas)


def _montar_cabecalho(assunto_exibicao: str, url_fonte: str, momento: datetime) -> str:
    """Monta o cabecalho do documento formatado."""
    data_formatada = momento.strftime("%d/%m/%Y %H:%M")
    return "\n".join(
        [
            _LINHA_FORTE,
            f"LISTA DE EXERCÍCIOS — {assunto_exibicao.upper()}",
            f"Gerado em: {data_formatada}",
            f"Fonte: {url_fonte}",
            _LINHA_FORTE,
        ]
    )


def _montar_rodape(resultado: ResultadoRaspagem, total: int) -> str:
    """Monta a nota de rodape explicando o encerramento da coleta."""
    observacoes: list[str] = [f"Total de questões na lista: {total}."]

    if resultado.interrompido_por_paywall:
        observacoes.append(
            "A coleta foi encerrada no limite do conteúdo gratuito "
            "(paywall Toda Matéria+); as questões seguintes exigem assinatura."
        )
    if resultado.interrompido_por_limite:
        observacoes.append(
            "A coleta atingiu o limite máximo de questões configurado para "
            "esta execução."
        )

    observacoes.append(
        "Fórmulas matemáticas apresentadas como imagem no site de origem não "
        "são capturadas no texto."
    )

    linhas = [_LINHA_FRACA, "Observações:"]
    linhas.extend(f"- {obs}" for obs in observacoes)
    linhas.append(_LINHA_FRACA)
    return "\n".join(linhas)


def formatar_lista(
    resultado: ResultadoRaspagem,
    assunto_exibicao: str,
    momento: datetime | None = None,
) -> str:
    """Formata a lista completa de exercicios, pronta para publicacao.

    Args:
        resultado: resultado da raspagem (fonte + questoes + flags).
        assunto_exibicao: nome amigavel do assunto (ex.: "Porcentagem").
        momento: data/hora a exibir no cabecalho. Se ``None``, usa o instante
            atual (parametro existe para facilitar testes deterministicos).

    Returns:
        O documento de texto final, com cabecalho, questoes numeradas e rodape.
    """
    momento = momento or datetime.now()

    partes = [_montar_cabecalho(assunto_exibicao, resultado.url, momento), ""]

    for indice, questao in enumerate(resultado.questoes, start=1):
        partes.append(formatar_questao(questao, indice))
        partes.append("")  # linha em branco entre questoes

    partes.append(_montar_rodape(resultado, total=len(resultado.questoes)))

    return "\n".join(partes)
