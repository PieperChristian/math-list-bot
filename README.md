# MathListBot

Automação web em Python + Selenium que monta listas de exercícios de
matemática sobre um assunto escolhido e as publica automaticamente em uma
página na internet.

O usuário escolhe um assunto num menu de terminal; o programa raspa exercícios
de sites educacionais, padroniza o texto (cabeçalho, numeração e espaçamento
consistentes) e publica o resultado em [dpaste.com](https://dpaste.com/),
imprimindo o link final e salvando logs e capturas de tela da execução.

## Motivação

Montar listas de exercícios de um assunto específico é uma tarefa manual e
repetitiva no dia a dia de quem dá aula de matemática: é preciso procurar
questões em vários sites, copiar, colar e reformatar tudo à mão. O MathListBot
automatiza esse processo de ponta a ponta, transformando minutos de trabalho
repetitivo em uma única escolha de menu.

## Pré-requisitos

- **Python 3.13.5** (ou versão compatível da série 3.13).
- **Google Chrome** instalado no computador.
- **Não é necessário** baixar o ChromeDriver manualmente: ele é gerenciado
  automaticamente pela biblioteca `webdriver-manager`, que faz o download da
  versão correta na primeira execução.
- Conexão com a internet.

## Instalação

No terminal, a partir da pasta do projeto:

```bash
# 1. Criar um ambiente virtual
python3 -m venv venv

# 2. Ativar o ambiente virtual
#    macOS / Linux:
source venv/bin/activate
#    Windows (PowerShell):
venv\Scripts\Activate.ps1

# 3. Instalar as dependências
pip install -r requirements.txt
```

As dependências são apenas `selenium` e `webdriver-manager`
(ver `requirements.txt`).

## Como usar

Todos os comandos abaixo são executados a partir da raiz do projeto, com o
ambiente virtual ativado.

### Modo interativo (menu)

```bash
python src/main.py
```

O programa exibe o menu de assuntos e aguarda a escolha:

```
=== MathListBot - assuntos disponiveis ===
  1. Porcentagem
  2. Equacao do 1o Grau
  3. Juros Simples
  4. Trigonometria
  5. Conjuntos
  6. Probabilidade
  0. Sair
Escolha um assunto (numero):
```

### Modo direto (sem menu)

Escolha o assunto direto pela linha de comando com `--assunto`:

```bash
python src/main.py --assunto porcentagem
```

Limite o número máximo de questões coletadas com `--max-questoes`:

```bash
python src/main.py --assunto juros_simples --max-questoes 10
```

### Navegador em segundo plano (headless)

Adicione `--headless` para rodar sem abrir a janela do navegador (útil em
servidores ou para execução mais rápida). A flag pode ser combinada com os
demais argumentos:

```bash
python src/main.py --headless
python src/main.py --assunto trigonometria --headless
python src/main.py --assunto probabilidade --max-questoes 8 --headless
```

Por padrão (sem `--headless`) o navegador abre **visível**, para acompanhar a
automação acontecendo na tela.

### Exemplo de saída

Ao final de uma execução bem-sucedida, o programa imprime um resumo:

```
================================================================
RESUMO DA EXECUCAO
================================================================
Assunto escolhido......: Porcentagem
Fonte utilizada........: https://www.todamateria.com.br/exercicios-de-porcentagem/
Fallback acionado......: nao
Questoes coletadas.....: 13
Encerramento da coleta.: coleta encerrada no paywall (Toda Materia+)
Link publicado (dpaste): https://dpaste.com/8DASQ2MZV
================================================================
```

## Assuntos disponíveis e fontes

O catálogo de assuntos e fontes fica em `src/sites.py`. Cada assunto aponta
para uma lista **ordenada** de fontes: a primeira é tentada primeiro e, se
falhar, o programa passa automaticamente para a próxima (fallback).

| Assunto (chave)    | Fontes (em ordem de prioridade)                                                 |
|--------------------|---------------------------------------------------------------------------------|
| `porcentagem`      | Toda Matéria — Exercícios de porcentagem; Beduka — Exercícios de porcentagem     |
| `equacao_1_grau`   | Toda Matéria — Equação do 1º grau com uma incógnita; Toda Matéria — Equação do 1º grau |
| `juros_simples`    | Toda Matéria — Exercícios de juros simples                                       |
| `trigonometria`    | Toda Matéria — Exercícios de trigonometria                                       |
| `conjuntos`        | Toda Matéria — Exercícios sobre conjuntos                                        |
| `probabilidade`    | Toda Matéria — Exercícios sobre probabilidade                                    |

Os assuntos `porcentagem` e `equacao_1_grau` têm uma segunda fonte de fallback,
úteis para demonstrar o mecanismo de redundância entre fontes.

## Estrutura de pastas

```
math-list-bot/
├── README.md              # este arquivo
├── ROTEIRO_DE_TESTE.md    # passo a passo de validação manual
├── requirements.txt       # dependências do projeto
├── .gitignore
├── src/
│   ├── main.py            # menu interativo e orquestração do fluxo
│   ├── sites.py           # catálogo de assuntos e fontes
│   ├── scraper.py         # raspagem com fallback, esperas e paywall
│   ├── formatter.py       # limpeza e formatação do texto (Python puro)
│   ├── publisher.py       # publicação no dpaste.com via formulário
│   └── logger_config.py   # configuração de logging (arquivo + console)
├── logs/                  # logs de execução (gerados automaticamente)
└── screenshots/           # capturas de tela de evidência (geradas automaticamente)
```

## Como funciona (visão geral do fluxo)

1. **Escolha do assunto** — menu interativo ou argumento `--assunto`.
2. **Raspagem com fallback** (`scraper.py`) — abre a primeira fonte; em caso de
   timeout, site fora do ar ou estrutura inesperada, registra no log e tenta a
   próxima fonte. Usa esperas explícitas (`WebDriverWait`) e múltiplos métodos
   de localização de elementos (ID, name, XPath, CSS).
3. **Formatação** (`formatter.py`) — lógica Python pura: cabeçalho com assunto e
   data, numeração sequencial padronizada, alternativas indentadas e rodapé com
   observações sobre a coleta.
4. **Publicação** (`publisher.py`) — preenche e envia o formulário do
   dpaste.com pelo navegador e captura a URL do paste gerado.
5. **Evidências** — a cada execução são salvos automaticamente um arquivo de log
   em `logs/` e capturas de tela em `screenshots/`.

## Evidências geradas automaticamente

- **Logs:** um arquivo por execução em `logs/execucao_AAAAMMDD_HHMMSS.log`,
  registrando cada etapa (assunto escolhido, fonte tentada, sucesso/falha,
  fallback, paywall/limite e link final).
- **Capturas de tela** em `screenshots/`, nomeadas com etapa e horário:
  - `01_scraping_AAAAMMDD_HHMMSS.png` — logo após raspar com sucesso;
  - `02_publicacao_AAAAMMDD_HHMMSS.png` — a página do paste publicado;
  - `99_erro_*_AAAAMMDD_HHMMSS.png` — capturada no momento de uma falha, útil
    como evidência de "desafios enfrentados".

## Limitações conhecidas

- **Paywall do Toda Matéria:** a partir de um certo número de questões, o site
  bloqueia o conteúdo com o aviso "Conteúdo exclusivo para assinantes Toda
  Matéria+". O programa detecta esse bloqueio pelo texto e encerra a coleta no
  ponto do conteúdo gratuito. O número de questões gratuitas **varia por página**
  (nos assuntos disponíveis, algo entre **6 e 13 questões**). Isso é tratado como
  fim normal da coleta, não como erro.
- **Fórmulas matemáticas em imagem:** no site de origem, muitas fórmulas são
  publicadas como imagem (não como texto). Elas **não são extraídas** e,
  portanto, não aparecem no texto final. O rodapé da lista sinaliza essa
  limitação.
- **Alternativas ausentes em algumas questões:** questões dissertativas (sem
  alternativas) e, no caso do Beduka, questões cujas alternativas estão em
  imagem são apresentadas apenas com o enunciado, acompanhadas da nota
  `[alternativas não disponíveis em formato texto]`.
- **Rate limit do dpaste.com (HTTP 429):** sob uso intenso (muitas publicações
  em sequência), o dpaste.com pode responder com "429 Too Many Requests". O
  bloqueio é transitório e se recupera em segundos; para contorná-lo, o
  `publisher.py` tenta publicar até 3 vezes, com espera crescente entre as
  tentativas.

## Requisitos técnicos atendidos

- Interação com **duas ou mais páginas web** (sites de exercícios e dpaste.com).
- **Múltiplos métodos de localização** de elementos: ID, name, XPath e CSS.
- **Esperas explícitas** (`WebDriverWait` + `expected_conditions`) e configuração
  de tempo de carregamento (`page_load_strategy` e `set_page_load_timeout`).
- **Tratamento de exceções** para timeouts, elementos ausentes e sites fora do
  ar, com fallback entre fontes.
- **Código modular**, separado por responsabilidade em arquivos distintos.
- **Documentação** com docstrings, comentários e este README.
