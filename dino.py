# Parte que conversa com o jogo do dinossauro do Chrome (chrome://dino).
# Suporta:
# - Modo populacao (n_dinos > 1): varios Trex simultaneos no mesmo Runner oficial.
# - Modo validacao (n_dinos == 1): 1 Trex oficial com fisica/colisao nativas.

import shutil
import time

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys

LER_JOGO = """
var jogo = Runner.getInstance();
var dino = jogo.tRex;

if (jogo.paused && !jogo.crashed) {
    jogo.play();
}

if (typeof jogo.__obstaculosPassados !== 'number') {
    jogo.__obstaculosPassados = 0;
}

var frente_dino = dino.xPos + dino.config.width;
var obst = null;

for (var i = 0; i < jogo.horizon.obstacles.length; i++) {
    var o = jogo.horizon.obstacles[i];
    if (o.xPos + o.width > dino.xPos) {
        obst = o;
        break;
    }
}

return {
    bateu: jogo.crashed,
    pontos: jogo.distanceMeter.getActualDistance(jogo.distanceRan),
    velocidade: jogo.currentSpeed,
    pulando: dino.jumping,
    agachando: dino.ducking,
    dino_y: dino.yPos,
    obstaculos_passados: jogo.__obstaculosPassados,
    tem_obstaculo: obst !== null,
    distancia: obst ? obst.xPos - frente_dino : 999,
    largura: obst ? obst.width : 0,
    altura: obst ? obst.yPos : 0,
    comprimento: obst && obst.typeConfig ? obst.typeConfig.height : 0,
    tipo: obst ? obst.typeConfig.type : ""
};
"""

INSTALAR_HOOK_JS = """
var r = Runner.getInstance();
var n = arguments[0];
var dinoX = r.tRex.xPos || 24;

r.__multiAtivo = n > 1;
r.__oscilarVel = arguments[1];
r.__dinoX = dinoX;
r.__obstaculosPassados = 0;
r.__todosMortos = false;
r.__dirVel = 1;

var origUpdate = r.__origUpdate || r.update.bind(r);
var origCheck = r.__origCheck || r.checkForCollision.bind(r);
r.__origUpdate = origUpdate;
r.__origCheck = origCheck;

if (n > 1) {
    var TrexCtor = r.tRex.constructor;
    r.checkForCollision = function(obs, trex) {
        if (trex === r.tRex) {
            return false;
        }
        return origCheck(obs, trex);
    };

    r.__dinos = [];
    for (var i = 0; i < n; i++) {
        var d = new TrexCtor(r.canvas, r.tRex.spritePos, r.tRex.resourceProvider);
        d.xInitialPos = dinoX;
        d.xPos = dinoX;
        d.reset();
        d.__vivo = true;
        d.__obstaculos = 0;
        d.__pontos = 0;
        d.__filtro = 'sepia(1) saturate(6) hue-rotate(' + Math.round((i * 360) / n) + 'deg)';
        r.__dinos.push(d);
    }

    r.tRex.xInitialPos = -999;
    r.tRex.xPos = -999;
}

if (!r.__hookInstalado) {
    r.__hookInstalado = true;
    r.update = function() {
        var prevTime = r.time || performance.now();
        var prevObs = r.horizon.obstacles.slice();
        var velAntes = r.currentSpeed;
        origUpdate();

        if (r.playing && !r.crashed) {
            // vaivem de velocidade (sobe ate 13 e volta pra 6). Desligado por padrao,
            // ai o jogo fica igual ao original. So liga no treino com --vaivem.
            if (!r.__oscilarVel) {
                r.__dirVel = 1;
            } else if (r.__dirVel === 1 && r.currentSpeed >= r.config.maxSpeed) {
                r.__dirVel = -1;
            } else if (r.__dirVel === -1) {
                r.currentSpeed = Math.max(r.config.speed, velAntes - r.config.acceleration);
                if (r.currentSpeed <= r.config.speed) {
                    r.__dirVel = 1;
                }
            }
            var refX = r.__multiAtivo ? r.__dinoX : r.tRex.xPos;
            for (var k = 0; k < prevObs.length; k++) {
                var po = prevObs[k];
                if (!po.__contado && (po.xPos + po.width <= refX || r.horizon.obstacles.indexOf(po) === -1)) {
                    po.__contado = true;
                    r.__obstaculosPassados += 1;
                }
            }
            for (var j = 0; j < r.horizon.obstacles.length; j++) {
                var o = r.horizon.obstacles[j];
                if (!o.__contado && (o.xPos + o.width <= refX)) {
                    o.__contado = true;
                    r.__obstaculosPassados += 1;
                }
            }
        }

        if (!r.__multiAtivo || !r.playing || r.crashed) {
            return;
        }
        var dt = Math.max(0, (r.time || prevTime) - prevTime);
        var hasObstacles = r.runningTime > r.config.clearTime;
        var firstObs = r.horizon.obstacles[0] || null;
        var pontosAtuais = r.distanceMeter.getActualDistance(r.distanceRan);

        var vivos = 0;
        for (var i = 0; i < r.__dinos.length; i++) {
            var d = r.__dinos[i];
            if (!d.__vivo) {
                continue;
            }
            if (d.jumping) {
                d.updateJump(dt);
            }
            if (hasObstacles && firstObs && origCheck(firstObs, d)) {
                d.__vivo = false;
                d.__obstaculos = r.__obstaculosPassados;
                d.__pontos = pontosAtuais;
                continue;
            }
            r.canvasCtx.filter = d.__filtro;
            r.canvasCtx.globalAlpha = vivos === 0 ? 0.95 : 0.65;
            d.update(dt);
            vivos++;
        }
        r.canvasCtx.filter = 'none';
        r.canvasCtx.globalAlpha = 1;

        if (vivos === 0) {
            r.__todosMortos = true;
            r.gameOver();
        }
    };
}
"""

LER_POPULACAO_JS = """
var r = Runner.getInstance();
if (r.paused && !r.crashed && !r.__todosMortos) {
    r.play();
}

var obst = null;
for (var i = 0; i < r.horizon.obstacles.length; i++) {
    var o = r.horizon.obstacles[i];
    if (o.xPos + o.width > r.__dinoX) {
        obst = o;
        break;
    }
}

var estadosDinos = [];
var vivos = 0;
var idxLider = -1;
for (var i = 0; i < r.__dinos.length; i++) {
    var d = r.__dinos[i];
    if (d.__vivo) {
        vivos++;
        if (idxLider === -1) {
            idxLider = i;
        }
    }
    estadosDinos.push({
        vivo: d.__vivo,
        pulando: d.jumping,
        agachando: d.ducking,
        dino_y: d.yPos,
        obstaculos: d.__vivo ? r.__obstaculosPassados : d.__obstaculos,
        pontos: d.__vivo ? r.distanceMeter.getActualDistance(r.distanceRan) : d.__pontos
    });
}

var frente = r.__dinoX + (r.__dinos[0] ? r.__dinos[0].config.width : 44);
return {
    todos_mortos: r.__todosMortos || vivos === 0,
    vivos: vivos,
    idx_lider: idxLider,
    velocidade: r.currentSpeed,
    pontos: r.distanceMeter.getActualDistance(r.distanceRan),
    obstaculos_passados: r.__obstaculosPassados,
    tem_obstaculo: obst !== null,
    distancia: obst ? obst.xPos - frente : 999,
    largura: obst ? obst.width : 0,
    altura: obst ? obst.yPos : 0,
    comprimento: obst && obst.typeConfig ? obst.typeConfig.height : 0,
    tipo: obst ? obst.typeConfig.type : "",
    dinos: estadosDinos
};
"""

APLICAR_ACOES_POP_JS = """
var r = Runner.getInstance();
var acoes = arguments[0];
var dinos = r.__dinos;
var speed = r.currentSpeed;

for (var i = 0; i < dinos.length; i++) {
    var d = dinos[i];
    if (!d.__vivo || d.jumping) {
        continue;
    }
    var acao = acoes[i];
    if (acao === 1) {
        if (d.ducking) {
            d.setDuck(false);
        }
        d.startJump(speed);
    } else if (acao === 2) {
        d.setDuck(true);
    } else if (d.ducking) {
        d.setDuck(false);
    }
}
"""

REINICIAR_POP_JS = """
var r = Runner.getInstance();
if (!r.crashed) {
    r.gameOver();
}
r.__obstaculosPassados = 0;
r.__todosMortos = false;
r.__dirVel = 1;
r.tRex.xInitialPos = -999;
r.tRex.xPos = -999;
for (var i = 0; i < r.__dinos.length; i++) {
    var d = r.__dinos[i];
    d.xInitialPos = r.__dinoX;
    d.xPos = r.__dinoX;
    d.reset();
    d.__vivo = true;
    d.__obstaculos = 0;
    d.__pontos = 0;
}
r.restart();
r.tRex.xInitialPos = -999;
r.tRex.xPos = -999;
"""

ATUALIZAR_CARD_JS = """
var painel = document.getElementById('painel-ia');
if (!painel) {
    painel = document.createElement('div');
    painel.id = 'painel-ia';
    painel.style.cssText = [
        'position:fixed',
        'bottom:12px',
        'left:12px',
        'right:12px',
        'z-index:99999',
        'display:flex',
        'justify-content:space-between',
        'align-items:flex-end',
        'gap:10px',
        'pointer-events:none'
    ].join(';');
    var ids = ['hud-ia', 'rede-ia', 'grafico-ia'];
    for (var i = 0; i < ids.length; i++) {
        var card = document.createElement('div');
        card.id = ids[i];
        card.style.cssText = [
            'flex:1 1 0',
            'min-width:0',
            'padding:8px 12px',
            'background:rgba(20, 24, 31, 0.92)',
            'color:#e6edf3',
            'border:1px solid #30363d',
            'border-radius:8px',
            'font:12px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace',
            'box-shadow:0 4px 14px rgba(0,0,0,0.28)',
            'display:none'
        ].join(';');
        painel.appendChild(card);
    }
    document.body.appendChild(painel);
}
var alvo = document.getElementById(arguments[0]);
if (alvo) {
    alvo.style.display = 'block';
    alvo.innerHTML = arguments[1];
}
"""

AJUSTAR_LAYOUT_JS = """
var r = Runner.getInstance();
if (r && r.containerEl) {
    r.setArcadeModeContainerScale = function() {};
    document.body.classList.remove('arcade-mode');
    var fixar = function() {
        document.body.classList.remove('arcade-mode');
        var c = r.containerEl;
        var esc = window.innerHeight >= 550 ? 1.35 : 1.0;
        c.style.setProperty('position', 'fixed', 'important');
        c.style.setProperty('top', '32px', 'important');
        c.style.setProperty('left', '50%', 'important');
        c.style.setProperty('transform-origin', 'top center', 'important');
        c.style.setProperty('margin', '0', 'important');
        c.style.setProperty('transform', 'translateX(-50%) scale(' + esc + ')', 'important');
        if (r.canvas) {
            r.canvas.style.imageRendering = 'pixelated';
        }
    };
    fixar();
    if (!window.__layoutAjustado) {
        window.__layoutAjustado = true;
        window.addEventListener('resize', function() {
            setTimeout(fixar, 50);
        });
    }
}
"""


def _encontrar_navegador():
    for nome in ("google-chrome", "chromium", "chromium-browser"):
        caminho = shutil.which(nome)
        if caminho:
            return caminho
    return None


class JogoDino:
    """Controla e le o estado do chrome://dino (1 dino ou populacao de N dinos)."""

    def __init__(self, mostrar_tela=True, n_dinos=1, oscilar_velocidade=False):
        self.n_dinos = n_dinos
        opcoes = webdriver.ChromeOptions()
        binario = _encontrar_navegador()
        if binario:
            opcoes.binary_location = binario

        if not mostrar_tela:
            opcoes.add_argument("--headless=new")
        opcoes.add_argument("--window-size=1280,760")
        opcoes.add_argument("--mute-audio")
        self.driver = webdriver.Chrome(options=opcoes)

        if mostrar_tela:
            self.driver.execute_cdp_cmd("Emulation.setFocusEmulationEnabled", {"enabled": True})

        try:
            self.driver.get("chrome://dino")
        except WebDriverException:
            pass
        time.sleep(1)

        self.apertar(Keys.SPACE)
        time.sleep(2)
        if mostrar_tela:
            self.driver.execute_script(AJUSTAR_LAYOUT_JS)
        self.reiniciar()
        self.driver.execute_script(INSTALAR_HOOK_JS, n_dinos, bool(oscilar_velocidade))

    def apertar(self, tecla):
        ActionChains(self.driver).send_keys(tecla).perform()

    def ler(self):
        info = self.driver.execute_script(LER_JOGO)
        while info is None:
            time.sleep(0.05)
            info = self.driver.execute_script(LER_JOGO)
        return info

    def pular(self):
        self.agachar(False)
        self.apertar(Keys.SPACE)

    def agachar(self, ativo: bool):
        self.driver.execute_script(
            "Runner.getInstance().tRex.setDuck(arguments[0]);",
            bool(ativo),
        )

    def aplicar_acao(self, acao: int):
        if acao == 1:
            self.pular()
        elif acao == 2:
            self.agachar(True)
        else:
            self.agachar(False)

    def reiniciar(self):
        crashed = self.driver.execute_script("return Runner.getInstance().crashed;")
        if not crashed:
            self.driver.execute_script("Runner.getInstance().gameOver();")
        time.sleep(0.3)
        self.driver.execute_script(
            "var r = Runner.getInstance();"
            "r.tRex.setDuck(false);"
            "r.__obstaculosPassados = 0;"
            "r.__dirVel = 1;"
            "r.restart();"
        )

    def ler_populacao(self):
        info = self.driver.execute_script(LER_POPULACAO_JS)
        while info is None:
            time.sleep(0.05)
            info = self.driver.execute_script(LER_POPULACAO_JS)
        return info

    def aplicar_acoes_populacao(self, acoes):
        self.driver.execute_script(APLICAR_ACOES_POP_JS, [int(a) for a in acoes])

    def reiniciar_populacao(self):
        time.sleep(0.25)
        # se a geracao acabou pelo limite de tempo o jogo ainda ta rodando.
        # Da o game over e espera um pouco antes de reiniciar, senao pode
        # sobrar uma atualizacao extra e a velocidade sobe em dobro.
        if not self.driver.execute_script("return Runner.getInstance().crashed;"):
            self.driver.execute_script("Runner.getInstance().gameOver();")
            time.sleep(0.3)
        self.driver.execute_script(REINICIAR_POP_JS)

    def atualizar_hud(self, dados_hud):
        """Renderiza HUD enxuta com metricas gerais da simulacao."""
        linhas = [
            f"<div style='color:#58a6ff;font-weight:bold;margin-bottom:4px;'>{dados_hud['cabecalho']}</div>"
        ]
        if "vivos" in dados_hud:
            linhas.append(f"<div>Vivos: <b>{dados_hud['vivos']}</b></div>")
        linhas.append(f"<div>Velocidade: <b>{dados_hud['velocidade']:.2f}</b></div>")
        if "recorde" in dados_hud:
            linhas.append(
                f"<div>Obstáculos Recorde: <b style='color:#58a6ff;'>{dados_hud['recorde']}</b></div>"
            )
        linhas.append(f"<div>Obstáculos Atual: <b>{dados_hud['obstaculos']}</b></div>")
        linhas.append(f"<div>Pontos Atual: <b>{dados_hud['pontos']}</b></div>")
        self.driver.execute_script(ATUALIZAR_CARD_JS, "hud-ia", "".join(linhas))

    def atualizar_grafico(self, geracoes, melhores, medias):
        """Renderiza grafico SVG ao vivo (X=geracao, Y=obstaculos) na tela do jogo."""
        if not geracoes:
            return

        largura, altura = 320, 145
        pad_l, pad_r, pad_t, pad_b = 34, 10, 12, 22
        plot_w = largura - pad_l - pad_r
        plot_h = altura - pad_t - pad_b

        max_y = max(1, max(melhores))
        n = len(geracoes)

        def pontos_svg(valores):
            pts = []
            for idx, val in enumerate(valores):
                x = pad_l + (plot_w / 2 if n == 1 else idx * plot_w / (n - 1))
                y = pad_t + plot_h - (val / max_y) * plot_h
                pts.append(f"{x:.1f},{y:.1f}")
            return " ".join(pts)

        pts_melhor = pontos_svg(melhores)
        pts_media = pontos_svg(medias)
        circulos = "".join(
            f"<circle cx='{p.split(',')[0]}' cy='{p.split(',')[1]}' r='2.5' fill='#3fb950'/>"
            for p in pts_melhor.split()
        )

        html = (
            "<div style='color:#58a6ff;font-weight:bold;margin-bottom:4px;'>"
            "Obstáculos / Geração"
            "</div>"
            f"<svg style='width:100%;height:auto;display:block;' viewBox='0 0 {largura} {altura}'>"
            f"<line x1='{pad_l}' y1='{pad_t}' x2='{pad_l}' y2='{pad_t + plot_h}' stroke='#484f58'/>"
            f"<line x1='{pad_l}' y1='{pad_t + plot_h}' x2='{pad_l + plot_w}' y2='{pad_t + plot_h}' stroke='#484f58'/>"
            f"<text x='{pad_l - 4}' y='{pad_t + 8}' fill='#8b949e' font-size='10' text-anchor='end'>{max_y}</text>"
            f"<text x='{pad_l - 4}' y='{pad_t + plot_h}' fill='#8b949e' font-size='10' text-anchor='end'>0</text>"
            f"<text x='{pad_l}' y='{altura - 5}' fill='#8b949e' font-size='10'>G{geracoes[0]}</text>"
            f"<text x='{pad_l + plot_w}' y='{altura - 5}' fill='#8b949e' font-size='10' text-anchor='end'>G{geracoes[-1]}</text>"
            f"<polyline fill='none' stroke='#58a6ff' stroke-width='1.8' stroke-dasharray='4,3' points='{pts_media}'/>"
            f"<polyline fill='none' stroke='#3fb950' stroke-width='2.2' points='{pts_melhor}'/>"
            f"{circulos}"
            "</svg>"
            "<div style='display:flex;gap:12px;margin-top:3px;font-size:11px;'>"
            f"<span style='color:#3fb950;'>● Melhor: {melhores[-1]}</span>"
            f"<span style='color:#58a6ff;'>-- Média: {medias[-1]:.1f}</span>"
            "</div>"
        )
        self.driver.execute_script(ATUALIZAR_CARD_JS, "grafico-ia", html)

    def atualizar_rede(self, entradas, valores_brutos, oculta, saidas, acao, w1, w2):
        """Desenha diagrama SVG ao vivo da rede neural (6 -> 16 -> 3) com entradas e saidas."""
        largura, altura = 440, 185
        nomes_in = [
            f"[Obst.] Dist: {valores_brutos[0]:.0f}",
            f"[Obst.] Larg: {valores_brutos[1]:.0f}",
            f"[Obst.] Alt: {valores_brutos[2]:.0f}",
            f"[Obst.] Comp: {valores_brutos[3]:.0f}",
            f"[Cen.] Vel: {valores_brutos[4]:.2f}",
            f"[Dino] Alt: {valores_brutos[5]:.0f}",
        ]
        nomes_out = ["Nada", "Pular", "Agachar"]

        xs = [170, 260, 345]
        ys_in = [20 + i * ((altura - 40) / max(1, len(entradas) - 1)) for i in range(len(entradas))]
        ys_hid = [12 + j * ((altura - 24) / max(1, len(oculta) - 1)) for j in range(len(oculta))]
        ys_out = [45, 92, 139]

        linhas = []
        for i, v_in in enumerate(entradas):
            for j in range(len(oculta)):
                peso = float(w1[i, j])
                sinal = abs(float(v_in) * peso)
                op = min(0.75, 0.06 + sinal * 0.45)
                cor = "#3fb950" if peso >= 0 else "#f85149"
                linhas.append(
                    f"<line x1='{xs[0]}' y1='{ys_in[i]:.1f}' x2='{xs[1]}' y2='{ys_hid[j]:.1f}' "
                    f"stroke='{cor}' stroke-opacity='{op:.2f}' stroke-width='1.1'/>"
                )

        max_h = max(1e-5, float(max(abs(v) for v in oculta)))
        for j, v_hid in enumerate(oculta):
            for k in range(len(saidas)):
                peso = float(w2[j, k])
                sinal = abs(float(v_hid) / max_h * peso)
                op = min(0.85, 0.06 + sinal * 0.65)
                cor = "#3fb950" if peso >= 0 else "#f85149"
                linhas.append(
                    f"<line x1='{xs[1]}' y1='{ys_hid[j]:.1f}' x2='{xs[2]}' y2='{ys_out[k]:.1f}' "
                    f"stroke='{cor}' stroke-opacity='{op:.2f}' stroke-width='1.2'/>"
                )

        nos = []
        for i, val in enumerate(entradas):
            intens = min(1.0, abs(float(val)))
            op_fill = 0.15 + 0.85 * intens
            cor_lbl = "#e6edf3" if intens > 0.05 else "#8b949e"
            nos.append(
                f"<circle cx='{xs[0]}' cy='{ys_in[i]:.1f}' r='6.5' "
                f"fill='#58a6ff' fill-opacity='{op_fill:.2f}' stroke='#58a6ff' stroke-width='1'/>"
                f"<text x='{xs[0] - 11}' y='{ys_in[i] + 3.5:.1f}' fill='{cor_lbl}' "
                f"font-size='10.5' text-anchor='end'>{nomes_in[i]} →</text>"
            )

        for j, val in enumerate(oculta):
            ativo = float(val) > 0.0
            intens = min(1.0, float(val) / max_h) if ativo else 0.0
            fill = "#f0883e" if ativo else "#21262d"
            op_fill = 0.25 + 0.75 * intens if ativo else 1.0
            stroke = "#ffa657" if ativo else "#484f58"
            nos.append(
                f"<circle cx='{xs[1]}' cy='{ys_hid[j]:.1f}' r='4.2' "
                f"fill='{fill}' fill-opacity='{op_fill:.2f}' stroke='{stroke}' stroke-width='1'/>"
            )

        for k, nome in enumerate(nomes_out):
            escolhida = k == acao
            fill = "#3fb950" if escolhida else "#21262d"
            stroke = "#7ee787" if escolhida else "#484f58"
            cor_txt = "#3fb950" if escolhida else "#8b949e"
            peso_txt = "bold" if escolhida else "normal"
            nos.append(
                f"<circle cx='{xs[2]}' cy='{ys_out[k]:.1f}' r='8.5' "
                f"fill='{fill}' stroke='{stroke}' stroke-width='1.5'/>"
                f"<text x='{xs[2] + 13}' y='{ys_out[k] + 3.5:.1f}' fill='{cor_txt}' "
                f"font-weight='{peso_txt}' font-size='10.5'>{nome} ({saidas[k]:+.2f})</text>"
            )

        html = (
            "<div style='color:#58a6ff;font-weight:bold;margin-bottom:3px;'>"
            "Rede Neural (6 → 16 → 3)"
            "</div>"
            f"<svg style='width:100%;height:auto;display:block;' viewBox='0 0 {largura} {altura}'>"
            f"{''.join(linhas)}{''.join(nos)}"
            "</svg>"
        )
        self.driver.execute_script(ATUALIZAR_CARD_JS, "rede-ia", html)

    def fechar(self):
        self.driver.quit()
