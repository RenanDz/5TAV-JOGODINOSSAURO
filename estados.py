# Extracao e normalizacao do estado do jogo para a rede neural (TensorFlow).

import numpy as np

TAMANHO_ESTADO = 6


def _eh_passaro(info):
    return str(info.get("tipo", "")).lower() == "pterodactyl"


def tipo_obstaculo(info):
    # 0 = cacto, 1 = passaro baixo, 2 = passaro no meio, 3 = passaro alto
    # "altura" e o yPos do jogo, que cresce pra baixo (100 = baixo, 50 = alto)
    if not _eh_passaro(info):
        return 0
    if info["altura"] >= 100:
        return 1
    if info["altura"] >= 75:
        return 2
    return 3


def nome_obstaculo(info):
    nomes = ["cacto", "passaro baixo", "passaro meio", "passaro alto"]
    return nomes[tipo_obstaculo(info)]


def vetor_estado(info):
    """Retorna vetor float32 normalizado de tamanho 6 para entrada da rede."""
    tem_obs = bool(info.get("tem_obstaculo", False))
    dist_norm = float(np.clip(info["distancia"] / 600.0, -0.2, 1.0)) if tem_obs else 1.0
    largura_norm = float(info["largura"]) / 100.0 if tem_obs else 0.0
    altura_norm = float(info["altura"]) / 150.0 if tem_obs else 0.0
    comprimento_norm = float(info.get("comprimento", 0.0)) / 100.0 if tem_obs else 0.0
    vel_norm = float(np.clip((info["velocidade"] - 6.0) / 7.0, 0.0, 1.5))
    dino_y_norm = float(info.get("dino_y", 93.0)) / 100.0

    return np.array(
        [dist_norm, largura_norm, altura_norm, comprimento_norm, vel_norm, dino_y_norm],
        dtype=np.float32,
    )
