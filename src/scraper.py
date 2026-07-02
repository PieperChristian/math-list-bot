"""Raspagem de exercicios com esperas explicitas, fallback e travas de seguranca.

Responsabilidades deste modulo:
  * abrir cada fonte de um assunto na ordem definida em :mod:`sites`,
    avancando para a proxima se a atual falhar (fallback);
  * usar esperas explicitas (``WebDriverWait`` + ``expected_conditions``) para
    lidar com carregamento assincrono;
  * tratar excecoes (timeout, elemento ausente, site fora do ar) sem quebrar;
  * detectar o paywall do "Toda Materia+" pelo TEXTO visivel e interromper a
    coleta naquele ponto (nao e erro, e o fim do conteudo gratuito);
  * respeitar um limite maximo de questoes por execucao (trava independente);
  * ignorar formulas matematicas que vem como imagem base64 (a extracao por
    texto visivel ja nao as inclui).

O modulo NAO formata o texto final: ele devolve uma lista de questoes cruas
(dataclass :class:`Questao`), e o :mod:`formatter` cuida da apresentacao.
"""

from dataclasses import dataclass, field
from urllib.parse import urlparse

from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from logger_config import configurar_logger

logger = configurar_logger()

# Limite maximo de questoes coletadas por execucao. Trava de seguranca
# INDEPENDENTE da deteccao de paywall: mesmo que o paywall nao seja
# reconhecido, a coleta nunca processa mais do que este numero de questoes.
MAX_QUESTOES_PADRAO = 15

# Tempo maximo (segundos) que a espera explicita aguarda um elemento aparecer.
TIMEOUT_PADRAO = 20

# Marcadores de texto que indicam o paywall do "Toda Materia+". A comparacao e
# feita em minusculas (case-insensitive).
MARCADORES_PAYWALL = (
    "exclusivo para assinantes",
    "toda materia+",
    "toda matéria+",
    "toda materia plus",
    "toda matéria plus",
    "desbloqueie",
)

# XPath dos cabecalhos de questao. Cobre as duas formas usadas pelo Toda
# Materia: "Questao N" e "Exercicio N". Exclui h2 de secao como "Questoes nivel
# facil" (que nao contem "o " seguido de numero); o filtro final de digito fica
# em _e_cabecalho_questao.
XPATH_QUESTAO = (
    "//h2[(starts-with(normalize-space(.), 'Quest')"
    " or starts-with(normalize-space(.), 'Exerc'))"
    " and contains(normalize-space(.), 'o ')]"
)

# Trechos de classe que marcam o FIM das questoes no container: apos eles vem
# rodape, biografia do autor, citacao e blocos de conteudo relacionado.
MARCADORES_FIM = (
    "author-article",
    "cite-wrapper",
    "related",
    "feedback-wrapper",
    "newsletter",
    "tags-wrapper",
)

# Trechos que identificam paragrafos promocionais/cross-links injetados no meio
# do artigo (ex.: "Veja tambem: ...", "Para mais questoes, veja tambem: ...") e
# que NAO fazem parte do enunciado. Esses paragrafos sao sempre elementos
# separados e curtos; um enunciado de matematica nao contem essas expressoes.
MARCADORES_PARAGRAFO_PROMOCIONAL = ("veja tamb", "leia tamb", "saiba mais")


@dataclass
class Questao:
    """Uma questao crua raspada de uma fonte, antes da formatacao.

    Attributes:
        numero: numero da questao conforme a fonte (ex.: 1, 2, 3...).
        enunciado: texto do enunciado (sem as alternativas).
        alternativas: lista de alternativas, ja como texto (ex.: "a) 12,5%").
    """

    numero: int
    enunciado: str
    alternativas: list[str] = field(default_factory=list)


@dataclass
class ResultadoRaspagem:
    """Resultado da raspagem de UMA fonte bem-sucedida.

    Attributes:
        url: URL da fonte de onde as questoes vieram.
        questoes: questoes coletadas com sucesso.
        interrompido_por_paywall: True se a coleta parou por causa do paywall.
        interrompido_por_limite: True se parou por atingir ``max_questoes``.
    """

    url: str
    questoes: list[Questao]
    interrompido_por_paywall: bool = False
    interrompido_por_limite: bool = False


def _texto_contem_paywall(texto: str) -> bool:
    """Indica se um trecho de texto contem algum marcador de paywall."""
    texto_normalizado = texto.lower()
    return any(marcador in texto_normalizado for marcador in MARCADORES_PAYWALL)


def _identificar_parser(url: str) -> str:
    """Escolhe a estrategia de parsing a partir do dominio da URL.

    Returns:
        ``"todamateria"``, ``"beduka"`` ou ``"generico"``.
    """
    dominio = urlparse(url).netloc.lower()
    if "todamateria" in dominio:
        return "todamateria"
    if "beduka" in dominio:
        return "beduka"
    return "generico"


def _raspar_todamateria(
    driver: WebDriver, url: str, max_questoes: int
) -> ResultadoRaspagem:
    """Raspa uma pagina de exercicios do Toda Materia.

    Estrategia robusta a conteudo fora das questoes:
      * espera o corpo do artigo (CSS: ``.article-body``);
      * localiza o container real das questoes como o elemento-PAI do primeiro
        cabecalho ``<h2>Questao N</h2>``. A classe ``.article-body`` engloba
        quase a pagina inteira (ate o cabecalho do site) e NAO serve de
        fronteira; ja o pai do primeiro ``<h2>`` e o bloco que agrupa as
        questoes;
      * percorre os FILHOS DIRETOS desse container, em ordem, como uma maquina
        de estados: cada ``<h2>Questao N</h2>`` inicia uma questao; os ``<p>`` e
        ``div.multiple-choice-wrapper`` seguintes compoem seu conteudo; a coleta
        para ao encontrar um marcador de fim (paywall/questao premium, ou blocos
        de rodape como autor, citacao e "Veja tambem").

    Assim, nenhum texto fora das questoes (rodape, biografia do autor, secao
    "Veja tambem", etc.) entra no enunciado -- inclusive na ultima questao, que
    era o ponto fragil da versao anterior. A coleta para no PRIMEIRO limite
    atingido: paywall, fim do conteudo ou ``max_questoes``.
    """
    espera = WebDriverWait(driver, TIMEOUT_PADRAO)

    # Espera explicita: o corpo do artigo precisa estar presente no DOM.
    # Observacao: a classe 'article-body' NAO esta numa <div> nesta pagina.
    espera.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".article-body")))

    # Primeiro cabecalho de questao (XPath) e o container real (seu elemento-pai).
    primeiro = espera.until(
        EC.presence_of_element_located((By.XPATH, XPATH_QUESTAO))
    )
    container = primeiro.find_element(By.XPATH, "..")
    filhos = container.find_elements(By.XPATH, "./*")
    logger.info(
        "Toda Materia: %d elementos no container das questoes.", len(filhos)
    )

    questoes: list[Questao] = []
    atual: Questao | None = None
    interrompido_paywall = False
    interrompido_limite = False

    for elemento in filhos:
        tag = elemento.tag_name.lower()
        classe = elemento.get_attribute("class") or ""

        # Fim do conteudo gratuito: banner de paywall ou questao premium.
        if _e_marcador_paywall(elemento, classe):
            interrompido_paywall = True
            logger.info(
                "Paywall (Toda Materia+) detectado. Encerrando com %d "
                "questoes gratuitas coletadas.",
                len([q for q in questoes if q.enunciado]),
            )
            break

        # Fim das questoes: blocos de rodape (autor, citacao, relacionados...).
        if _e_marcador_fim(tag, classe, elemento):
            break

        if tag == "h2":
            titulo = elemento.text.strip()
            if _e_cabecalho_questao(titulo):
                # Trava de seguranca: nunca ultrapassa o maximo de questoes.
                if len(questoes) >= max_questoes:
                    interrompido_limite = True
                    logger.info(
                        "Limite de %d questoes atingido; interrompendo a "
                        "coleta.",
                        max_questoes,
                    )
                    break
                atual = Questao(
                    numero=_numero_da_questao(titulo, fallback=len(questoes) + 1),
                    enunciado="",
                    alternativas=[],
                )
                questoes.append(atual)
            else:
                # h2 de secao (ex.: "Questoes nivel medio") encerra a questao
                # corrente sem iniciar outra.
                atual = None
            continue

        if atual is None:
            continue  # conteudo antes da 1a questao ou entre secoes

        if tag == "div" and "multiple-choice-wrapper" in classe:
            # Questao de multipla escolha: enunciado (./p) + alternativas.
            enunciado = _texto_enunciado(elemento)
            if enunciado:
                atual.enunciado = (atual.enunciado + " " + enunciado).strip()
            atual.alternativas.extend(
                opcao.text.strip()
                for opcao in elemento.find_elements(
                    By.CSS_SELECTOR, "div[data-mc-option] p"
                )
                if opcao.text.strip()
            )
        elif tag == "p":
            # Paragrafo de enunciado. Respostas ficam em blocos ocultos (texto
            # vazio, ignorados) e formulas em imagem base64 nao entram no texto.
            # Links promocionais inline ("Veja tambem: ...") sao descartados.
            texto = elemento.text.strip()
            if texto and not _e_paragrafo_promocional(texto):
                atual.enunciado = (atual.enunciado + " " + texto).strip()
        # Demais elementos (respostas ocultas, anuncios, scripts) sao ignorados.

    # Descarta eventuais questoes sem enunciado (seguranca).
    questoes = [q for q in questoes if q.enunciado]

    return ResultadoRaspagem(
        url=url,
        questoes=questoes,
        interrompido_por_paywall=interrompido_paywall,
        interrompido_por_limite=interrompido_limite,
    )


def _e_cabecalho_questao(titulo: str) -> bool:
    """Diz se um ``<h2>`` e um cabecalho de questao ("Questao N" ou "Exercicio N")."""
    texto = titulo.strip().lower()
    return texto.startswith(("quest", "exerc")) and any(c.isdigit() for c in titulo)


def _e_marcador_paywall(elemento, classe: str) -> bool:
    """Diz se um elemento marca o inicio do conteudo pago (Toda Materia+).

    Combina tres criterios, do mais especifico ao mais generico:
      * classe do banner de paywall (``tmplus-banner-exercise``);
      * atributo ``data-premium="true"`` (questao bloqueada);
      * texto visivel com os marcadores de paywall (backup).
    """
    if "tmplus-banner-exercise" in classe:
        return True
    if elemento.get_attribute("data-premium") == "true":
        return True
    return _texto_contem_paywall(elemento.text or "")


def _e_paragrafo_promocional(texto: str) -> bool:
    """Diz se um paragrafo e um link promocional/cross-link (nao e enunciado)."""
    texto_normalizado = texto.lower()
    return any(m in texto_normalizado for m in MARCADORES_PARAGRAFO_PROMOCIONAL)


def _e_marcador_fim(tag: str, classe: str, elemento) -> bool:
    """Diz se um elemento marca o fim das questoes (inicio do rodape/relacionados)."""
    if tag == "div" and any(marca in classe for marca in MARCADORES_FIM):
        return True
    # Bloco "Pratique mais em ..." que antecede os links relacionados.
    if tag == "p" and (elemento.text or "").strip().lower().startswith("pratique mais"):
        return True
    return False


def _texto_enunciado(wrapper) -> str:
    """Junta os <p> do enunciado (os que nao sao alternativas)."""
    partes: list[str] = []
    for p in wrapper.find_elements(By.XPATH, "./p"):
        texto = p.text.strip()
        if texto:
            partes.append(texto)
    return " ".join(partes)


def _numero_da_questao(titulo: str, fallback: int) -> int:
    """Extrai o numero de um titulo como 'Questao 3'; usa fallback se falhar."""
    for token in titulo.replace("Questão", "Questao").split():
        if token.isdigit():
            return int(token)
    return fallback


def _raspar_beduka(
    driver: WebDriver, url: str, max_questoes: int
) -> ResultadoRaspagem:
    """Raspa uma pagina de exercicios do Beduka (estrutura baseada em <p>).

    O Beduka nao envolve cada questao em um container proprio: os enunciados e
    alternativas sao paragrafos soltos dentro de ``div.post-body``. Por isso a
    estrategia de localizacao aqui e diferente (By.CLASS_NAME + varredura de
    paragrafos), o que reforca o uso de multiplos metodos de localizacao no
    projeto. Serve como fonte de FALLBACK do assunto 'porcentagem'.
    """
    espera = WebDriverWait(driver, TIMEOUT_PADRAO)
    # O corpo do artigo do Beduka fica na classe 'entry' (nao 'post-body', que
    # e apenas um wrapper sem paragrafos). Usar By.CLASS_NAME reforca o uso de
    # multiplos metodos de localizacao no projeto.
    corpo = espera.until(EC.presence_of_element_located((By.CLASS_NAME, "entry")))

    paragrafos = corpo.find_elements(By.TAG_NAME, "p")
    logger.info("Beduka: %d paragrafos no corpo do post.", len(paragrafos))

    questoes: list[Questao] = []
    atual: Questao | None = None
    interrompido_limite = False

    for p in paragrafos:
        texto = p.text.strip()
        if not texto:
            continue

        # Marcador de nova questao: paragrafos como "1a questao ... (banca)".
        if "quest" in texto.lower() and any(c.isdigit() for c in texto[:6]):
            if len(questoes) >= max_questoes:
                interrompido_limite = True
                logger.info(
                    "Limite de %d questoes atingido (Beduka); interrompendo.",
                    max_questoes,
                )
                break
            numero = _numero_da_questao(texto, fallback=len(questoes) + 1)
            atual = Questao(numero=numero, enunciado="", alternativas=[])
            questoes.append(atual)
            continue

        if atual is None:
            continue

        # Alternativa (comeca com "a)", "b)"...) ou parte do enunciado.
        if len(texto) >= 2 and texto[0].lower() in "abcde" and texto[1] in ")-.":
            atual.alternativas.append(texto)
        else:
            atual.enunciado = (atual.enunciado + " " + texto).strip()

    # Remove eventuais questoes sem enunciado (falsos positivos do marcador).
    questoes = [q for q in questoes if q.enunciado]

    return ResultadoRaspagem(
        url=url, questoes=questoes, interrompido_por_limite=interrompido_limite
    )


def raspar_fonte(
    driver: WebDriver, url: str, max_questoes: int = MAX_QUESTOES_PADRAO
) -> ResultadoRaspagem:
    """Raspa UMA fonte, escolhendo o parser adequado pelo dominio.

    Args:
        driver: instancia ativa do Selenium WebDriver.
        url: URL da fonte a raspar.
        max_questoes: trava de seguranca (maximo de questoes por execucao).

    Returns:
        Um :class:`ResultadoRaspagem` com as questoes coletadas.

    Raises:
        Repassa excecoes do Selenium (tratadas por quem chama, em
        :func:`coletar_exercicios`).
    """
    parser = _identificar_parser(url)
    logger.info("Abrindo fonte (%s): %s", parser, url)
    driver.get(url)

    if parser == "beduka":
        return _raspar_beduka(driver, url, max_questoes)
    # 'todamateria' e 'generico' usam o parser do Toda Materia como padrao,
    # pois a maioria das fontes catalogadas segue esse CMS.
    return _raspar_todamateria(driver, url, max_questoes)


def coletar_exercicios(
    driver: WebDriver,
    fontes: list[str],
    max_questoes: int = MAX_QUESTOES_PADRAO,
) -> ResultadoRaspagem | None:
    """Tenta as fontes na ordem dada, com FALLBACK automatico.

    Percorre a lista de URLs; para cada uma, tenta raspar. Se ocorrer timeout,
    elemento ausente, site fora do ar ou nenhuma questao for coletada, registra
    o problema no log e passa para a proxima fonte. Retorna o primeiro
    resultado com ao menos uma questao.

    Args:
        driver: WebDriver ativo.
        fontes: lista ordenada de URLs (a ordem define a prioridade/fallback).
        max_questoes: trava de seguranca repassada ao parser.

    Returns:
        O :class:`ResultadoRaspagem` da primeira fonte bem-sucedida, ou
        ``None`` se todas as fontes falharem.
    """
    if not fontes:
        logger.error("Nenhuma fonte cadastrada para este assunto.")
        return None

    for posicao, url in enumerate(fontes, start=1):
        logger.info("Tentando fonte %d de %d.", posicao, len(fontes))
        try:
            resultado = raspar_fonte(driver, url, max_questoes)
        except TimeoutException:
            logger.warning("Timeout ao carregar/ler a fonte: %s", url)
        except NoSuchElementException:
            logger.warning("Estrutura inesperada (elemento ausente) em: %s", url)
        except WebDriverException as erro:
            # Cobre site fora do ar, DNS, conexao recusada, etc.
            logger.warning("Falha de navegacao em %s: %s", url, erro.msg)
        except Exception as erro:  # noqa: BLE001 - rede de seguranca final
            logger.exception("Erro inesperado ao raspar %s: %s", url, erro)
        else:
            if resultado.questoes:
                logger.info(
                    "Sucesso: %d questoes coletadas de %s%s.",
                    len(resultado.questoes),
                    url,
                    " (parou no paywall)" if resultado.interrompido_por_paywall else "",
                )
                return resultado
            logger.warning("Fonte respondeu, mas nenhuma questao foi coletada: %s", url)

        if posicao < len(fontes):
            logger.info("Acionando fallback para a proxima fonte.")

    logger.error("Todas as %d fontes falharam para este assunto.", len(fontes))
    return None
