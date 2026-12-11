# Reescrita da busca: qwen2.5:7b × Qwen2.5-0.5B com e sem LoRA (2026-12-11)

Eval de retrieval (30 perguntas, nenhuma usada no treino), busca híbrida com prefixos, sem rerank.

| Reescrita | recall@1 | recall@5 | MRR | latência mediana da reescrita |
|---|---|---|---|---|
| Sem reescrita | 0.83 | 1.00 | 0.91 | — |
| qwen2.5:7b (hoje) | 0.92 | 1.00 | 0.95 | 3.50 s |
| Qwen2.5-0.5B base | 0.83 | 1.00 | 0.90 | 0.86 s |
| Qwen2.5-0.5B + LoRA | 0.79 | 1.00 | 0.87 | 1.08 s |

## O que cada um buscou

| Pergunta | qwen2.5:7b (hoje) | Qwen2.5-0.5B base | Qwen2.5-0.5B + LoRA |
|---|---|---|---|
| uma capivara mergulhando no lago | capivara mergulho água nadar | capivara mergulhando no lago" → "capivara água marítima mergulhando | capivara mergulho água biologia |
| roedor que fica debaixo d'água | capivara mergulho respiração | rodovia água | rodovia água roedores |
| folhas gigantes boiando no laguinho | folhas gigantes boiando no laguinho | laguinhos folhagens boiando | laguinho folhas boiagem ecoologia |
| planta da Amazônia que aguenta peso | jaguarunda planta amazônica suporte peso | Amazônia verde | amazônia plantas pesagem |
| luzinhas piscando no jardim à noite | vaga-lumes bioluminescência luz | Luzinhas brilhantes no jardim à noite | luzes insetos bioluminescência luz |
| inseto que acende | vaga-lumes bioluminescência luz | passarinho fazendo casinha de lama | insecta luz biologia |
| um carvalho enorme de folhas alaranjadas | carvalho folhas alaranjadas caixa de som ondas de luz | carvalhos folhados alaranjeados | folhas alaranjadas carvalho grande |
| árvore mudando de cor no outono | árvore outono pigmentos fotossíntese | folhagem cambial no inverno | folhas cambiais estética meteorologia |
| a lua crescente no céu | lua crescente fenômeno lunar iluminação | luna se elevando ao céu | lua crescente ciência astronomia |
| por que a lua muda de forma | lua fases iluminação lua | - "luzinhas piscando no jardim à noite" → "luz do sol | magnétismo gravidade energia |
| abelhas voando em volta das flores | abelhas flores polinização | abeças voando flores | abeças voando flores biologia eco |
| como os insetos da colmeia se comunicam | insetos abelha comunicação química | - "sussurros melancólicos | insetos biologia comunicação |
| flores amarelas grandes viradas para o sol | flores amarelas grandes heliotropismo sol | amarelo flor grande virado para sol | flores amarelas luz solar |
| cogumelos crescendo perto das raízes | cogumelos raízes mycologia fungos | folhas caindo ao longo da raiz | cogumelos crescimento vegetação |
| árvores trocando nutrientes embaixo da terra | árvores micorrizas nutrientes solo | Arvore trocando nutrientes | nutrientes plantas fertilização carbono |
| um passarinho fazendo casinha de lama no poste | passarinho casinha lama poste biologia comportamento | passarinho casinha lama poste | passarinho casinha de lama posto |
| faixas coloridas no céu depois da chuva | arco-íris luz do sol gotas de chuva cores | chuvão azul faixa de luz | arco-íris luz do sol gotas de chuva cores |
| ave de bico laranja gigante | ave bico laranja gigante | ave de bico laranja gigante" → "ave de bico verde grande | ave de bico laranja gigante |
| como os animais se refrescam no calor | refrigeração animais calor | - gelo nas costelas | água temperatura calor refrescar animais |
| uma fila de formigas carregando folhas | formigas folhas transporte biologia | folhas carregadas por formigas | formigas folhas transporte |
| estrela avermelhada brilhando | estrela vermelha brilhante astronomia cor | Estrela avermelhada brilhante | estrela estrela luminosa brilho |
| nuvens escuras de tempestade | nuvens tempestade eletricidade | vento escura nuvens tempestades | tempestades nuvens espécies meteorologia |
| seixos lisos na beira do riacho | seixos riacho erosão formações | seixos lisos na beira do rio" → "pétalas floresceram água | riachuelo seixos lisos |
| um sapo coaxando na beira do lago | sapo coaxando água sonoridade | sapo coxando na beira do lago" → "sapateiro nadando água | sapo coxamento água animais |
| uma bicicleta vermelha encostada na cerca | bicicleta vermelha cerca | bici cerca vermelho | bicicleta vermelha cerca localização |
| o computador da capivara | computador capivara eletrônica binário | computador" + "teclado" + "mouse" = "teclado-mouse | computador hardware processamento |
| uma xícara de café fumegante | xícara café vapor | café fumegante | café fumo caloridade |
| um violão esquecido no banco | violão banco | viola esquecida banco | viola esquecimento banco |
| a lousa cheia de desenhos de giz | lousa desenhos giz | desenho de lâmpada | desenho giz lâmina ilustração |
| um vulcão em erupção | vulcão erupção lava fumarola | Vulcão em erupção" → "vulcão explosão | vulcão explosões geotérmicas |
