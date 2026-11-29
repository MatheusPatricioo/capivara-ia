# Multiagente: pesquisadora, revisora e artista

Cada descoberta passa por três papéis, cada um com seu próprio prompt e sua própria chamada ao modelo local. Quem orquestra é o código, não um modelo: o fluxo é fixo, curto e fácil de medir.

```mermaid
flowchart LR
    P["Pesquisadora<br/>(conversa com ferramentas)"] -->|save_discovery| R{"Revisora de fontes<br/>(cita o trecho de cada fato)"}
    R -->|aprovada| S[(Pasta de descobertas<br/>+ memória)]
    S --> A["Artista<br/>(escolhe e redesenha o rabisco)"]
    R -->|"barrada: 'sem fonte para X'"| P
```

| Papel | O que faz | Onde |
|---|---|---|
| **Pesquisadora** | A capivara de sempre: pensa, chama `web_search`, escreve a descoberta e chama `save_discovery` | `Conversation` + ferramentas (`capybara_tools.py`) |
| **Revisora de fontes** | Separa o resumo em afirmações e copia, para cada uma, o trecho das fontes citadas que a sustenta. O código confere se cada citação existe | `application/llm_source_reviewer.py`, prompt `prompts/source_reviewer.md` |
| **Artista** | Só depois da aprovação, escolhe um rabisco do Quick, Draw! (retrieve and rerank) e o redesenha | `application/illustrate_discovery.py` |
| **Orquestração** | Revisar → salvar → lembrar → desenhar, com as rodadas de revisão contadas por conversa | `application/review_gate.py` e `SaveDiscoveryTool` |

## Como a revisora decide

Ela não dá opinião ("está bom?"), porque um modelo pequeno diz "sim" fácil. Ela precisa **mostrar a evidência**: para cada afirmação, as palavras exatas das fontes. O código (`domain/evidence.py`) confere se a citação existe mesmo, ignorando caixa, acento e pontuação, e com pelo menos 3 palavras. Sentimentos e menções ao mundinho dela ("achei lindo", "no meu laguinho") não são afirmações e ficam de fora.

A descoberta passa quando pelo menos `REVIEWER_MIN_SUPPORTED_SHARE` (0,60) das afirmações tem citação. As fontes que a revisora lê são exatamente o que a pesquisadora leu: título, URL e o trecho já encurtado de cada resultado citado (`SeenSources.evidence_for`).

## O que acontece quando ela barra

- A pesquisadora recebe um erro de ferramenta com as afirmações sem fonte e o pedido de reescrever só com o que a busca disse. Ela pode tentar de novo na mesma conversa.
- Depois de `REVIEWER_MAX_ROUNDS` (2) recusas, o recado vira "não salve esta descoberta desta vez": ela conta o que achou interessante sem salvar.
- Se a revisora falhar (modelo fora do ar ou resposta fora do formato), a descoberta passa e a falha vai para o log. As URLs já foram conferidas em código, e uma revisora quebrada não deve parar a vida dela.

## No Langfuse

Cada papel aparece como um span de agente com nome próprio: `capivara` (o ciclo), `revisora` (com as afirmações sem fonte) e `artista` (com o desenho salvo).

## Medido pelos evals

Duas medidas, no `qwen2.5:7b` local, cada caso 3 vezes.

**1. A revisora sozinha**, em 10 rascunhos rotulados (5 fiéis às fontes, 5 com um fato inventado). O rótulo é a verdade, e nenhum outro modelo julga a revisora ([`2026-11-29-revisora-v2.md`](../brain/evals/reports/2026-11-29-revisora-v2.md)):

| Limite de aprovação | Inventados barrados | Fiéis barrados por engano |
|---|---|---|
| 0,50 | 93% | 20% |
| **0,60** (padrão) | **100%** | **20%** |
| 0,75 | 100% | 40% |

A primeira versão do prompt barrava 60% dos fiéis ([`2026-11-29-revisora.md`](../brain/evals/reports/2026-11-29-revisora.md)), porque contava sentimentos ("achei lindo demais!") como fatos sem fonte. Separar as frases sobre ela mesma *antes* de listar as afirmações resolveu esses casos. O limite de 0,60 saiu da tabela, não de um chute. O que sobra de erro é a citação entre idiomas: com a fonte em inglês e o resumo em português, às vezes ela não copia o trecho original ao pé da letra ("blue blood" para "sangue azul").

**2. O fluxo inteiro**, no eval de agente (6 momentos da vida dela, 18 execuções), com e sem a revisora ([com](../brain/evals/reports/2026-11-29-agente-com-revisora.md) · [sem](../brain/evals/reports/2026-11-29-agente-sem-revisora.md)):

| Medida | Sem revisora | Com revisora |
|---|---|---|
| Descobertas fiéis às páginas (juiz) | 55% (6 de 11) | **88%** (7 de 8) |
| Afirmações com citação nas páginas | 85% | **98%** |
| Descobertas salvas | 11 | 8 |
| Descobertas barradas pela revisora | — | 2 |
| Execuções que passaram em tudo | 50% | 50% |
| Tokens por execução | 7.647 | 7.919 (+4%) |

O preço é salvar um pouco menos (8 descobertas em vez de 11; a revisora barrou 2 tentativas), por uns 4% a mais de tokens. As checagens de comportamento ficaram dentro do ruído.

Um cuidado ao ler: o juiz do eval usa o mesmo método da revisora (citação conferida em código) e o mesmo modelo, então os dois tendem a concordar. A primeira medida, com rótulos, é a que não depende de outro modelo.

## Configuração

```env
REVIEWER_ENABLED=true
REVIEWER_MIN_SUPPORTED_SHARE=0.6
REVIEWER_MAX_ROUNDS=2
```

## Por que um fluxo fixo e não um modelo orquestrador

Um "chefe" que decide quem chama quem custaria mais uma chamada por passo, e com um modelo de 7B erraria a ordem às vezes. O fluxo daqui é sempre o mesmo (ninguém salva sem revisão, ninguém desenha antes de salvar), então ele fica no código: é determinístico, barato e cada papel pode ser medido sozinho. O que cada papel tem de diferente é o **prompt**, a **saída** (conversa com ferramentas, JSON com citações, escolha de rabisco) e a **responsabilidade**.
