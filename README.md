# IA no jogo do dinossauro do Chrome

Trabalho da AV2 de Tópicos Avançados (FAETERJ-Rio, 2026.2)
Dupla: Renan Dias e Davy Andrade

Uma IA que aprende sozinha a jogar o jogo do dinossauro que aparece no Chrome quando cai a internet (`chrome://dino`). Ela joga o jogo original, sem cópia: o Selenium abre o Chrome, lê do próprio jogo onde estão os obstáculos e aperta as teclas.

O trabalho teve duas fases:

1. Q-Learning com tabela, só pulando (pasta `fase1_qlearning/`)
2. Neuroevolução, que é algoritmo genético com rede neural no TensorFlow, com três ações: nada, pular e agachar (raiz do projeto)

## Como rodar

Precisa de Python 3 e do Google Chrome instalado (o Selenium baixa o driver sozinho).

```
pip install -r requirements.txt
```

Fase 2 (neuroevolução), na raiz:

```
python treinar.py 50 30               # 50 geracoes com 30 dinos, com janela e painel ao vivo
python treinar.py 50 30 --headless    # mesmo treino sem janela
python treinar.py 50 50 --vaivem      # treino como o primeiro (velocidade vai e volta)
python validar.py 10 ga_vaivem        # o melhor modelo joga 10 partidas no jogo original
python validar.py 10 --headless ga    # valida o modelo do segundo treino, sem janela
```

Fase 1 (Q-Learning), dentro de `fase1_qlearning/`:

```
cd fase1_qlearning
python jogar.py exp1               # a IA treinada jogando
python treinar.py exp1 10 tela     # a IA aprendendo do zero, com janela
python jogar.py exp1 10 teste      # teste de 10 partidas sem janela
```

Os modelos treinados já estão em `resultados/` e `fase1_qlearning/resultados/`, então dá pra rodar a validação e o `jogar.py` direto.

## Como o programa lê o jogo

O jogo do dinossauro é feito em JavaScript e guarda tudo num objeto chamado `Runner`: posição do dino, lista de obstáculos, velocidade e se bateu. O Selenium roda um JavaScript dentro da página (`Runner.getInstance()`) várias vezes por segundo e devolve esses valores pro Python. A IA recebe só esses números, nenhuma imagem. Pra agir, o programa aperta espaço (pular) ou manda o dino agachar.

## Fase 1: Q-Learning (só pular)

A IA tem uma tabela com uma nota pra cada ação (nada ou pular) em cada situação do jogo. A tabela começa zerada. Continuar vivo vale +1 por decisão, pular custa 5 e bater vale -100, e a nota é corrigida pela fórmula do Q-Learning:

```
Q(s,a) = Q(s,a) + alpha * (recompensa + gamma * maior Q(s') - Q(s,a))
```

Com alpha = 0.2, gamma = 0.9 e epsilon começando em 0.02 e caindo 5% por partida. O dino só decide quando está no chão.

Fizemos três versões mudando o que a IA enxerga, todas com uns 36 minutos de treino:

| Versão | O que enxerga | Situações na tabela | Média no teste (10 partidas) |
|---|---|---|---|
| exp1 | distância | 16 | 849 pontos |
| exp2 | distância + velocidade | 80 | 694 pontos |
| exp3 | distância + velocidade + tipo do obstáculo | 207 | 573 pontos |

O que a gente aprendeu nessa fase:

- O exp1 descobriu sozinho que tem que pular quando o obstáculo está entre 60 e 99 px.
- Mais informação deixou a tabela maior, e com o mesmo tempo de treino ela ficou com buracos. O exp3 nunca testou pular em 151 das 207 situações. A tabela não generaliza: o que ela aprende numa situação não vale pra outra parecida.
- Sem saber a altura do obstáculo, o exp1 pula no pássaro alto e bate. Pro pássaro no meio, agachar parecia o caminho.

Isso levou à fase 2: uma rede neural, que generaliza pra situações parecidas, e a ação de agachar.

## Fase 2: neuroevolução com TensorFlow (nada, pular e agachar)

Cada dino tem uma rede neural pequena montada no TensorFlow/Keras:

- 6 entradas: distância até o obstáculo, largura, altura (yPos) e altura do desenho do obstáculo, velocidade e altura do dino, todas normalizadas
- 16 neurônios na camada escondida (ReLU)
- 3 saídas: nada, pular e agachar. O dino faz a ação com o maior valor

Os pesos da rede mudam por um algoritmo genético (não tem backpropagation):

1. Vários dinos jogam juntos na mesma partida, dentro do próprio jogo do Chrome, cada um com a sua rede e a colisão original do jogo.
2. Quando todos batem (ou passam 2 minutos), cada dino recebe uma nota (fitness): obstáculos passados x 1000 + pontos.
3. O melhor dino de todas as gerações passa igual pra próxima. Os outros viram cópias dele com mutação: cada peso tem 15% de chance de levar um ruído aleatório (desvio 0.3).
4. Repete por várias gerações.

O TensorFlow monta, executa, salva e carrega a rede (`resultados/ga/melhor_modelo.keras`), e quem ajusta os pesos é a seleção com mutação.

Com janela, o treino mostra um painel com a geração, quantos dinos estão vivos, a rede neural do líder acendendo e um gráfico de obstáculos por geração.

## Resultados

Todos validados no jogo original, sem nenhuma mudança na velocidade, com limite de 2 minutos por partida (em 2 minutos o jogo chega na velocidade máxima).

| Modelo | Média de pontos | Aguentou os 2 min |
|---|---|---|
| Fase 1, exp1 (Q-Learning, só pula) | 849 | 1 de 10 |
| Fase 2, primeiro treino (velocidade em vaivém) | 1450 | 8 de 10 |
| Fase 2, segundo treino (jogo original, 2 min por geração) | 292 | 0 de 10 |

O primeiro treino teve 50 dinos e 2h36. O segundo teve 30 dinos e 26 minutos, então a comparação entre os dois não é justa no tempo de treino. Outra hipótese pro segundo ter ido pior: com o vaivém a velocidade volta pra 6, então cada geração passa por mais obstáculos e o algoritmo tem mais informação pra escolher o melhor. O melhor modelo é o do primeiro treino, em `resultados/ga_vaivem` (`python validar.py 10 ga_vaivem`).

O modelo pode agachar, mas aprendeu a pular tudo. Contamos as decisões dele numa partida de 2 minutos (113 obstáculos) com o obstáculo a menos de 100 px:

| Obstáculo perto | Pulou | Nada | Agachou |
|---|---|---|---|
| Pássaro alto | 6 | 1 | 0 |
| Pássaro no meio | 4 | 1 | 0 |
| Pássaro baixo | 3 | 0 | 0 |
| Cacto | 28 | 30 | 0 |

Ele só agachou 19 vezes, sempre com o obstáculo longe, onde não muda nada. Dá pra passar o pássaro no meio pulando na hora certa, a nota é a mesma pra quem passa pulando ou agachado, e esse pássaro é raro (só depois da velocidade 8,5). Então uma rede que aprendesse a agachar quase nunca teria vantagem na seleção.

Gráficos em `graficos/` (fase 2) e `fase1_qlearning/graficos/` (fase 1).

## Problemas que apareceram no caminho

- O `chrome://dino` sempre dá erro de "sem internet" no Selenium. É só ignorar o erro que o jogo abre normal.
- Nos tutoriais antigos o jogo é acessado por `Runner.instance_`, que não existe mais no Chrome 157. Agora é `Runner.getInstance()`.
- Às vezes o jogo roda duas atualizações por frame e a velocidade sobe em dobro. Na primeira partida isso sempre acontece, e resolvemos forçando um game over no começo. Voltou em algumas partidas quando o PC suspendeu e quando abrimos outra janela do Chrome. Só percebemos calculando as atualizações por segundo de cada partida (o normal é 60). Na validação da fase 2, as duas partidas que falharam foram justamente as duas em que isso aconteceu.
- O jogo pausa quando a janela perde o foco. O treino roda sem janela, e com janela usamos um comando do DevTools que faz a página achar que está sempre em foco.
- Na fase 1, a ação aleatória (epsilon) era sorteada várias vezes por segundo, então parte das mortes no treino foi sorteio. Por isso comparamos as versões pelo teste.
- No primeiro treino da fase 2 a velocidade ia até 13 e voltava pra 6, então o modelo treinava num jogo diferente do original. Além disso, o melhor de uma geração às vezes ia muito mal na seguinte (967 obstáculos numa geração, 1 algumas depois). Dois motivos: a nota tem muita sorte (com 50 dinos vivos, chamar as 50 redes leva uns 64 ms, então eles reagem mais devagar no começo de cada geração), e só o melhor da geração passava adiante, então uma rede boa que dava azar se perdia. No segundo treino a velocidade ficou igual à do jogo original, cada geração foi até 2 minutos e passou adiante o melhor de todas as gerações. O resultado ficou pior (ver Resultados). O vaivém continua disponível com `--vaivem`.

## Arquivos

Fase 2 (raiz):

- `dino.py`: abre o Chrome, lê o jogo, coloca vários dinos na mesma partida e desenha o painel
- `agente.py`: a rede neural (TensorFlow/Keras) e o algoritmo genético
- `estados.py`: transforma o que foi lido do jogo nas 6 entradas da rede
- `treinar.py`: treina a população e salva o melhor modelo
- `validar.py`: o melhor dino joga sozinho no jogo original e salva `validacao.csv`
- `grafico.py`: gráfico do treino

Fase 1 (`fase1_qlearning/`): `dino.py`, `agente.py` (tabela Q), `estados.py`, `treinar.py`, `jogar.py` e `grafico.py`.

## Referências e o que foi feito pela dupla

- Vídeo "Inteligência Artificial destruindo no dinossauro da Google! (Rede Neural)", do canal Universo Programado (https://youtu.be/NZlIYr1slAk): usamos como base pra ideia da fase 2, de rede neural com algoritmo genético e vários dinos jogando ao mesmo tempo.
- O jogo é o original do Chrome (`chrome://dino`). A fórmula do Q-Learning e a ideia de neuroevolução são conhecidas.
- Feito pela dupla: a leitura do jogo pelo Selenium, as duas IAs em Python (tabela Q e população de redes no TensorFlow), colocar vários dinos dentro do jogo do próprio Chrome, o painel ao vivo, os experimentos, os testes e as correções que aparecem em "Problemas".

## Próximos passos

- Aumentar o limite de tempo no treino e na validação (por exemplo 5 minutos), pra diferenciar os dinos que já aguentam os 2 minutos
- Calcular a rede no numpy durante o treino, pra todos os dinos reagirem rápido mesmo com a população inteira viva
- Detectar e descartar sozinho as partidas em que a velocidade dobra
- Dar nota extra por passar agachado, pra ele aprender a usar o agachar
