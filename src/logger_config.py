"""Configuracao central de logging do MathListBot.

Todas as etapas relevantes da execucao (assunto escolhido, site tentado,
sucesso ou falha, acionamento de fallback, link final) devem ser registradas
por meio do logger obtido aqui, em vez de usar ``print`` solto.

O logger escreve simultaneamente em:
  * um arquivo dentro da pasta ``logs/`` (um arquivo por execucao, nomeado
    com data e hora), util como evidencia para o relatorio; e
  * o console (stdout), para acompanhamento em tempo real.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

# Pasta de logs na raiz do projeto (../logs em relacao a este arquivo).
_PASTA_LOGS = Path(__file__).resolve().parent.parent / "logs"

# Formato compartilhado por arquivo e console.
_FORMATO = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_FORMATO_DATA = "%Y-%m-%d %H:%M:%S"


def configurar_logger(nome: str = "mathlistbot") -> logging.Logger:
    """Cria (ou reaproveita) o logger principal da aplicacao.

    Args:
        nome: nome do logger. O padrao ``mathlistbot`` e usado por todos os
            modulos para que compartilhem os mesmos handlers.

    Returns:
        Uma instancia de :class:`logging.Logger` ja configurada com um handler
        de arquivo e um handler de console.
    """
    logger = logging.getLogger(nome)

    # Evita adicionar handlers repetidos caso a funcao seja chamada mais de uma
    # vez durante a mesma execucao (o que duplicaria as mensagens).
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    # Garante que a pasta de logs exista antes de criar o arquivo.
    _PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    arquivo_log = _PASTA_LOGS / f"execucao_{carimbo}.log"

    formatador = logging.Formatter(fmt=_FORMATO, datefmt=_FORMATO_DATA)

    # Handler de arquivo: registra tudo (nivel INFO para cima).
    handler_arquivo = logging.FileHandler(arquivo_log, encoding="utf-8")
    handler_arquivo.setLevel(logging.INFO)
    handler_arquivo.setFormatter(formatador)

    # Handler de console: acompanhamento em tempo real no terminal.
    handler_console = logging.StreamHandler(sys.stdout)
    handler_console.setLevel(logging.INFO)
    handler_console.setFormatter(formatador)

    logger.addHandler(handler_arquivo)
    logger.addHandler(handler_console)

    logger.info("Logger inicializado. Arquivo de log: %s", arquivo_log)
    return logger
