# Menu da demonstracao: 3 botoes, sem precisar digitar comando no terminal.
# Abre com dois cliques no DEMO.bat.
# Enquanto uma demo roda os botoes ficam travados, pra nunca ter duas
# janelas do jogo abertas ao mesmo tempo (isso ja fez a velocidade dobrar).

import os
import subprocess
import sys
import tkinter as tk

PASTA = os.path.dirname(os.path.abspath(__file__))

DEMOS = [
    ("1. Fase 1 aprendendo do zero",
     "Q-Learning, tabela zerada, 8 partidas (uns 2 min)",
     os.path.join(PASTA, "fase1_qlearning"), ["treinar.py", "exp1", "8", "tela"]),
    ("2. Fase 2 treinando",
     "30 dinos com a rede acendendo, 5 geracoes (uns 1 a 2 min)",
     PASTA, ["treinar.py", "5", "30", "--demo"]),
    ("3. Fase 2 modelo pronto",
     "O melhor dino no jogo original, 2 partidas (ate 4 min)",
     PASTA, ["validar.py", "2", "ga_vaivem"]),
]

processo = None


def rodar(pasta, args):
    global processo
    if processo is not None and processo.poll() is None:
        return
    processo = subprocess.Popen([sys.executable] + args, cwd=pasta)
    travar(True)
    janela.after(1000, conferir)


def conferir():
    if processo.poll() is None:
        janela.after(1000, conferir)
    else:
        travar(False)


def travar(rodando):
    for b in botoes:
        b.config(state="disabled" if rodando else "normal")
    aviso.config(text="Rodando... espera a janela do jogo fechar" if rodando else "Escolha uma demonstracao")


janela = tk.Tk()
janela.title("Demo - IA no Chrome Dino")
janela.configure(bg="#1F2328", padx=30, pady=24)

tk.Label(janela, text="IA no Chrome Dino", font=("Segoe UI", 20, "bold"),
         fg="#F2F1EC", bg="#1F2328").pack(anchor="w")
aviso = tk.Label(janela, text="Escolha uma demonstracao", font=("Segoe UI", 12),
                 fg="#F29A4A", bg="#1F2328")
aviso.pack(anchor="w", pady=(0, 16))

botoes = []
for titulo, explicacao, pasta, args in DEMOS:
    b = tk.Button(janela, text=titulo, font=("Segoe UI", 15, "bold"), width=32, anchor="w",
                  padx=14, pady=8, command=lambda p=pasta, a=args: rodar(p, a))
    b.pack(anchor="w", pady=(10, 0))
    botoes.append(b)
    tk.Label(janela, text=explicacao, font=("Segoe UI", 11), fg="#C9CDD3",
             bg="#1F2328").pack(anchor="w", padx=4)

janela.mainloop()
