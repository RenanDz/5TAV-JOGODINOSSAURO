# Treina uma populacao de dinossauros em paralelo no chrome://dino oficial
# usando Neuroevolucao (Algoritmo Genetico + TensorFlow), HUD dinamica
# e grafico SVG ao vivo embutido na tela (X = geracao, Y = obstaculos passados).
#
# Uso:
#   python treinar.py [geracoes=30] [n_dinos=30] [--headless] [--vaivem] [--demo]
#
# --demo e pra apresentacao: salva em resultados/demo e nao mexe nos treinos.
#
# Por padrao o jogo fica igual ao original e cada geracao vai ate 2 min
# (mesmo limite da validacao). --vaivem liga o jeito antigo: a velocidade
# sobe ate 13 e volta pra 6, sem limite de tempo.

import csv
import os
import sys
import time

from agente import PopulacaoGA
from dino import JogoDino
from estados import vetor_estado
from grafico import gerar_grafico_csv

TEMPO_MAXIMO_GERACAO = 120  # segundos, igual a validacao


def parse_args(argv):
    geracoes = 30
    n_dinos = 30
    headless = False
    vaivem = False
    demo = False
    nums = []
    for arg in argv:
        if arg == "--headless":
            headless = True
        elif arg == "--vaivem":
            vaivem = True
        elif arg == "--demo":
            demo = True
        else:
            nums.append(int(arg))
    if len(nums) >= 1:
        geracoes = nums[0]
    if len(nums) >= 2:
        n_dinos = nums[1]
    return geracoes, n_dinos, headless, vaivem, demo


def main():
    total_geracoes, n_dinos, headless, vaivem, demo = parse_args(sys.argv[1:])
    pasta = os.path.join("resultados", "ga")
    grafico_png = os.path.join("graficos", "treino_ga.png")
    if demo:
        pasta = os.path.join("resultados", "demo")
        grafico_png = os.path.join(pasta, "treino_demo.png")
    os.makedirs(pasta, exist_ok=True)

    populacao = PopulacaoGA(n_dinos=n_dinos)
    jogo = JogoDino(mostrar_tela=not headless, n_dinos=n_dinos, oscilar_velocidade=vaivem)

    csv_path = os.path.join(pasta, "treino.csv")
    arquivo = open(csv_path, "w", newline="")
    csv_treino = csv.writer(arquivo)
    csv_treino.writerow([
        "geracao", "melhor_obstaculos", "media_obstaculos",
        "melhor_pontos", "velocidade", "segundos",
    ])
    arquivo.flush()

    melhor_historico = -1
    geracoes_hist = []
    melhores_hist = []
    medias_hist = []
    print(f"Treinando {n_dinos} dinos por {total_geracoes} geracoes (headless={headless})")

    try:
        for geracao in range(1, total_geracoes + 1):
            inicio = time.time()

            while True:
                time.sleep(0.02)
                pop_info = jogo.ler_populacao()

                if pop_info["todos_mortos"]:
                    break
                if not vaivem and time.time() - inicio > TEMPO_MAXIMO_GERACAO:
                    break

                def _estado_dino(d):
                    return vetor_estado({
                        "tem_obstaculo": pop_info["tem_obstaculo"],
                        "distancia": pop_info["distancia"],
                        "largura": pop_info["largura"],
                        "altura": pop_info["altura"],
                        "comprimento": pop_info["comprimento"],
                        "tipo": pop_info["tipo"],
                        "velocidade": pop_info["velocidade"],
                        "dino_y": d["dino_y"],
                    })

                estados = [
                    None if (not d["vivo"] or d["pulando"]) else _estado_dino(d)
                    for d in pop_info["dinos"]
                ]

                acoes, _ = populacao.escolher_acoes(estados)
                jogo.aplicar_acoes_populacao(acoes)

                idx_lider = pop_info["idx_lider"]
                if not headless and idx_lider >= 0:
                    lider = pop_info["dinos"][idx_lider]
                    estado_lider = estados[idx_lider]
                    if estado_lider is None:
                        estado_lider = _estado_dino(lider)
                    oculta, saidas_lider, w1, w2 = populacao.individuos[idx_lider].ativacoes(estado_lider)
                    acao_lider = int(saidas_lider.argmax()) if lider["pulando"] else acoes[idx_lider]
                    jogo.atualizar_hud({
                        "cabecalho": f"Geração: {geracao}/{total_geracoes}",
                        "vivos": f"{pop_info['vivos']}/{n_dinos}",
                        "velocidade": pop_info["velocidade"],
                        "recorde": max(0, melhor_historico),
                        "obstaculos": pop_info["obstaculos_passados"],
                        "pontos": pop_info["pontos"],
                    })
                    valores_brutos = [
                        pop_info["distancia"],
                        pop_info["largura"],
                        pop_info["altura"],
                        pop_info["comprimento"],
                        pop_info["velocidade"],
                        lider["dino_y"],
                    ]
                    jogo.atualizar_rede(
                        estado_lider, valores_brutos, oculta, saidas_lider, acao_lider, w1, w2
                    )

            dinos = pop_info["dinos"]
            fitness = [d["obstaculos"] * 1000 + d["pontos"] for d in dinos]
            idx_melhor = max(range(n_dinos), key=lambda i: fitness[i])
            melhor_obs = max(d["obstaculos"] for d in dinos)
            media_obs = sum(d["obstaculos"] for d in dinos) / n_dinos
            melhor_pontos = max(d["pontos"] for d in dinos)
            segundos = round(time.time() - inicio, 1)

            if melhor_obs >= melhor_historico:
                melhor_historico = melhor_obs
                populacao.salvar_melhor(pasta, idx_melhor, geracao, melhor_obs)

            populacao.evoluir(fitness)

            csv_treino.writerow([
                geracao, melhor_obs, round(media_obs, 2),
                melhor_pontos, round(pop_info["velocidade"], 2), segundos,
            ])
            arquivo.flush()
            print(
                f"geracao {geracao:3d} | melhor_obs {melhor_obs:3d} | media_obs {media_obs:5.2f} | "
                f"pontos {melhor_pontos:5d} | vel {pop_info['velocidade']:5.2f} | {segundos}s"
            )

            geracoes_hist.append(geracao)
            melhores_hist.append(melhor_obs)
            medias_hist.append(media_obs)
            if not headless:
                jogo.atualizar_grafico(geracoes_hist, melhores_hist, medias_hist)

            jogo.reiniciar_populacao()

    except KeyboardInterrupt:
        print("\nTreino interrompido pelo usuario. Salvando grafico...")
    finally:
        arquivo.close()
        jogo.fechar()
        gerar_grafico_csv(csv_path, grafico_png)
        print("Fim do treino")


if __name__ == "__main__":
    main()
