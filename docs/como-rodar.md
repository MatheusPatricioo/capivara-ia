# Como rodar

## Pré-requisitos

- [Python 3.12+](https://www.python.org/downloads/)
- [Ollama](https://ollama.com/download) com o modelo de conversa `qwen2.5:7b` e o modelo de embedding `nomic-embed-text` (que escolhe o que ela desenha e dá à capivara a memória por significado):

  ```bash
  ollama pull qwen2.5:7b
  ollama pull nomic-embed-text
  ```

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (para o PostgreSQL da memória de longo prazo)
- [Godot 4](https://godotengine.org/download) (só para ver o mundo 3D)
- **Só no Windows:** o `libpq.dll` do PostgreSQL no PATH. O Smart App Control do Windows 11 bloqueia a DLL não assinada do `psycopg[binary]`, então no Windows o projeto instala o `psycopg` puro, que usa o libpq do sistema. Baixe o zip de binários da [EnterpriseDB](https://www.enterprisedb.com/download-postgresql-binaries) (as DLLs são assinadas), copie `libpq.dll`, `libssl-3-x64.dll`, `libcrypto-3-x64.dll`, `libintl-9.dll` e `libiconv-2.dll` da pasta `pgsql\bin` para uma pasta como `C:\tools\libpq` e coloque essa pasta no PATH. Para conferir: `python -c "import psycopg; print(psycopg.pq.__impl__)"` deve mostrar `python`.

## Instalação

Crie e ative um ambiente virtual e instale as dependências (`--group` exige pip 25.1+):

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install --group dev .
Copy-Item brain\.env.example brain\.env
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install --group dev .
cp brain/.env.example brain/.env
```

Depois, abra o `brain/.env` e escolha uma senha para o banco em `MEMORY_DB_PASSWORD`.

## Ligar a memória

Com o Docker Desktop aberto, na raiz do projeto (igual em todos os sistemas):

```bash
docker compose --env-file brain/.env up -d
```

O `compose.yaml` lê as mesmas variáveis `MEMORY_DB_*` do `brain/.env`. Na primeira subida, o banco é criado com a tabela e o índice de `brain/database/init/`. Os dados ficam num volume do Docker, então sobrevivem a `docker compose --env-file brain/.env down`.

Se você já tem descobertas salvas na pasta, coloque-as na memória (pode rodar quantas vezes quiser: nada é duplicado):

```bash
cd brain
python -m src.load_discoveries_into_memory
```

A partir daí, toda descoberta nova entra na memória sozinha.

**Atualizando de uma versão anterior:** o cérebro aplica sozinho, ao ligar, os arquivos novos de `brain/database/init/` (como a tabela de pedaços). Rode o comando acima uma vez para que as descobertas antigas ganhem pedaços e embeddings com os prefixos de tarefa. O mesmo vale sempre que mudar `MEMORY_TASK_PREFIXES`.

## Conversar com a capivara

Com o Ollama rodando (igual em todos os sistemas):

```bash
cd brain
python -m src.chat_with_capybara
```

Digite `sair` para encerrar o chat.

### Conversar por voz

Ela também pode falar em voz alta, e você pode falar com ela pelo microfone. O texto continua igual: o que ela diz aparece na tela, e você pode digitar quando quiser. Tudo roda na sua máquina, sem internet depois dos downloads.

Uma vez só, instale as bibliotecas de voz e baixe a voz em português (na raiz do projeto):

```bash
pip install ".[voice]"
python -m piper.download_voices pt_BR-faber-medium --download-dir brain/voices
```

Depois, ligue o chat com `--voz`:

```bash
cd brain
python -m src.chat_with_capybara --voz
```

Para falar, aperte Enter com a linha vazia, fale e aperte Enter de novo. Na primeira vez, o modelo do Whisper (`small`, ~480 MB) é baixado sozinho. O tamanho do modelo, o idioma e o uso de GPU ficam em `SPEECH_RECOGNITION_*`, no `brain/.env`.

## Ver a capivara viva

No modo vivo, a cada poucos minutos ela decide sozinha o que fazer (pesquisar algo, salvar uma descoberta e rabiscar um desenho dela, ou só descansar), e o corpo dela acompanha no mundo 3D.

No Windows, um comando liga tudo: o Ollama (se ainda não estiver rodando), a memória no Docker (abrindo o Docker Desktop se precisar, e esperando o banco ficar pronto), o cérebro numa janela própria do PowerShell, com os logs visíveis, e o mundo no Godot:

```powershell
setx GODOT_PATH "C:\caminho\para\Godot_v4.x-stable_win64.exe"   # só na primeira vez; abra um terminal novo depois
.\start.ps1           # roda o jogo na cena da capivara (scenes/world.tscn)
.\start.ps1 -Editor   # abre o editor do Godot em vez do jogo
```

A memória é opcional: sem Docker, ou se o banco não subir, o script avisa e segue, e a capivara funciona do mesmo jeito, só não lembra do que já descobriu.

Para ligar cada parte à mão:

1. Com o Ollama rodando e a memória ligada (veja [Ligar a memória](#ligar-a-memória)), inicie o cérebro:

   ```bash
   cd brain
   python -m src.live_capybara
   ```

2. Abra a pasta `world/` no Godot, abra a cena `scenes/world.tscn` e rode a cena atual (F6). O Play (F5) abre a sociedade do jardim, não a capivara. A ordem não importa: o mundo fica tentando se conectar ao cérebro.

Atalho no Windows: abrir a cena da capivara pelo editor do Godot e rodá-la (F6) já basta. Se nenhum cérebro responder em 4 segundos, o próprio mundo roda o `start.ps1 -SkipWorld` (Ollama, memória e cérebro, sem abrir outro Godot), e o aviso na tela mostra "Ligando o cérebro...". Ele tenta uma vez por Play, e fechar o jogo não desliga o cérebro. Para desligar esse atalho, defina a variável de ambiente `CAPYBARA_BRAIN_AUTOSTART=0`.

O Godot é opcional: com ele fechado, a capivara continua pesquisando, salvando e desenhando do mesmo jeito. O mundo só mostra o que o cérebro faz e, ao abrir, já recebe como ela está se sentindo e o céu do momento. O contrário não vale: sem o cérebro, ela fica dormindo na casinha, e o mundo mostra o aviso "Cérebro desconectado" no canto da tela. Quando o cérebro liga, o aviso muda para "A capivara está acordando" enquanto o modelo carrega, e ela só sai da casinha quando ele termina. Se o cérebro cair depois, ela volta para casa e entra de novo.

Para conversar com ela no mundo, aperte **Enter**, escreva e aperte Enter de novo. A resposta aparece num balão em cima dela. Enquanto vocês conversam, ela para de andar, vira para a câmera e pausa os próprios pensamentos antes do próximo passo. Para encerrar, aperte Esc ou Enter com a caixa vazia: a caixa fecha e ela volta à rotina na hora. Sem isso, ela volta sozinha depois de `CONVERSATION_QUIET_MINUTES` (2 por padrão) sem mensagem nova. O modelo começa a carregar assim que o cérebro liga: quando ela sai da casinha, a primeira resposta já vem rápida.

No mundo, ela vai até o computador antes de pesquisar e antes de salvar, e o desenho de cada descoberta sai ali mesmo. Para ver os desenhos, clique no computador e abra a aba **Desenhos**. Toda descoberta (Markdown) e todo desenho (PNG) ficam na pasta de descobertas (`DISCOVERIES_DIR` no `brain/.env`, ou `discoveries/` por padrão). O mundo não lê essa pasta: o computador pede as notas, os desenhos e o histórico ao cérebro pelo WebSocket, então as abas só se enchem com o cérebro ligado.

Aperte `Ctrl+C` para encerrar. O intervalo entre os ciclos e o limite de tokens por hora ficam no `brain/.env` (`AUTONOMOUS_CYCLE_INTERVAL_SECONDS`, `MAX_TOKENS_PER_HOUR`).

## Testar mecânicas com roteiro

O `record_clip.ps1` registra um teste da capivara em vídeo, com o Movie Maker do Godot e gera os MP4s em `D:\clipes` (fora do Git; outra pasta com a variável de ambiente `CLIPS_DIR`). Ele sobe o cérebro antes, se precisar, e usa o ffmpeg (`winget install Gyan.FFmpeg --location D:\tools\ffmpeg`).

```powershell
.\record_clip.ps1                                   # 20 s em pé, 1080×1920, para Reels, com cortes automáticos
.\record_clip.ps1 -Seconds 45 -Shot Close           # um plano só, fechado nela
.\record_clip.ps1 -Orientation Horizontal           # 1920×1080, mais uma cópia para Reels (-VerticalMode Blur ou Crop)
```

**Gravar um teste do jogo ao vivo.** No jogo normal, ligue o modo de teste (botão "Reels" ou tecla `R`). Quando a mecânica que você está testando acontecer, aperte **Gravar** (ou `G`). O canto da imagem troca "PRÉVIA" por um "REC" vermelho com o tempo. Aperte de novo para parar: em poucos segundos o botão mostra "Salvo: reels-…mp4". O vídeo sai em 1080×1920 a 30 FPS, com o som do jogo, só com o mundo e o balão de fala (as faixas de área segura e o REC não entram), em `D:\clipes`. Para outra pasta, use a variável de ambiente `CLIPS_DIR` (a mesma do `record_clip.ps1` e do estúdio). O ffmpeg precisa estar no PATH, ou em `FFMPEG_PATH` (o caminho do `ffmpeg.exe`). Sair do Reels ou fechar o jogo no meio também salva o take.

**Narrar enquanto grava.** No modo Reels, o botão **Microfone** (ou a tecla `P`) liga e desliga o microfone. O ícone no canto da imagem fica vermelho quando está captando e escuro, riscado, quando está pausado, e não entra no vídeo. A tecla não funciona enquanto você digita no chat. Sua voz é gravada pelo próprio Godot, no mesmo relógio do vídeo, e não sai nas caixas de som. Um trecho com o microfone pausado fica em silêncio no vídeo. O som do clique ou da tecla que começa e encerra a gravação fica de fora: o take começa 0,1 s depois de você apertar, e os últimos 0,1 s antes de parar são cortados da imagem e dos sons. No fim, o MP4 junta o vídeo, o som do jogo (um pouco mais baixo) e a sua voz, e as partes originais ficam ao lado dele: `.video.mp4` (sem som), `.game.wav` e `.voice.wav` (só se o microfone ficou ligado em algum momento). Se a voz parecer atrasada, `MIC_OFFSET_MS` (variável de ambiente, em milissegundos) adianta a voz; um valor negativo atrasa. O Windows precisa permitir o acesso ao microfone em Configurações > Privacidade > Microfone.

**Editar um take narrado do Reels.** Um take gravado com o microfone ligado (P) já tem a sua voz em sincronia, e o mundo o legenda **sozinho** assim que ele é salvo: abaixo dos botões aparece "Legendando o take…" e, em seguida, "Legenda pronta" (ou o motivo da falha), sem travar o jogo. O mundo usa o Python do `.venv` do projeto (ou `STUDIO_PYTHON`). O cérebro não participa e não precisa estar ligado. Para legendar de novo à mão (por exemplo, depois de corrigir a legenda), rode na raiz do projeto:

```powershell
python -m studio.edit_reels D:\clipes\reels-2026-11-29-153012.mp4
```

Ele monta a cena (a imagem com só o som do jogo), transcreve a sua voz com o faster-whisper (com o tempo de cada palavra) e gera, na pasta do clipe (`D:\clipes\reels-2026-11-29-153012\`), o `legenda.srt` editável, o `final.mp4` (legenda queimada no estilo TikTok, voz em cerca de -14 LUFS) e a `capa.jpg`. No fim, ele extrai alguns quadros para `verificacao\` e confere se a legenda está legível e dentro da área livre do Reels e do TikTok. Se o Whisper errar uma palavra, corrija o `legenda.srt` e rode o mesmo comando de novo: a correção é mantida. `--refazer-legenda` transcreve outra vez, apagando as correções.

**A mecânica de publicação.** O take é o conteúdo da própria capivara, e a mecânica de publicação dela prepara esse conteúdo e o publica no Instagram. O conteúdo é dela: o take, a legenda do post que ela sugere e as hashtags. A narração é a sua voz explicando o que ela está fazendo, como a narração de um documentário, e o estúdio (legenda e finalização) prepara o conteúdo dela para publicar. Antes de postar, você revisa e edita: essa revisão é a trava de segurança, o padrão para um agente autônomo, e nada sai sem o seu clique em Postar. Publicar num dia e horário marcados ainda não existe (está no [roadmap](roadmap.md)).

**Revisar o post.** Quando a legenda fica pronta, a linha abaixo dos botões vira o botão vermelho **Revisar post**. Ele abre a tela de revisão: o vídeo legendado toca em loop e, ao lado, a legenda do post e as hashtags que a capivara escreve para o próprio vídeo, no tom dela, a partir do que aconteceu no take (o cérebro escreve com o Qwen a partir da sua narração, em poucos segundos). Um clique no vídeo pausa a prévia, e outro clique volta a tocar. Embaixo do vídeo, a **régua** (um número a cada poucos segundos, quantos couberem) escolhe o que fica: arraste a alça da esquerda para cortar o começo e a da direita para cortar o fim (por exemplo, um clique que escapou). A prévia toca só o trecho escolhido, e o Reels exige pelo menos 3 s. Ao postar, o estúdio corta o `final.mp4` (imagem, som e legenda juntos) e guarda o original como `final-completo.mp4`; um novo corte sempre parte do original. Para cortar à mão: `python -m studio.trim_reels D:\clipes\reels-<momento> --inicio 0.3 --fim 0.5`. O formulário tem duas abas: **Post** (legenda do post e hashtags) e **Edição** (a legenda do vídeo e o som). **Corrigir a legenda do vídeo:** na aba Edição, cada bloco da legenda aparece com o horário e um campo. Clique num bloco para a prévia pular para aquele trecho, corrija as palavras e clique em **Aplicar edição**. O jogo salva o `legenda.srt` e o estúdio queima a legenda de novo, sem Whisper (uns 2 s por segundo de vídeo; a prévia continua tocando e o status mostra o tempo passando). Corrigir só a grafia mantém o tempo exato do destaque de cada palavra; trocar palavras divide o tempo do bloco entre elas, e um bloco apagado some do vídeo. O corte escolhido na régua continua. A revisão é a trava antes de publicar: edite à vontade. **Postar** salva o texto em `post.txt`, na pasta do clipe, e publica o `final.mp4` no Instagram como Reels, com o rótulo de conteúdo feito com IA. A linha de status mostra "Publicando no Instagram…" sem travar o jogo e, no fim, vira o botão **Publicado! Abrir o post** (o link também fica em `publicado.txt`) ou mostra o motivo da falha. Nada é publicado sem o clique em Postar. **Descartar** só fecha a tela: o vídeo continua na pasta. Com o cérebro desligado, a tela abre com os campos vazios para você escrever.

**Recomeçar ou descartar (X).** Durante a gravação, **Recomeçar (X)** joga o take fora e começa outro na hora; num take com roteiro, o roteiro volta para a contagem 3, 2, 1. Se você já parou e a legenda começou, a linha de status mostra **Legendando o take… · Descartar (X)**: o X para a legenda na hora (encerra o Python do estúdio, o Whisper e o ffmpeg) e joga o take fora. Nos dois casos, os arquivos do take vão para a **Lixeira** do Windows, e dá para recuperar de lá.

**Testar com roteiro (T).** Para testar mecânicas numa sequência fixa, escreva no `roteiro.txt`, na raiz do projeto, o que a capivara faz no mundo, um passo por linha. Por exemplo, `ir: lago` faz ela andar até o lago. O arquivo fica fora do Git; na primeira vez, o botão cria o arquivo a partir do `roteiro.exemplo.txt`, que lista todos os comandos (`ir`, `esperar`, `passear`, `emote`, `falar`, `pesquisar`, `tela`). Com `tela: desenhos, 6`, ela vai até o computador e a imagem passa a mostrar a tela dele por 6 s, depois volta para ela. As abas são `historico`, `descobertas` (mostra a descoberta mais recente), `desenhos` e `sugestoes`; a aba rola devagar sozinha. Essa tela é uma cópia ampliada da tela do computador, sem o caminho da pasta e sem botões, e o conteúdo vem do cérebro, que precisa estar ligado. No modo de teste, o botão **Roteiro (T)** relê o arquivo a cada clique e, se uma linha estiver errada, mostra qual e por quê. Com o roteiro certo, ele conta 3, 2, 1, liga o microfone, começa a gravar, ela segue os passos e a gravação para sozinha no fim. Ao lado da prévia, um painel (que não entra na gravação) mostra o passo atual e o próximo. Durante o roteiro, só ele move a capivara: o cérebro, a casa (noite ou chuva) e o passeio esperam. **Parar roteiro (T)** ou **Parar (G)** interrompem e salvam o que já foi gravado. Fora do roteiro, ela vive como sempre.

**Encurtar um take (pausas e velocidade).** Na revisão, o botão **Encurtar take** faz tudo sozinho (leva uns 2 s por segundo de vídeo; as correções de legenda que ainda não foram aplicadas vão junto) e troca a revisão para o take curto. Num take que já é `-curto`, o botão fica desligado. Pelo terminal: `python -m studio.tighten_reels D:\clipes\reels-<momento>.mp4` corta as pausas longas entre as falas (cada uma vira 0,25 s; o silêncio antes da primeira e depois da última fala vira 0,15 s) e deixa o take 10% mais rápido sem mudar o tom da voz (`--velocidade` de 1.0 a 1.3). Imagem, voz e som do jogo são cortados nos mesmos pontos, em quadros inteiros, para não perder a sincronia. O resultado é um take novo ao lado do original, `reels-<momento>-curto.mp4`, e a legenda corrigida vai junto, com os tempos recalculados (o Whisper não roda de novo). Depois, edite como qualquer take: `python -m studio.edit_reels D:\clipes\reels-<momento>-curto.mp4`. Se o upload para o Instagram falhar por um instante ("Request processing failed"), o cérebro tenta de novo até 3 vezes antes de desistir.

**Importar um vídeo gravado fora do jogo.** No modo Reels, enquanto nada está sendo gravado, o botão **Importar vídeo** abre um painel. Em cada linha, **Escolher…** abre a janela de arquivos do Windows, e **✕** tira o arquivo escolhido:

- **Vídeo** (obrigatório): mp4, mov, mkv, webm… Um vídeo vertical preenche a tela. Outro formato entra inteiro no meio, sobre uma cópia ampliada e desfocada dele mesmo.
- **Narração** (opcional): um áudio gravado à parte, por cima do vídeo (wav, mp3, m4a…). Ele vira a legenda, e o som original do vídeo toca por baixo. Os dois precisam começar juntos, no segundo 0. Sem narração, o som do próprio vídeo é transcrito.
- **Música** (opcional) e os volumes (veja abaixo).

**Importar e legendar** cria um take novo em `CLIPS_DIR` (`reels-<momento>.mp4`, com as mesmas partes de um take gravado no jogo) e segue o caminho de sempre: "Importando o vídeo…", "Legendando o take…" (o X descarta a partir daqui) e **Revisar post**. Todos os sons ficam com a duração exata do take: um áudio mais curto termina em silêncio, e uma música mais longa é cortada. A narração à parte nunca é cortada: se ela for mais longa que o vídeo, o take dura o mesmo que ela, e a última imagem do vídeo fica parada até a narração acabar (o ideal é emendar mais vídeo, veja abaixo). Os seus arquivos originais só são lidos. Pelo terminal:

```powershell
python -m studio.import_reels D:\videos\passeio.mp4 --audio D:\videos\voz.m4a --musica D:\musicas\trilha.mp3 --volume-musica 25
python -m studio.edit_reels D:\clipes\reels-<momento>.mp4
```

**Editar na linha do tempo.** **Importar vídeo** abre o editor, no estilo dos apps de edição: o vídeo em cima (um clique toca ou pausa, e **Espaço** também) e, embaixo, a linha do tempo com três trilhas no mesmo relógio. **+ Vídeo** emenda vídeos no fim (cada um aparece como um bloco com os quadros dele). **+ Narração** emenda gravações da sua voz: se você gravou aos poucos, escolha todas de uma vez e elas entram na ordem dos nomes (voz1, voz2...). Arrastar a borda de qualquer bloco, de vídeo ou de narração, corta o começo ou o fim dele, e arrastar o meio leva o bloco para outro lugar da trilha (uma linha mostra onde ele vai cair, e os outros se juntam atrás dele); **Alt+←** e **Alt+→** movem o bloco selecionado um lugar. Para mover o cursor, clique ou arraste na régua. Clique num bloco para selecioná-lo: **✂ Dividir** (tecla **S**) o corta em dois no cursor e **🗑 Excluir** (**Delete**) o tira. Para apagar um erro no meio de uma gravação, divida antes e depois do erro e exclua o pedaço do meio. No bloco roxo da música, as bordas cortam o começo e o fim (cortada, ela some em 1 s), e arrastar o meio escolhe o trecho da música (o refrão, por exemplo). Onde a narração passa do vídeo, a trilha fica listrada dizendo quanto falta, e **Completar** emenda exatamente esse tanto, continuando o último vídeo. O **▶** toca tudo ao vivo, das cópias leves; a mixagem é parecida com a final, mas sem o ducking. **Prévia final** monta o vídeo como o take vai ficar, ainda sem legenda, e **Importar e legendar** segue em frente.

**Emendar vídeos e usar só um trecho.** Quando a narração é mais longa que o vídeo, dá pra emendar outros vídeos depois dele: passe vários vídeos, na ordem em que vão tocar. `--trecho VIDEO DE-ATE` usa só um pedaço de um deles (contando a partir de 1), em segundos: `12-18`, `12-` (até o fim) ou `-18` (desde o começo). Funciona também no primeiro vídeo. Cada trecho é encaixado em 1080x1920 do mesmo jeito, e o take dura a soma dos trechos: a narração e a música são cortadas ou completadas até essa duração. Um trecho sem som vira silêncio, então o som dos trechos seguintes continua sincronizado. Um trecho que passa do fim do vídeo, ou que termina antes de começar, é recusado com uma mensagem dizendo qual. Para saber quanto vídeo falta, `python -m studio.plan_import` recebe os mesmos argumentos, não grava nada e mostra a duração de cada trecho, a da narração e quantos segundos de vídeo faltam (`missing_video_seconds`). E `python -m studio.preview_import`, também com os mesmos argumentos, monta em poucos segundos uma prévia sem legenda (540x960, com a mesma mixagem do vídeo final, só com o volume aproximado) na pasta temporária do Windows (`capivara-previa-importacao`), para você ouvir se a narração e a música casaram com o vídeo antes de legendar. Ela não cria take. Para o cortador do mundo, `python -m studio.make_clip_proxy D:\videos\pastas.mp4` gera uma cópia leve do vídeo (Theora, no máximo 360 px, 15 fps) e uma tira com 10 quadros, numa só passada do ffmpeg, em `capivara-cortador` na pasta temporária. Se o mesmo vídeo for escolhido de novo, o cache é reaproveitado; ele só é refeito quando o vídeo muda (caminho, tamanho ou data). Com `--som`, o mesmo comando prepara uma narração ou música para a linha do tempo: uma cópia em Ogg Vorbis (o Godot não toca m4a nem aac) e a forma de onda em PNG. Uma narração gravada aos poucos é `--audio` repetido, e `--trecho-audio AUDIO DE-ATE` corta uma das gravações como o `--trecho`. Pelo terminal:

```powershell
python -m studio.import_reels D:\videos\passeio.mp4 D:\videos\pastas.mp4 --trecho 2 12-18 --audio D:\videos\voz.m4a
```

**Música e volumes.** Uma música toca por baixo do take inteiro. Ela fica mais baixa enquanto você fala, como o som do jogo, e termina com um fade-out de 2 s. Cada som tem um volume de 0 a 200%: **voz** (100%), **vídeo** (o som original do vídeo, ou do jogo, 100%) e **música** (20%, porque uma música vem masterizada bem mais alta que uma voz). Os volumes são um equilíbrio entre os sons, e o vídeo final continua em cerca de -14 LUFS: baixar a música deixa a voz mais em destaque, sem deixar o vídeo mais baixo. Eles ficam no `mixagem.json` da pasta do clipe (`{"voz": 100, "som_do_video": 100, "musica": 20}`). Depois do take pronto, a seção **Som** da aba **Edição** mostra a música e os volumes atuais: troque a música, tire-a com ✕ ou mexa nos sliders e clique em **Aplicar edição**. O estúdio refaz o vídeo sem transcrever de novo e mantém a legenda corrigida. Na importação, `--musica-de 30` faz a música começar no segundo 30 dela (o refrão, por exemplo), em vez do começo. Pelo terminal: `python -m studio.edit_reels D:\clipes\reels-<momento>.mp4 --musica D:\musicas\outra.mp3 --volume-musica 15` (ou `--sem-musica`). Na aba **Edição** da revisão, embaixo dos volumes, a trilha **Trecho da música** mostra a música do take como na linha do tempo: as bordas cortam o começo e o fim, o meio escolhe o trecho, e você ouve na hora. Pelo terminal, num take pronto, `--musica-de 5 --musica-ate 20 --musica-em 3` toca só o trecho de 5 a 20 s da música (sumindo em 1 s no fim), entrando no segundo 3 do vídeo. A música inteira fica guardada ao lado do take (`reels-<momento>.music-full.wav`), então dá para escolher outro trecho depois, maior ou menor, e o trecho escolhido fica em `musica.json` na pasta do clipe. Ao mexer nos sliders da revisão, você ouve a mudança na hora, numa prévia aproximada (sem o abaixar da música sob a voz nem o volume final); **Aplicar edição** grava de verdade. Ao encurtar um take, a música vai junto sem ser cortada nem acelerada, e os volumes também.

**Baixar o vídeo editado.** Na revisão, o botão **Baixar vídeo**, embaixo da prévia, abre a janela "Salvar como" do Windows e salva uma cópia do `final.mp4` do take, com a legenda e o som do jeito que estão. O corte da régua não entra, porque ele só é aplicado na hora de postar. Enquanto o estúdio aplica uma edição ou encurta o take, o botão fica desligado, já que o vídeo está sendo reescrito. A cópia pode voltar depois por **Importar vídeo**, mas para só trocar a música não precisa: a aba **Edição** faz isso no próprio take.

**Configurar o Instagram (uma vez).** A mecânica de publicação da capivara usa a Content Publishing API da Meta, que é gratuita, no fluxo *Facebook Login*. É o único que aceita enviar o arquivo do seu computador (upload resumível); o outro fluxo só aceita um vídeo num link público. Você precisa de:

1. Uma conta **profissional** do Instagram (Empresa ou Criador de conteúdo), onde a capivara publica, ligada a uma **Página do Facebook**.
2. Um app em [developers.facebook.com](https://developers.facebook.com/apps) com o produto *Instagram* (API com login do Facebook). Em modo de desenvolvimento ele já publica na sua própria conta.
3. Um token de acesso **de longa duração** com as permissões `instagram_basic`, `instagram_content_publish`, `pages_show_list` e `pages_read_engagement`, que você gera no Explorador da Graph API e troca pelo de longa duração. Ele vale cerca de 60 dias.
4. O ID da sua conta do Instagram (`GET /me/accounts`, depois `GET /<id-da-página>?fields=instagram_business_account`).

No `brain/.env` (nunca no código):

```
INSTAGRAM_USER_ID=1784...
INSTAGRAM_ACCESS_TOKEN=EAAG...
CLIPS_DIR=D:\clipes
```

Reinicie o cérebro. Sem essas variáveis, o Postar avisa que o Instagram não está configurado. O limite da Meta é de 100 posts por dia pela API (conferido na sua conta).

**Estúdio: narrar um clipe.** O estúdio (`studio/`, na raiz) prepara o conteúdo da capivara para publicar no TikTok e no Reels. Tudo o que ele faz vai para uma pasta com o nome do clipe dentro de `CLIPS_DIR` (ex: `D:\clipes\reels-2026-11-29-153012\`). O vídeo original nunca é alterado. O primeiro passo é gravar a sua narração:

```powershell
python -m studio.narrate D:\clipes\reels-2026-11-29-153012.mp4          # com o som do jogo (use fone)
python -m studio.narrate D:\clipes\reels-2026-11-29-153012.mp4 --mudo   # sem fone: o clipe toca sem som
```

Depois de uma contagem de 3 segundos, o clipe abre numa janela e o microfone grava. Comece a narrar quando a imagem aparecer: o ffplay leva uns 2 s para abrir, e o estúdio mede esse atraso pelo relógio do próprio ffplay e corta o começo da gravação para a voz casar com o vídeo. No fim: **R** regrava, **O** mostra o clipe com essa narração, **A** aceita e **S** sai. Toda tentativa fica salva como `narracao-take-N.wav`, e a aceita vira `narracao.wav`.

**Estúdio: legenda automática.** Com a narração aceita, gere a legenda:

```powershell
python -m studio.subtitle D:\clipes\reels-2026-11-29-153012.mp4            # ou a pasta do clipe
python -m studio.subtitle D:\clipes\reels-2026-11-29-153012.mp4 --refazer  # gera de novo (perde as correções)
```

O Whisper (o mesmo modelo `small` da voz, configurável com `WHISPER_MODEL` em `studio/.env`) transcreve a narração com o tempo de cada palavra. Ele salva `palavras.json` (cada palavra com início e fim) e `legenda.srt` (blocos de 2 a 4 palavras, que fecham na pontuação ou numa pausa). **Revise o `legenda.srt`** num editor de texto antes de finalizar: corrija palavras, junte ou separe blocos e ajuste os tempos. Se você só corrigir a grafia, o destaque palavra por palavra continua com os tempos exatos do Whisper. Se mudar as palavras, a finalização divide o tempo do bloco entre elas. Sem `--refazer`, o estúdio nunca sobrescreve uma legenda que já existe.

**Estúdio: finalizar para postar.** Com a narração aceita e a legenda revisada:

```powershell
python -m studio.finalize D:\clipes\reels-2026-11-29-153012.mp4                 # capa no meio do clipe
python -m studio.finalize D:\clipes\reels-2026-11-29-153012.mp4 --capa-em 3.5   # capa no segundo 3,5
```

Ele gera, na pasta do clipe:
- `final.mp4`: 1080×1920, 30 FPS, H.264 (`-preset veryfast`) e AAC. A legenda vem queimada no estilo TikTok: Nunito Black (fonte gratuita, em `studio/fonts/`), branca com contorno escuro, e a palavra falada em amarelo. O som do jogo continua por baixo e abaixa sozinho quando você fala. A mistura sai em -14 LUFS, o volume em que o TikTok e o Instagram tocam os vídeos, igual do começo ao fim: a voz passa por um nivelador suave (`dynaudnorm`) e um compressor leve, depois recebe um ganho fixo e um limitador que segura os picos abaixo de -1,5 dB. O modo dinâmico do `loudnorm` não é usado, porque com voz baixa ele subia o volume aos poucos durante o vídeo.
- `capa.jpg`: o quadro escolhido, sem legenda.
- `verificacao/`: quatro quadros do vídeo final (`quadro-NN.png`), sempre incluindo o bloco de legenda mais longo. O estúdio também mede onde a legenda foi desenhada e confere se está na área livre (x 170–910, y 250–1250: centrada, longe dos botões do TikTok, à direita, e acima da faixa de baixo do Reels) e se as letras têm pelo menos 60 px de altura. Se algum quadro reprovar, o comando termina com código 2 e mostra qual.

**A câmera de clipe.** Na gravação, o mundo roda em modo clipe (`-- --clip`, em `world/scripts/clip/`). Uma câmera própria filma a capivara de frente, seguindo ela com suavidade, e a interface some. Só ficam o balão de fala e o símbolo de emoção, porque fazem parte da história. O jogo normal não muda.

| `-Shot` | O que mostra |
|---|---|
| `Auto` (padrão) | Edita como uma série: abre com o plano aberto, corta entre médio e fechado a cada 4 a 6 s, e vai para o fechado quando ela fala ou muda de sentimento. Quando ela chega ao computador, à caixa de correio, ao pote ou à casinha, corta por cima do ombro (ela e o objeto no mesmo quadro), alternando com o rosto dela, até ela sair |
| `Close` | O rosto e o corpo, a 2,6 m |
| `Medium` | Ela inteira e o que está em volta, a 3,3 m |
| `Wide` | Ela no mundo, a 6,5 m, para abrir um episódio |

Os valores de cada plano ficam em `world/scripts/clip/clip_shot.gd`, para a série toda ter a mesma cara. Quando uma árvore, uma casa ou um móvel fica entre a câmera e ela, a câmera dá a volta para um lado livre. Ela enxerga os objetos com colisão por um raio e os que são só decoração pelo mapa de navegação, onde eles são buracos. Se ela vira rápido e a câmera fica para trás, mostrando o lado ou as costas dela por mais de meio segundo, o diretor corta direto para a frente dela, como um editor faria.

**Detalhes da gravação:**
- **O clipe começa quando o cérebro está pronto:** o mundo conectou e o céu de verdade chegou (no mínimo 1 s depois de abrir, para as primeiras engasgadas passarem). O jogo (`clip_recorder.gd`) anota esse instante num arquivinho `.json` ao lado do vídeo, grava `-Seconds` a partir dali e se fecha; o script corta o vídeo exatamente nesse ponto. Se o cérebro não ficar pronto em `-BrainReadySeconds` (60 s), a gravação para com um erro, sem gerar clipe.
- O jogo é renderizado na resolução exata do vídeo numa janela com metade do tamanho. Uma janela maior que o monitor, como 1080×1920 numa tela 1080p, deixava cada quadro uns 60 ms mais lento.
- **Sincronia com o cérebro:** o Movie Maker avança o jogo 1/30 s por quadro e ignora o tempo real, então pode correr mais rápido ou mais devagar que o cérebro. No modo clipe, um marca-passo (`clip_pacer.gd`) segura o jogo para nunca passar do relógio. Se o computador não der conta, o script avisa no fim quando a diferença passa de 5%. Nos testes, ficou entre 0,95× e 1,00×.

## Ver os traces no Langfuse

Com `TRACING_ENABLED=true` no `brain/.env`, o `start.ps1` também sobe um Langfuse local, e cada ciclo dela vira um trace em http://localhost:3000. O passo a passo está em [Observabilidade](observabilidade.md).

## Rodar os testes

Na raiz do projeto:

```bash
pytest
ruff check --extend-select S .   # S: regras de segurança
ruff format --check .   # sem --check, formata os arquivos
mypy
```

Os testes nunca chamam o LLM nem a internet de verdade: usam fakes. Os testes marcados com `database` usam o PostgreSQL do Docker, num banco separado (`<MEMORY_DB_NAME>_test`, criado sozinho), então nunca tocam na memória real. Com o banco desligado, eles são pulados com uma dica de como ligar. Para deixá-los de fora:

```bash
pytest -m "not database"
```

A cada push e pull request, o GitHub Actions (`.github/workflows/ci.yml`) roda `ruff`, `mypy`, as checagens de segurança do [`ci-templates`](https://github.com/MatheusPatricioo/ci-templates) e a suíte inteira, com um PostgreSQL + pgvector de verdade como serviço, então os testes de `database` também rodam lá.

Para medir o comportamento com o modelo de verdade, veja [Rodar os evals](evals.md#rodar-os-evals).
