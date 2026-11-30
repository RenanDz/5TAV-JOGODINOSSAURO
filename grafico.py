# Geracao do grafico de evolucao (X = geracao, Y = obstaculos passados)
# em PNG usando backend Agg (sem abrir janela GUI que trava o loop).
# Uso standalone: python grafico.py

import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def gerar_grafico_csv(csv_path="resultados/ga/treino.csv", saida="graficos/treino_ga.png"):
    if not os.path.exists(csv_path):
        print(f"Arquivo nao encontrado: {csv_path}")
        return False

    with open(csv_path, newline="") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        print("CSV de treino esta vazio.")
        return False

    geracoes = [int(l["geracao"]) for l in linhas]
    melhores = [int(l["melhor_obstaculos"]) for l in linhas]
    medias = [float(l["media_obstaculos"]) for l in linhas]

    os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
    plt.figure(figsize=(10, 5.2))
    plt.plot(geracoes, melhores, color="tab:green", marker="o", markersize=4,
             linewidth=2.2, label="Melhor da geração")
    plt.plot(geracoes, medias, color="tab:blue", linestyle="--",
             linewidth=1.8, label="Média da população")
    plt.title("Neuroevolução: Obstáculos passados por geração")
    plt.xlabel("Geração")
    plt.ylabel("Obstáculos passados")
    plt.grid(alpha=0.3)
    plt.legend(loc="upper left")
    plt.tight_layout()
    plt.savefig(saida, dpi=150)
    plt.close()
    print(f"Salvo em {saida}")
    return True


if __name__ == "__main__":
    if not gerar_grafico_csv():
        sys.exit(1)
