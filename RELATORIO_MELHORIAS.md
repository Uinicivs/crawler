# Relatório de Melhorias - Sistema de Busca e NLP

Este documento detalha as melhorias implementadas no pipeline de busca, indexação e processamento de linguagem natural (NLP).

## 1. Melhorias no Operadores Booleanos (AND/OR)

### Problema Identificado
Anteriormente, as buscas em modo `AND` e `OR` frequentemente retornavam os mesmos resultados devido a:
1.  **Sensibilidade a maiúsculas**: O parâmetro `--mode AND` era ignorado e tratado como `OR` por padrão.
2.  **Deduplicação ausente**: Termos que geravam o mesmo radical (ex: "jogar" e "jogo") eram contados duas vezes, inflando o ranking e confundindo a lógica de interseção.
3.  **Fallback silencioso**: Quando o modo `AND` não encontrava nada, ele mudava para `OR` sem avisar o usuário de forma clara.

### Soluções Aplicadas
*   **Normalização de Entrada**: O modo de busca agora é tratado de forma *case-insensitive* (`AND`, `and`, `And` funcionam identicamente).
*   **Deduplicação de Radicais**: Query stems agora são deduplicados antes da busca, garantindo que o `SINTER` do Redis e o cálculo de BM25 sejam precisos.
*   **Fallback Configurável**:
    *   Adicionado o parâmetro `allow_fallback` à função de busca.
    *   Interface CLI agora possui a flag `--no-fallback`.
    *   API Web aceita o parâmetro `&fallback=0` para desativar a mudança automática.

## 2. Upgrade no Processamento de Linguagem Natural (NLP)

### Problema Identificado
O radicalizador `RSLPStemmer` era excessivamente agressivo para o português, unindo palavras com significados distintos (ex: "Cruzeiro" e "Cruz" viravam `cruz`). Além disso, números importantes para apostas (ex: "1x2", "U20") eram descartados.

### Soluções Aplicadas
*   **Novo Stemmer (Snowball)**: Migramos do `RSLP` para o `SnowballStemmer("portuguese")`, que é mais equilibrado e preserva melhor a semântica de nomes próprios e termos técnicos.
*   **Preservação de Números**: A expressão regular de tokenização foi atualizada para permitir números (`^[a-z0-9áéíóúâêôãõàç]{2,}$`).
*   **Expansão do Vocabulário de Domínio**: Adicionamos termos críticos à lista de preservação (`DOMAIN_KEEP`), incluindo `u20`, `u21`, `1x2`, `live`.

## 3. Otimização de Performance e Ranking

### Problema Identificado
Em buscas muito abrangentes (modo `OR`), o sistema tentava calcular o score BM25 para milhares de candidatos simultaneamente, o que poderia causar picos de memória e latência.

### Soluções Aplicadas
*   **Truncagem de Candidatos**: Implementamos um limite de segurança (`MAX_CANDIDATES = 2000`) no módulo de ranking. Se uma busca retornar mais de 2000 candidatos, apenas os primeiros 2000 são pontuados, protegendo a estabilidade do servidor.
*   **Deduplicação Idiomática**: Otimizamos o processamento de query stems usando `dict.fromkeys` para garantir unicidade preservando a ordem original dos termos.

---
*Relatório gerado em 05 de Junho de 2026.*
