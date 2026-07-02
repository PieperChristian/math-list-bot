"""Publicacao do texto formatado no dpaste.com via formulario (Selenium).

O requisito da disciplina e interagir com o FORMULARIO no navegador (nao a API
REST). Por isso este modulo dirige a pagina real: preenche o ``textarea``,
seleciona a sintaxe, envia o formulario e detecta o sucesso pela mudanca da URL
para o padrao ``https://dpaste.com/<slug>``.

Resiliencia: o dpaste.com aplica um rate limit (HTTP 429) sob rajada de
acessos, que se recupera em segundos. Por isso a publicacao e tentada varias
vezes, com espera crescente (backoff) entre as tentativas.
"""

import re
import time

from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from logger_config import configurar_logger

logger = configurar_logger()

# Endereco do formulario de criacao de paste.
DPASTE_URL = "https://dpaste.com/"

# Padrao da URL de um paste ja criado (ex.: https://dpaste.com/732YZH4EQ).
PADRAO_PASTE = re.compile(r"^https://dpaste\.com/[A-Za-z0-9]+/?$")

# Tempo maximo de espera explicita por elemento/redirecionamento (segundos).
TIMEOUT_PADRAO = 25

# Politica de retentativa diante de rate limit / falhas transitorias.
MAX_TENTATIVAS = 3
ESPERA_BACKOFF = (5, 15, 30)  # segundos de espera antes de cada nova tentativa


class PublicacaoBloqueada(Exception):
    """Sinaliza que o dpaste respondeu com rate limit (HTTP 429) ou similar."""


def _pagina_esta_bloqueada(driver: WebDriver) -> bool:
    """Detecta uma pagina de rate limit / erro no lugar do formulario."""
    titulo = (driver.title or "").lower()
    fonte = driver.page_source.lower()
    indicadores = ("429", "too many requests", "rate limit", "temporarily unavailable")
    return any(ind in titulo or ind in fonte for ind in indicadores)


def _preencher_e_enviar(
    driver: WebDriver, conteudo: str, sintaxe: str, titulo: str | None
) -> str:
    """Abre o formulario, preenche, envia e devolve a URL do paste criado.

    Usa multiplos metodos de localizacao (By.ID e By.NAME), reforcando o
    requisito de variedade de seletores do projeto.

    Raises:
        PublicacaoBloqueada: se a pagina de rate limit aparecer.
        TimeoutException: se o formulario ou o redirecionamento nao ocorrerem.
    """
    logger.info("Abrindo o formulario do dpaste.com.")
    driver.get(DPASTE_URL)

    if _pagina_esta_bloqueada(driver):
        raise PublicacaoBloqueada("Rate limit ao abrir o formulario.")

    espera = WebDriverWait(driver, TIMEOUT_PADRAO)

    # Campo de conteudo (By.ID): espera explicita ate estar presente.
    campo_conteudo = espera.until(
        EC.presence_of_element_located((By.ID, "id_content"))
    )
    campo_conteudo.clear()
    campo_conteudo.send_keys(conteudo)

    # Sintaxe (By.NAME): define destaque como texto puro. Opcional e tolerante
    # a falhas -- se o elemento mudar, seguimos com o padrao da pagina.
    try:
        Select(driver.find_element(By.NAME, "syntax")).select_by_value(sintaxe)
    except (NoSuchElementException, WebDriverException):
        logger.info("Seletor de sintaxe indisponivel; usando o padrao da pagina.")

    # Titulo (By.ID): opcional.
    if titulo:
        try:
            driver.find_element(By.ID, "id_title").send_keys(titulo)
        except NoSuchElementException:
            logger.info("Campo de titulo indisponivel; publicando sem titulo.")

    # Envia o formulario (By.ID) e aguarda o redirecionamento para o paste.
    logger.info("Enviando o formulario.")
    driver.find_element(By.ID, "submit").click()

    espera.until(lambda drv: PADRAO_PASTE.match(drv.current_url) is not None)
    return driver.current_url


def publicar_paste(
    driver: WebDriver,
    conteudo: str,
    sintaxe: str = "text",
    titulo: str | None = None,
    max_tentativas: int = MAX_TENTATIVAS,
) -> str | None:
    """Publica ``conteudo`` no dpaste.com e retorna a URL do paste.

    Tenta ate ``max_tentativas`` vezes, com espera crescente (backoff) entre
    elas, para contornar o rate limit transitorio do servico.

    Args:
        driver: WebDriver ativo.
        conteudo: texto ja formatado a publicar.
        sintaxe: valor do destaque de sintaxe (``"text"`` = texto puro).
        titulo: titulo opcional do paste.
        max_tentativas: numero maximo de tentativas.

    Returns:
        A URL do paste (ex.: ``https://dpaste.com/732YZH4EQ``) ou ``None`` se
        todas as tentativas falharem.
    """
    if not conteudo.strip():
        logger.error("Conteudo vazio; nada a publicar.")
        return None

    for tentativa in range(1, max_tentativas + 1):
        logger.info("Publicacao: tentativa %d de %d.", tentativa, max_tentativas)
        try:
            url = _preencher_e_enviar(driver, conteudo, sintaxe, titulo)
        except PublicacaoBloqueada as erro:
            logger.warning("dpaste.com em rate limit: %s", erro)
        except TimeoutException:
            logger.warning(
                "Timeout ao publicar (formulario ou redirecionamento nao "
                "concluido)."
            )
        except WebDriverException as erro:
            logger.warning("Falha de navegacao ao publicar: %s", erro.msg)
        except Exception as erro:  # noqa: BLE001 - rede de seguranca final
            logger.exception("Erro inesperado ao publicar: %s", erro)
        else:
            logger.info("Paste publicado com sucesso: %s", url)
            return url

        # Backoff antes da proxima tentativa (se ainda houver).
        if tentativa < max_tentativas:
            espera_s = ESPERA_BACKOFF[min(tentativa - 1, len(ESPERA_BACKOFF) - 1)]
            logger.info("Aguardando %ds antes de nova tentativa (backoff).", espera_s)
            time.sleep(espera_s)

    logger.error("Nao foi possivel publicar apos %d tentativas.", max_tentativas)
    return None
