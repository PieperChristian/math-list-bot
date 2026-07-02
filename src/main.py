"""Ponto de entrada do MathListBot: menu interativo e orquestracao do fluxo.

Fluxo de uma execucao:
  1. o usuario escolhe um assunto no menu do terminal;
  2. o scraper coleta exercicios da primeira fonte que funcionar (com fallback);
  3. o formatter padroniza o texto (cabecalho, numeracao, rodape);
  4. o publisher envia o texto ao dpaste.com e devolve o link;
  5. o programa imprime um resumo e registra tudo em log, alem de salvar
     capturas de tela como evidencia da execucao.

Uso:
    python main.py                 # navegador visivel (padrao)
    python main.py --headless      # navegador em segundo plano
    python main.py --assunto porcentagem --headless   # sem menu (automatizado)

O ``driver.quit()`` esta protegido por ``try/finally`` para que o navegador
nunca fique orfao, mesmo diante de uma excecao no meio do fluxo.
"""

import argparse
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

import formatter
import scraper
import sites
import publisher
from logger_config import configurar_logger

logger = configurar_logger()

# Pasta onde as capturas de tela (evidencias) sao salvas.
PASTA_SCREENSHOTS = Path(__file__).resolve().parent.parent / "screenshots"

# Opcoes do driver descobertas nos testes: 'eager' evita travar esperando o
# evento 'load' (paginas cheias de anuncios) e o timeout e a rede de seguranca.
ESTRATEGIA_CARGA = "eager"
TIMEOUT_CARGA_PAGINA = 40


def criar_driver(headless: bool) -> webdriver.Chrome:
    """Cria e configura o WebDriver do Chrome.

    Args:
        headless: se ``True``, roda o navegador sem interface grafica.

    Returns:
        Uma instancia configurada de :class:`selenium.webdriver.Chrome`.
    """
    opcoes = Options()
    if headless:
        opcoes.add_argument("--headless=new")
    opcoes.add_argument("--window-size=1400,1100")
    opcoes.add_argument("--disable-blink-features=AutomationControlled")
    opcoes.page_load_strategy = ESTRATEGIA_CARGA

    servico = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=servico, options=opcoes)
    driver.set_page_load_timeout(TIMEOUT_CARGA_PAGINA)
    logger.info("Driver criado (headless=%s).", headless)
    return driver


def capturar_tela(driver: webdriver.Chrome, etapa: str) -> Path | None:
    """Salva uma captura de tela em ``screenshots/`` como evidencia.

    Args:
        driver: WebDriver ativo.
        etapa: rotulo da etapa (ex.: ``"01_scraping"``); compoe o nome do
            arquivo junto com um carimbo de data/hora.

    Returns:
        O caminho do arquivo salvo, ou ``None`` se a captura falhar.
    """
    PASTA_SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S")
    caminho = PASTA_SCREENSHOTS / f"{etapa}_{carimbo}.png"
    try:
        driver.save_screenshot(str(caminho))
        logger.info("Captura de tela salva: %s", caminho)
        return caminho
    except WebDriverException as erro:
        logger.warning("Nao foi possivel capturar a tela: %s", erro)
        return None


def escolher_assunto() -> str | None:
    """Exibe o menu interativo e retorna a chave do assunto escolhido.

    Returns:
        A chave do assunto, ou ``None`` se o usuario optar por sair.
    """
    assuntos = sites.listar_assuntos()
    while True:
        print("\n=== MathListBot - assuntos disponiveis ===")
        for indice, assunto in enumerate(assuntos, start=1):
            print(f"  {indice}. {sites.nome_exibicao(assunto)}")
        print("  0. Sair")

        escolha = input("Escolha um assunto (numero): ").strip()
        if escolha == "0":
            return None
        if escolha.isdigit() and 1 <= int(escolha) <= len(assuntos):
            return assuntos[int(escolha) - 1]
        print("Opcao invalida. Tente novamente.")


def _imprimir_resumo(
    assunto: str,
    fontes: list[str],
    resultado: scraper.ResultadoRaspagem,
    url_paste: str,
) -> None:
    """Imprime no console o resumo de uma execucao bem-sucedida."""
    houve_fallback = bool(fontes) and resultado.url != fontes[0]

    if resultado.interrompido_por_paywall:
        motivo_fim = "coleta encerrada no paywall (Toda Materia+)"
    elif resultado.interrompido_por_limite:
        motivo_fim = "coleta encerrada no limite maximo de questoes"
    else:
        motivo_fim = "todas as questoes disponiveis foram coletadas"

    print("\n" + "=" * 64)
    print("RESUMO DA EXECUCAO")
    print("=" * 64)
    print(f"Assunto escolhido......: {sites.nome_exibicao(assunto)}")
    print(f"Fonte utilizada........: {resultado.url}")
    print(f"Fallback acionado......: {'sim' if houve_fallback else 'nao'}")
    print(f"Questoes coletadas.....: {len(resultado.questoes)}")
    print(f"Encerramento da coleta.: {motivo_fim}")
    print(f"Link publicado (dpaste): {url_paste}")
    print("=" * 64)


def executar_fluxo(assunto: str, headless: bool, max_questoes: int) -> None:
    """Executa o fluxo completo para um assunto, com evidencias e limpeza.

    O ``try/finally`` garante que o navegador seja sempre encerrado, mesmo se
    o scraper ou o publisher lancarem uma excecao nao tratada.
    """
    driver = criar_driver(headless)
    try:
        fontes = sites.obter_fontes(assunto)
        logger.info(
            "Assunto '%s' escolhido; %d fonte(s) disponivel(is).",
            assunto,
            len(fontes),
        )

        # 1) Raspagem com fallback automatico.
        resultado = scraper.coletar_exercicios(driver, fontes, max_questoes)
        if resultado is None or not resultado.questoes:
            capturar_tela(driver, "99_erro_sem_resultado")
            logger.error("Nenhuma questao coletada para o assunto '%s'.", assunto)
            print("\nNao foi possivel coletar exercicios de nenhuma fonte.")
            print("Verifique o log em logs/ para detalhes.")
            return

        # Evidencia: tela logo apos raspar com sucesso.
        capturar_tela(driver, "01_scraping")

        # 2) Formatacao (Python puro).
        texto = formatter.formatar_lista(resultado, sites.nome_exibicao(assunto))

        # 3) Publicacao no dpaste.com.
        titulo = f"Lista de Exercicios - {sites.nome_exibicao(assunto)}"
        url_paste = publisher.publicar_paste(driver, texto, titulo=titulo)

        if not url_paste:
            capturar_tela(driver, "99_erro_publicacao")
            logger.error("Publicacao no dpaste.com falhou.")
            print("\nExercicios coletados, mas a publicacao no dpaste.com falhou.")
            print("Verifique o log em logs/ para detalhes.")
            return

        # Evidencia: tela do paste publicado.
        capturar_tela(driver, "02_publicacao")

        # 4) Resumo final no console.
        _imprimir_resumo(assunto, fontes, resultado, url_paste)

    except Exception as erro:  # noqa: BLE001 - captura evidencia e re-loga
        # Evidencia do momento do erro (util para a secao "desafios enfrentados").
        capturar_tela(driver, "99_erro_excecao")
        logger.exception("Erro nao recuperavel durante a execucao: %s", erro)
        print(f"\nErro nao recuperavel: {erro}")
        print("Uma captura de tela do erro foi salva em screenshots/.")
    finally:
        # Garante que o navegador nunca fique orfao.
        try:
            driver.quit()
            logger.info("Navegador encerrado.")
        except WebDriverException:
            pass


def analisar_argumentos() -> argparse.Namespace:
    """Interpreta os argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        description="MathListBot - gera e publica listas de exercicios de "
        "matematica automaticamente."
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Executa o navegador sem interface grafica (segundo plano).",
    )
    parser.add_argument(
        "--assunto",
        default=None,
        help="Chave do assunto (pula o menu). Ex.: porcentagem, "
        "equacao_1_grau, juros_simples, trigonometria, conjuntos, "
        "probabilidade.",
    )
    parser.add_argument(
        "--max-questoes",
        type=int,
        default=scraper.MAX_QUESTOES_PADRAO,
        help=f"Maximo de questoes por execucao (padrao: "
        f"{scraper.MAX_QUESTOES_PADRAO}).",
    )
    return parser.parse_args()


def main() -> None:
    """Funcao principal: interpreta argumentos, escolhe assunto e executa."""
    args = analisar_argumentos()

    # Assunto via argumento (modo automatizado) ou via menu interativo.
    if args.assunto:
        if args.assunto not in sites.listar_assuntos():
            print(f"Assunto invalido: {args.assunto}")
            print("Disponiveis:", ", ".join(sites.listar_assuntos()))
            return
        assunto = args.assunto
    else:
        assunto = escolher_assunto()

    if assunto is None:
        print("Encerrado pelo usuario.")
        return

    executar_fluxo(assunto, headless=args.headless, max_questoes=args.max_questoes)


if __name__ == "__main__":
    main()
