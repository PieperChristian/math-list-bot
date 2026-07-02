# Roteiro de teste manual — MathListBot

Passo a passo para validar o funcionamento do projeto antes da entrega.
Cada teste indica **o que fazer** e **o que se espera observar**.

> Pré-requisitos: Google Chrome instalado e ambiente virtual já criado e
> ativado, com as dependências instaladas (ver seção "Instalação" do
> `README.md`). Todos os comandos são executados a partir da raiz do projeto.

---

## Preparação

```bash
# a partir da raiz do projeto
source venv/bin/activate          # (Windows: venv\Scripts\Activate.ps1)
pip install -r requirements.txt   # garante as dependências
```

Opcional: para observar apenas as evidências deste teste, limpe as pastas de
saída antes de começar (elas são recriadas automaticamente):

```bash
rm -f logs/*.log screenshots/*.png
```

---

## Teste 1 — Menu interativo com a fonte primária

**Objetivo:** validar o menu e o fluxo completo usando a fonte primária
(Toda Matéria).

1. Execute o programa **sem argumentos**:

   ```bash
   python src/main.py
   ```

2. No menu, escolha um assunto atendido pela fonte primária — por exemplo,
   **Trigonometria** (digite o número correspondente e pressione Enter).

**Resultado esperado:**

- O navegador Chrome abre (visível) e navega até a página do Toda Matéria.
- No terminal aparecem mensagens de log indicando a fonte tentada e o número de
  questões coletadas.
- O navegador em seguida abre o dpaste.com e publica a lista.
- Ao final, é impresso o bloco **RESUMO DA EXECUCAO** com:
  - `Assunto escolhido......: Trigonometria`
  - `Fonte utilizada........:` uma URL do `todamateria.com.br`
  - `Fallback acionado......: nao`
  - `Questoes coletadas.....:` um número maior que zero
  - `Link publicado (dpaste): https://dpaste.com/...`
- Abrir o link no navegador mostra a lista formatada.

---

## Teste 2 — Cenário de fallback (fonte primária falha)

**Objetivo:** validar que, se a primeira fonte falha, o programa passa
automaticamente para a próxima.

1. Abra `src/sites.py` e, **temporariamente**, adicione uma URL inválida como
   **primeira** fonte do assunto `porcentagem`, deixando as demais como estão:

   ```python
   "porcentagem": [
       "https://site-inexistente-para-teste-de-fallback.com.br/exercicios/",
       "https://www.todamateria.com.br/exercicios-de-porcentagem/",
       "https://beduka.com/blog/exercicios/exercicios-de-porcentagem/",
   ],
   ```

2. Salve o arquivo e execute (pode usar `--headless` para ir mais rápido):

   ```bash
   python src/main.py --assunto porcentagem --headless
   ```

**Resultado esperado:**

- No log aparece a tentativa da **fonte 1**, seguida de um aviso de falha
  (ex.: `Falha de navegacao...`) e da mensagem
  `Acionando fallback para a proxima fonte.`
- A **fonte 2** (Toda Matéria) é tentada e tem sucesso.
- No **RESUMO DA EXECUCAO**, o campo `Fallback acionado......: sim`.

3. **Importante:** desfaça a alteração ao terminar, restaurando `src/sites.py`
   ao conteúdo original (remova a linha da URL inválida). Se o projeto estiver
   sob Git, basta:

   ```bash
   git checkout src/sites.py
   ```

---

## Teste 3 — Execução headless (segundo plano)

**Objetivo:** validar a flag `--headless` (navegador sem interface).

1. Execute:

   ```bash
   python src/main.py --assunto juros_simples --headless
   ```

**Resultado esperado:**

- O navegador **não** abre nenhuma janela visível.
- O fluxo ocorre normalmente e o **RESUMO DA EXECUCAO** é impresso ao final,
  com um link do dpaste.com válido.
- No log, a primeira linha relevante indica `Driver criado (headless=True).`

---

## Teste 4 — Verificação das evidências (screenshots e logs)

**Objetivo:** confirmar que as evidências obrigatórias foram geradas.

1. Liste os arquivos gerados:

   ```bash
   ls -la screenshots/
   ls -la logs/
   ```

**Resultado esperado:**

- Em `screenshots/`, existem pelo menos:
  - um arquivo `01_scraping_AAAAMMDD_HHMMSS.png`;
  - um arquivo `02_publicacao_AAAAMMDD_HHMMSS.png`.
- Em `logs/`, existe pelo menos um `execucao_AAAAMMDD_HHMMSS.log`.

2. **Verifique visualmente um screenshot:** abra o arquivo
   `02_publicacao_*.png` mais recente. Ele deve mostrar a página do dpaste.com
   com a lista de exercícios publicada (cabeçalho "LISTA DE EXERCÍCIOS", as
   questões numeradas e as observações no rodapé).

3. **Verifique um log:** abra o `execucao_*.log` mais recente e confirme que ele
   registra a sequência da execução — por exemplo:

   ```
   ... | INFO | mathlistbot | Assunto 'juros_simples' escolhido; 1 fonte(s) disponivel(is).
   ... | INFO | mathlistbot | Tentando fonte 1 de 1.
   ... | INFO | mathlistbot | Sucesso: N questoes coletadas de https://www.todamateria.com.br/...
   ... | INFO | mathlistbot | Captura de tela salva: .../screenshots/01_scraping_...png
   ... | INFO | mathlistbot | Paste publicado com sucesso: https://dpaste.com/...
   ... | INFO | mathlistbot | Navegador encerrado.
   ```

---

## (Opcional) Teste 5 — Evidência de erro

**Objetivo:** ver a captura de tela gerada no momento de uma falha.

1. Ative o modo avião / desconecte a internet **após** o navegador abrir, ou
   informe um assunto com todas as fontes indisponíveis (por exemplo, repetindo
   a técnica do Teste 2, mas deixando **apenas** a URL inválida na lista).
2. Execute o programa para esse assunto.

**Resultado esperado:**

- O programa não trava nem deixa o navegador aberto.
- É gerada uma captura `99_erro_*_AAAAMMDD_HHMMSS.png` em `screenshots/`.
- O log registra o motivo da falha.
- Lembre-se de restaurar `src/sites.py` e a conexão ao final.

---

## Checklist de entrega

- [ ] Teste 1 (menu + fonte primária) executado com sucesso.
- [ ] Teste 2 (fallback) mostrou `Fallback acionado: sim` e `sites.py` foi restaurado.
- [ ] Teste 3 (headless) executado sem janela do navegador.
- [ ] Teste 4: screenshots `01_` e `02_` e um log conferidos.
- [ ] Link(s) do dpaste.com abrindo corretamente no navegador.
