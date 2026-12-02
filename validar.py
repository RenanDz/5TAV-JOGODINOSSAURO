# Valida o melhor dinossauro treinado jogando o chrome://dino oficial (1 dino nativo)
# com HUD dinamica mostrando entradas, saidas da rede TensorFlow e acao ativa.
#
# Uso:
#   python validar.py [partidas=5] [--headless] [pasta=ga]
#   ex: python validar.py 10 --headless ga_vaivem  (valida o modelo antigo)

import csv
import os
import sys
import time

from agente import PopulacaoGA
from dino import JogoDino
from estados import nome_obstaculo, vetor_estado

# mesmo limite do teste da fase 1 (Q-Learning), pra dar pra comparar
TEMPO_MAXIMO = 120


def parse_args(argv):
    partidas = 5
    headless = False
    nome_pasta = "ga"
    for arg in argv:
        if arg == "--headless":
            headless = True
        elif arg.isdigit():
            partidas = int(arg)
        else:
            nome_pasta = arg
    return partidas, headless, nome_pasta


def main():
    partidas, headless, nome_pasta = parse_args(sys.argv[1:])
    pasta = os.path.join("resultados", nome_pasta)
    modelo_path = os.path.join(pasta, "melhor_modelo.keras")
    if not os.path.exists(modelo_path):
        print(f"Modelo nao encontrado em {modelo_path}. Rode treinar.py antes.")
        sys.exit(1)

    rede = PopulacaoGA.carregar_melhor(pasta)
    jogo = JogoDino(mostrar_tela=not headless, n_dinos=1)
    resultados = []

    # so salva o csv no teste sem janela. Com janela e demonstracao,
    # pra nao apagar o resultado da validacao oficial.
    salvar = headless
    if salvar:
        arquivo = open(os.path.join(pasta, "validacao.csv"), "w", newline="")
        saida = csv.writer(arquivo)
        saida.writerow(["partida", "obstaculos", "pontos", "velocidade", "bateu_em", "segundos"])

    try:
        for partida in range(1, partidas + 1):
            inicio = time.time()
            while True:
                time.sleep(0.02)
                info = jogo.ler()

                if info["bateu"] or time.time() - inicio > TEMPO_MAXIMO:
                    break

                estado = vetor_estado(info)
                if not headless:
                    oculta, saidas, w1, w2 = rede.ativacoes(estado)
                    acao = int(saidas.argmax())
                    if not info["pulando"]:
                        jogo.aplicar_acao(acao)
                    jogo.atualizar_hud({
                        "cabecalho": f"Validação: {partida}/{partidas}",
                        "velocidade": info["velocidade"],
                        "obstaculos": info["obstaculos_passados"],
                        "pontos": info["pontos"],
                    })
                    valores_brutos = [
                        info["distancia"],
                        info["largura"],
                        info["altura"],
                        info["comprimento"],
                        info["velocidade"],
                        info["dino_y"],
                    ]
                    jogo.atualizar_rede(
                        estado, valores_brutos, oculta, saidas, acao, w1, w2
                    )
                elif not info["pulando"]:
                    acao, _ = rede.escolher_acao(estado)
                    jogo.aplicar_acao(acao)

            bateu_em = nome_obstaculo(info) if info["bateu"] else "nao bateu"
            obs_final = info["obstaculos_passados"]
            resultados.append((obs_final, info["pontos"], bateu_em))
            if salvar:
                saida.writerow([partida, obs_final, info["pontos"], round(info["velocidade"], 2),
                                bateu_em, round(time.time() - inicio, 1)])
                arquivo.flush()
            print(
                f"partida {partida}/{partidas} | obstaculos {obs_final:3d} | "
                f"pontos {info['pontos']:5d} | bateu em: {bateu_em}"
            )

            if not headless:
                time.sleep(1.5)
            jogo.reiniciar()
    finally:
        if salvar:
            arquivo.close()
        jogo.fechar()

    if resultados:
        obs = [r[0] for r in resultados]
        pts = [r[1] for r in resultados]
        print(
            f"\nResumo validacao ({len(resultados)} partidas): "
            f"media obs = {sum(obs) / len(obs):.1f} | max obs = {max(obs)} | min obs = {min(obs)} | "
            f"media pontos = {sum(pts) / len(pts):.0f}"
        )


if __name__ == "__main__":
    main()
