# Ciclo de Vida de uma Consulta: Do Índice ao Ranqueamento BM25

Este documento detalha o passo a passo de como uma consulta ("query") de busca é processada no sistema Sports Odds Crawler. Explicaremos a transição entre a fase de indexação e a de busca, o papel central do Redis e o funcionamento do algoritmo de ranqueamento BM25.

---

## 1. O Ponto de Partida: A Herança da Indexação

Antes de uma busca ocorrer, a fase anterior (Indexação) processou milhares de páginas web e armazenou um **Índice Invertido** no **Redis**. O `searcher` não lê arquivos em disco nem acessa o banco de dados original (MongoDB); ele consome exclusivamente as seguintes estruturas preparadas no Redis:

*   **Posting Lists (`idx:term:{stem}`)**: Sets (conjuntos) no Redis que contêm os IDs de todos os "chunks" (trechos de documentos) onde um determinado radical (stem) aparece.
*   **Metadados do Chunk (`chunk:{chunk_id}`)**: Hashes no Redis contendo as informações de um chunk específico: sua URL original, idioma detectado, texto original (`raw`) para exibição e a lista de stems (`stems`) para cálculo de frequência.
*   **Contadores Globais (`idx:total_chunks` e `idx:chunk_size`)**: Variáveis globais necessárias para os cálculos matemáticos do BM25 (total de documentos no corpus e o tamanho médio de um chunk, respectivamente).

---

## 2. Passo 1: O Recebimento da Consulta

O ciclo de vida começa quando o usuário insere uma busca através de uma das três interfaces disponíveis:
1.  **Interface Web**: O usuário digita no navegador e um endpoint REST (`/search` via `aiohttp`) recebe a string.
2.  **REPL (Terminal Interativo)**: Uma sessão contínua de terminal aguarda inputs do usuário.
3.  **CLI**: Execução de comando único direto no shell (ex: `uv run search "basketball odds"`).

A consulta chega ao sistema como uma string bruta, além de dois parâmetros de configuração: a quantidade máxima de resultados desejados (`k`, ex: 10) e o modo de busca (`AND` ou `OR`).

---

## 3. Passo 2: Processamento de Linguagem Natural (NLP)

Assim como os documentos originais foram processados para entrar no índice, a consulta do usuário precisa passar pelas mesmas transformações para que os termos "combinem".

1.  **Detecção de Idioma**: O módulo avalia a consulta para descobrir se está em português (`pt`) ou inglês (`en`), definindo qual conjunto de regras linguísticas usar.
2.  **Tokenização**: A frase é dividida em palavras individuais, removendo pontuações e ignorando números isolados (com exceção de termos cruciais do domínio, como "handicap" ou "odds", que são mantidos intactos).
3.  **Remoção de Stopwords**: Palavras muito comuns sem valor semântico (como "de", "o", "and", "the") são descartadas.
4.  **Stemming**: As palavras restantes são reduzidas ao seu radical morfológico. "Apostadores" e "Apostou" viram `apost`; "Basketball" vira `basketbal`.

**Resultado desta etapa**: Uma frase como *"melhores odds de basketball"* se torna uma lista de stems: `['melhor', 'odd', 'basketbal']`.

---

## 4. Passo 3: Recuperação de Candidatos no Redis (Retrieval)

Agora o sistema precisa encontrar quais chunks contêm esses termos. As palavras são convertidas em chaves do Redis (ex: `idx:term:melhor`, `idx:term:odd`, `idx:term:basketbal`).

Dependendo do modo escolhido pelo usuário:
*   **Modo AND (Padrão)**: O sistema exige que **todos** os termos estejam no mesmo chunk. Ele usa o comando `SINTER` do Redis, que executa uma interseção hiper-rápida direto na memória do servidor Redis. Só retornam os IDs de chunks presentes em todas as listas.
*   **Modo OR (ou Fallback)**: O sistema busca chunks que contenham **pelo menos um** dos termos. Ele usa comandos `SMEMBERS` e une os resultados. Se o modo AND não encontrar nenhum chunk (interseção vazia), o sistema automaticamente faz um *fallback* (recuo) para o modo OR.

**Resultado desta etapa**: Uma lista de `chunk_ids` candidatos (ex: `["69da97d0:3", "88ba91c1:5", ...]`).

---

## 5. Passo 4: Ranqueamento com Algoritmo BM25 (Scoring)

Com os candidatos em mãos, o sistema precisa ordená-los por relevância. Não basta ter a palavra; importa a frequência e a raridade dela. É aqui que entra o algoritmo **BM25 (Best Match 25)**.

O sistema abre pipelines assíncronos com o Redis para buscar dados adicionais de forma paralela:
1.  Busca o número de documentos que contém cada termo (Document Frequency - **DF**) via `SCARD`.
2.  Busca os metadados de cada chunk candidato via `HGETALL` (para saber o tamanho do chunk e as palavras que ele tem).
3.  Busca o total de chunks no sistema ($N$).

**Como a Matemática do BM25 Funciona:**

Para cada chunk candidato, o sistema calcula uma pontuação somando a importância de cada termo da consulta. A importância é baseada em três pilares do BM25:

1.  **IDF (Inverse Document Frequency)**: Termos raros valem mais. Se a busca contém "handicap" (raro) e "jogo" (comum em sites de esportes), o BM25 dá um peso multiplicador muito maior para "handicap".
2.  **TF (Term Frequency) com Saturação**: Quanto mais vezes o termo aparece no chunk, maior a nota. Porém, ao contrário de contagens simples, o BM25 cria um teto (saturação controlada pelo parâmetro $k_1$). Uma palavra aparecer 3 vezes é muito melhor que 1 vez. Mas aparecer 100 vezes não é muito melhor que 50 vezes. Isso impede o "keyword stuffing" (repetição forçada de palavras).
3.  **Normalização por Comprimento do Documento**: O BM25 pune chunks que são muito longos. Se uma palavra aparece 2 vezes num parágrafo curto, ela é extremamente relevante. Se aparece 2 vezes num texto de 10 páginas, é apenas coincidência. O parâmetro $b$ equilibra essa punição usando o tamanho médio dos chunks (`avgdl`).

**Resultado desta etapa**: A lista de candidatos agora possui notas exatas de relevância e é ordenada da maior para a menor pontuação.

---

## 6. Passo 5: Formatação e Retorno (Apresentação)

Com a lista perfeitamente ordenada, o sistema descarta tudo o que estiver abaixo do limite solicitado (corte top-$K$). 

A camada de apresentação entra em ação:
*   Extrai um **snippet** (trecho) legível a partir do campo `raw` do chunk salvo no Redis.
*   Trunca textos longos.
*   (Na Interface Web): Utiliza JavaScript para destacar visualmente (highlight) as palavras originais da busca dentro do snippet retornado.
*   Retorna os resultados ricos contendo URL, Idioma e Score ao usuário.

Neste ponto, o ciclo de vida da consulta termina (geralmente em menos de 50 milissegundos) e os dados são entregues à tela do usuário.

---

## 7. Exemplos de Demonstração (Showcase)

Para ilustrar na prática como essas mecânicas funcionam, aqui estão exemplos de buscas que você pode executar para demonstrar as capacidades do sistema. As demonstrações podem ser feitas usando a interface Web (via `uv run python -m src.indexer.server` acessando `http://localhost:8888`) ou o terminal interativo (via `uv run python -m src.indexer.repl`).

### Demonstração 1: Precisão do Modo AND vs Recuperação do Modo OR
Mostre como o modo altera os resultados.
*   **Busca:** `futebol gol escanteio handicap`
*   **No modo AND**: Pode não retornar nada (ou muito pouco), pois força que o documento contenha todas as quatro palavras específicas no mesmo bloco de texto. O sistema provavelmente fará o recuo (fallback) automático para OR.
*   **No modo OR**: Retornará diversos resultados que mencionem qualquer uma das palavras, com o algoritmo BM25 empurrando para o topo os chunks que tiverem a maior combinação dessas palavras.

### Demonstração 2: O Poder do Stemming
Mostre como o sistema compreende a raiz morfológica das palavras.
*   **Busca:** `apostadores aproveitando`
*   **Efeito esperado:** O sistema encontrará documentos que contêm "apostar", "aposta", "aproveitar", "aproveita". Você pode mostrar nos snippets destacados (na Web UI) que a palavra exata não precisou ser digitada, pois ambas foram reduzidas aos seus radicais (ex: `apost` e `aproveit`).

### Demonstração 3: Impacto de Termos Raros (BM25 IDF)
Mostre como o BM25 valoriza mais uma palavra incomum em uma frase.
*   **Busca:** `odds para o jogo do cruzeiro`
*   **Efeito esperado:** As palavras "para", "o", "do" (stopwords) serão ignoradas. Entre "odds", "jogo" e "cruzeiro", a palavra "cruzeiro" é muito mais rara no corpus (alto IDF). Portanto, o BM25 garantirá que os resultados sobre o time "Cruzeiro" fiquem no topo da lista, mesmo que "odds" e "jogo" apareçam com mais frequência em outros documentos concorrentes.

### Demonstração 4: Operações via CLI para Automação
Demonstre como a interface de linha de comando é útil para scripts ou integrações em texto puro.
*   **Comando:** `uv run search "basketball odds" -k 3 --plain`
*   **Efeito esperado:** Retorna rapidamente os top 3 resultados em um formato de texto cru (sem cores ou caixas da biblioteca Rich), o que é ideal para ser consumido por um script Bash, `grep` ou repassado a um agente de IA.