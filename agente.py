# Neuroevolucao (Algoritmo Genético + TensorFlow/Keras) para 3 acoes:
# 0 = nada, 1 = pular, 2 = agachar.

import json
import os

import numpy as np
import tensorflow as tf

from estados import TAMANHO_ESTADO

ACOES = ["nada", "pular", "agachar"]


def _criar_modelo(tamanho_estado=TAMANHO_ESTADO, n_acoes=len(ACOES)):
    return tf.keras.Sequential([
        tf.keras.Input(shape=(tamanho_estado,)),
        tf.keras.layers.Dense(16, activation="relu"),
        tf.keras.layers.Dense(n_acoes, activation="linear"),
    ])


class RedeDino:
    """Rede neural TensorFlow/Keras de um dinossauro."""

    def __init__(self, tamanho_estado=TAMANHO_ESTADO, n_acoes=len(ACOES), modelo=None):
        self.tamanho_estado = tamanho_estado
        self.n_acoes = n_acoes
        self.modelo = modelo if modelo is not None else _criar_modelo(tamanho_estado, n_acoes)

    def prever(self, estado):
        x = tf.convert_to_tensor(estado[None, :], dtype=tf.float32)
        return self.modelo(x, training=False).numpy()[0]

    def escolher_acao(self, estado):
        saidas = self.prever(estado)
        acao = int(np.argmax(saidas))
        return acao, saidas

    def ativacoes(self, estado):
        """Retorna (oculta, saida, w1, w2) para visualizacao da rede neural."""
        x = tf.convert_to_tensor(estado[None, :], dtype=tf.float32)
        h = self.modelo.layers[0](x, training=False)
        y = self.modelo.layers[1](h, training=False)
        w1 = self.modelo.layers[0].get_weights()[0]
        w2 = self.modelo.layers[1].get_weights()[0]
        return h.numpy()[0], y.numpy()[0], w1, w2

    def get_weights(self):
        return [np.copy(w) for w in self.modelo.get_weights()]

    def set_weights(self, pesos):
        self.modelo.set_weights([np.copy(w) for w in pesos])

    def salvar(self, caminho):
        os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
        self.modelo.save(caminho)

    @classmethod
    def carregar(cls, caminho):
        modelo = tf.keras.models.load_model(caminho)
        return cls(modelo=modelo)


class PopulacaoGA:
    """Populacao de redes neurais evoluidas por Algoritmo Genetico."""

    def __init__(
        self,
        n_dinos=30,
        taxa_mutacao=0.15,
        forca_mutacao=0.3,
        elitismo=1,
    ):
        self.n_dinos = n_dinos
        self.taxa_mutacao = taxa_mutacao
        self.forca_mutacao = forca_mutacao
        self.elitismo = 1
        self.individuos = [RedeDino() for _ in range(n_dinos)]
        # melhor rede de todas as geracoes (nao so da ultima)
        self.melhor_pesos = None
        self.melhor_fitness = -1

    def escolher_acoes(self, estados_por_dino):
        acoes = []
        saidas = []
        zeros = np.zeros(len(ACOES), dtype=np.float32)
        for idx, estado in enumerate(estados_por_dino):
            if estado is None:
                acoes.append(0)
                saidas.append(zeros)
            else:
                acao, s = self.individuos[idx].escolher_acao(estado)
                acoes.append(acao)
                saidas.append(s)
        return acoes, saidas

    def _mutacionar(self, pesos):
        novos = []
        for w in pesos:
            mascara = np.random.random(w.shape) < self.taxa_mutacao
            ruido = np.random.normal(0.0, self.forca_mutacao, size=w.shape).astype(np.float32)
            novos.append(w + mascara * ruido)
        return novos

    def evoluir(self, fitness_list):
        idx_melhor = max(range(self.n_dinos), key=lambda i: fitness_list[i])

        # Guarda o melhor de todos. Antes era so o melhor da geracao, e quando a
        # rede boa dava azar numa geracao uma pior tomava o lugar e ela se perdia.
        if fitness_list[idx_melhor] >= self.melhor_fitness:
            self.melhor_fitness = fitness_list[idx_melhor]
            self.melhor_pesos = self.individuos[idx_melhor].get_weights()
        melhor_pesos = self.melhor_pesos

        novos_pesos = [[np.copy(w) for w in melhor_pesos]]
        for _ in range(1, self.n_dinos):
            novos_pesos.append(self._mutacionar(melhor_pesos))

        for i, pesos in enumerate(novos_pesos):
            self.individuos[i].set_weights(pesos)

        return idx_melhor

    def salvar_melhor(self, pasta, idx_melhor, geracao, melhor_obs):
        os.makedirs(pasta, exist_ok=True)
        self.individuos[idx_melhor].salvar(os.path.join(pasta, "melhor_modelo.keras"))
        meta = {
            "geracao": int(geracao),
            "melhor_obstaculos": int(melhor_obs),
            "n_dinos": int(self.n_dinos),
        }
        with open(os.path.join(pasta, "meta.json"), "w") as f:
            json.dump(meta, f, indent=2)

    @staticmethod
    def carregar_melhor(pasta):
        return RedeDino.carregar(os.path.join(pasta, "melhor_modelo.keras"))
