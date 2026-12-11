# Experimento de fine-tuning com LoRA

Um experimento pequeno e separado do núcleo: ajustar com LoRA um modelo de 0,5B para uma tarefa só da capivara e medir, nos evals que já existem, se ele substitui o `qwen2.5:7b` nessa tarefa. O código está em `brain/experiments/lora/`. Nada no `brain/src` importa esse código, e o modelo ajustado não entra no fluxo dela.

```bash
# uma vez: o torch com CUDA e o extra do experimento
pip install torch --index-url https://download.pytorch.org/whl/cu126
pip install -e ".[finetune]"

cd brain
python -m experiments.lora.make_dataset   # pares de treino (precisa do Ollama)
python -m experiments.lora.train          # treina o adapter (GPU)
python -m experiments.lora.compare        # compara no eval de retrieval (Ollama + memory-db)
```

## A tarefa

A **reescrita da busca na memória** (`MemoryQueryExpander`): ela conta o que viu ("luzinhas piscando no jardim à noite") e o modelo devolve uma busca com os nomes de verdade ("vaga-lumes bioluminescência luz"). Escolhi essa tarefa porque é estreita, tem entrada e saída curtas, já usa um prompt fixo (`brain/prompts/expand_memory_query.md`) e já é medida pelo eval de retrieval. Hoje ela custa uma chamada ao 7b a cada busca.

## Os dados

O plano era usar os logs de uso dela, mas o `capybara.log` só tinha 30 pares únicos de reescrita, e todos eram as próprias perguntas do eval de retrieval. Treinar neles e testar neles seria vazamento. Por isso os dados são uma **destilação**, com o 7b como professor:

1. Para cada descoberta real dela (82 arquivos na pasta de descobertas), o 7b imagina 3 jeitos de ela ter visto o assunto, sem dizer o nome.
2. O 7b reescreve cada uma com o prompt de produção. Esse par (o que ela viu → reescrita) é o exemplo de treino.

As descobertas que tocam algum dos 16 assuntos do eval (vaga-lumes, vitória-régia, estrelas, lua, capivaras...) ficaram de fora: 39 das 82. Sobraram 39 assuntos distintos e **114 pares**, separados por assunto em 98 de treino e 16 de validação. É pouco, e os assuntos que sobraram são diferentes dos do eval (folclore, cachoeiras, animais marinhos...).

## O treino

- Modelo base: `Qwen/Qwen2.5-0.5B-Instruct`, em bf16, na RTX 4060 de 8 GB.
- LoRA com r=16 e alpha=32 em `q_proj`, `k_proj`, `v_proj` e `o_proj`, com trl 1.20 (`SFTTrainer`). A perda conta só a resposta.
- 3 épocas, lr 2e-4 com cosseno, lote 8: 39 passos em 491 s.
- Perda de treino de 2,66 para cerca de 1,4–1,8. A perda na validação ficou em 1,73 ao fim.

## O resultado

O eval de retrieval tem 30 perguntas, das quais 24 têm resposta na memória e nenhuma foi usada no treino. Busca híbrida com prefixos e sem rerank. Uma pergunta vale cerca de 0,04 no recall@1. Relatório completo, com o que cada modelo buscou: [2026-12-11-lora-reescrita](../brain/evals/reports/2026-12-11-lora-reescrita.md).

| Reescrita | recall@1 | recall@5 | MRR | latência mediana da reescrita |
|---|---|---|---|---|
| Sem reescrita | 0,83 | 1,00 | 0,91 | — |
| `qwen2.5:7b` (hoje) | **0,92** | 1,00 | **0,95** | 3,50 s |
| Qwen2.5-0.5B base | 0,83 | 1,00 | 0,90 | 0,86 s |
| Qwen2.5-0.5B + LoRA | 0,79 | 1,00 | 0,87 | 1,08 s |

**O que mudou com o LoRA:**

- **O formato ficou certo.** O 0,5B base não segue o prompt: repete os exemplos ("luzinhas piscando no jardim à noite" → "luz do sol"), escreve setas e aspas, ou responde com coisas sem relação ("inseto que acende" → "passarinho fazendo casinha de lama"). Com o LoRA, todas as 30 respostas vieram no formato de busca curta, como as do 7b. Em "faixas coloridas no céu depois da chuva", a resposta foi igual à do 7b, palavra por palavra.
- **O conhecimento não veio.** Onde a reescrita exige saber o nome do assunto, o 0,5B não sabe: "roedor que fica debaixo d'água" virou "rodovia água roedores" (o 7b achou "capivara"), e "por que a lua muda de forma" virou "magnetismo gravidade energia". O LoRA ensinou a forma da resposta, não os fatos que um modelo de 0,5B não tem.
- **Na busca, piorou um pouco.** Com o LoRA, o recall@1 ficou em 0,79, uma pergunta abaixo de não reescrever nada. O 7b continua 2 perguntas acima de não reescrever. O recall@5 é 1,00 para todos: com 16 descobertas na memória, a certa sempre aparece entre as 5 primeiras, então só a primeira posição separa os modelos.
- **Latência:** o 0,5B reescreve em cerca de 1 s contra 3,5 s do 7b. Mas as medidas não são diretamente comparáveis: o 7b roda pelo Ollama com saída em JSON, e o 0,5B roda pelo transformers, sem quantização e com o adapter separado (juntar o adapter ao modelo tiraria o custo extra do LoRA sobre o base).

Conclusão: **não vale trocar.** O 0,5B ajustado é mais rápido e obedece ao formato, mas busca pior do que não reescrever. Ainda não testei se um modelo maior (1,5B ou 3B), com mais dados de treino, chegaria perto do 7b.

## Limites desta medida

- 30 perguntas e uma rodada só. Diferenças de 1 ou 2 perguntas não bastam para afirmar nada além de "não melhorou".
- Os dados de treino são do próprio 7b. O ajustado pode no máximo imitar o professor, e com 98 exemplos imita mal.
- Os assuntos de treino e os do eval são de propósito diferentes. Isso mede a generalização, mas é um teste duro para tão poucos dados.

## Prompt, RAG ou fine-tuning: o critério

| Se o problema é... | Use | Por quê | Aqui no projeto |
|---|---|---|---|
| O modelo não sabe **como** fazer, mas é capaz | **Prompt** (instruções e exemplos) | Muda na hora, sem treino, e o eval mostra o efeito | Todas as tarefas dela começam assim (`brain/prompts/`) |
| O modelo não sabe **o quê**: fatos que mudam, são privados ou precisam de fonte | **RAG** | Atualiza sem treinar, cita a fonte e não inventa | A memória de descobertas e a API (`docs/memoria-e-rag.md`) |
| O prompt funciona, mas a tarefa é estreita, repetida e o modelo grande é caro ou lento para ela | **Fine-tuning** (LoRA) num modelo menor | Troca custo e latência por uma tarefa só, mantendo o formato | Este experimento: o formato veio, a qualidade não |
| O modelo precisa de um estilo ou formato que o prompt não segura | **Fine-tuning** | O formato fica nos pesos, não depende do prompt | O 0,5B base ignorava o prompt e o LoRA resolveu |

Na prática, nessa ordem: prompt primeiro, RAG quando faltam fatos, e fine-tuning só quando há **um eval que mostra o ganho** e **dados suficientes** da tarefa. Fine-tuning não ensina fatos de forma confiável (o "rodovia" acima é isso) e precisa ser refeito quando a tarefa muda. Um prompt muda em minutos.

**Quando valeria a pena aqui:** se a reescrita virasse gargalo (o custo por etapa está em [red teaming e custo](red-teaming-e-custo.md)), a primeira tentativa seria um modelo de 1,5B a 3B com algumas centenas de pares, medido neste mesmo `compare.py`. Só trocaria se o recall@1 ficasse no nível do 7b.
