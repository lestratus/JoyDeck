"""JoyDeck: ate 4 DualSense viram controles de Xbox, com painel em janela propria."""
import ctypes
import glob
import json
import logging
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
os.environ["SDL_JOYSTICK_HIDAPI_PS5"] = "1"
os.environ["SDL_JOYSTICK_HIDAPI_PS5_RUMBLE"] = "1"  # libera o LED por Bluetooth

import pygame
from pygame._sdl2 import controller

import instalador

try:
    import vgamepad as vg
    ERRO_VIGEM = None
except Exception as erro:  # sem o driver ViGEmBus o import falha
    vg, ERRO_VIGEM = None, str(erro)

PORTA = 47213
APPDATA = os.environ.get("APPDATA", os.path.expanduser("~"))
PASTA = os.path.join(APPDATA, "JoyDeck")
CONFIG_PSJOYS = os.path.join(APPDATA, "PSJoys", "config.json")
CONFIG = os.path.join(PASTA, "config.json")
CONFIG_ANTIGA = os.path.join(APPDATA, "DoisControles", "config.json")
MAX = 4  # o Windows aceita ate 4 controles de Xbox
CORES_PADRAO = ["#3b82f6", "#ef4444", "#22c55e", "#d946ef"]
RECURSOS = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

BOTOES = {  # chave: (botao do SDL, destino padrao no Xbox)
    "crs": ("A", "A"), "cir": ("B", "B"), "sqr": ("X", "X"), "tri": ("Y", "Y"),
    "l1": ("LEFTSHOULDER", "LB"), "r1": ("RIGHTSHOULDER", "RB"),
    "l3": ("LEFTSTICK", "LS"), "r3": ("RIGHTSTICK", "RS"),
    "crt": ("BACK", "Back"), "opt": ("START", "Start"),
    "up": ("DPAD_UP", "Cima"), "down": ("DPAD_DOWN", "Baixo"),
    "left": ("DPAD_LEFT", "Esquerda"), "right": ("DPAD_RIGHT", "Direita"),
    "tp": ("TOUCHPAD", "Nada"),  # clique do touchpad
}
XBOX = {
    "A": "A", "B": "B", "X": "X", "Y": "Y",
    "LB": "LEFT_SHOULDER", "RB": "RIGHT_SHOULDER",
    "LS": "LEFT_THUMB", "RS": "RIGHT_THUMB", "Back": "BACK", "Start": "START",
    "Cima": "DPAD_UP", "Baixo": "DPAD_DOWN",
    "Esquerda": "DPAD_LEFT", "Direita": "DPAD_RIGHT",
}


def mapa_padrao():
    return {k: v[1] for k, v in BOTOES.items()}


def carregar_config():
    cfg = {"cores": list(CORES_PADRAO), "esconder": False, "quantos": 1,
           "vibra": [True] * MAX, "mapas": [mapa_padrao() for _ in range(MAX)]}
    # aproveita o que foi salvo nos nomes anteriores (PSJoys e Dois Controles)
    origem = next((p for p in (CONFIG, CONFIG_PSJOYS) if os.path.exists(p)), CONFIG_ANTIGA)
    antiga = origem == CONFIG_ANTIGA
    try:
        with open(origem, encoding="utf-8") as f:
            salvo = json.load(f)
        cfg["esconder"] = bool(salvo.get("esconder"))
        if not antiga and salvo.get("quantos") in range(1, MAX + 1):
            cfg["quantos"] = salvo["quantos"]
        for i, cor in enumerate(salvo.get("cores", [])[:MAX]):
            if re.fullmatch("#[0-9a-fA-F]{6}", cor):
                cfg["cores"][i] = cor
        for i, v in enumerate(salvo.get("vibra", [])[:MAX]):
            cfg["vibra"][i] = bool(v)
        mapas = salvo.get("mapas") or [salvo.get("mapa", {})] * MAX
        for i, mapa in enumerate(mapas[:MAX]):
            cfg["mapas"][i].update({k: v for k, v in mapa.items()
                                    if k in BOTOES and (v in XBOX or v == "Nada")})
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return cfg


def salvar_config(cfg):
    try:
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except OSError:
        logging.exception("nao salvou a configuracao")


class HidHide:
    """Fala com o HidHideCLI. Ao fechar, desfaz so o que o app mudou."""

    def __init__(self):
        base = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"),
                            "Nefarius Software Solutions", "HidHide")
        opcoes = [os.path.join(base, "HidHideCLI.exe"),
                  os.path.join(base, "x64", "HidHideCLI.exe")]
        self.cli = next((p for p in opcoes if os.path.isfile(p)), None)
        self.meus = set()
        self.liguei = False
        self.erro = None

    def rodar(self, *args):
        r = subprocess.run(
            [self.cli, *args], stdin=subprocess.DEVNULL, capture_output=True,
            timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            aviso = r.stderr.decode("utf-8", "replace").strip()
            raise RuntimeError(aviso or f"HidHideCLI saiu com codigo {r.returncode}")
        return r.stdout.decode("utf-8", "replace")

    def dualsenses(self):
        achados = re.findall(r'"deviceInstancePath"\s*:\s*"((?:[^"\\]|\\.)*)"',
                             self.rodar("--dev-gaming"))
        caminhos = {json.loads(f'"{c}"') for c in achados}
        return {c for c in caminhos if "054C" in c.upper()
                and ("0CE6" in c.upper() or "0DF2" in c.upper())}

    def esconder(self):
        ja = self.rodar("--dev-list").upper()
        self.rodar("--app-reg", sys.executable)  # o app continua vendo os controles
        for caminho in self.dualsenses():
            if caminho.upper() not in ja:
                self.rodar("--dev-hide", caminho)
                self.meus.add(caminho)
        if "--cloak-off" in self.rodar("--cloak-state"):
            self.rodar("--cloak-on")
            self.liguei = True

    def mostrar(self, tudo):
        """tudo=True: o usuario desligou a chave, entao desliga o esconderijo."""
        for caminho in list(self.meus):
            self.rodar("--dev-unhide", caminho)
            self.meus.discard(caminho)
        if tudo or self.liguei:
            self.rodar("--cloak-off")
            self.liguei = False


def trabalhador_hidhide(hid, fila):
    while True:
        acao = fila.get()
        try:
            if acao == "esconder":
                hid.esconder()
            else:
                hid.mostrar(tudo=acao == "mostrar")
            hid.erro = None
        except Exception as erro:
            logging.exception("HidHide")
            hid.erro = str(erro)
        finally:
            fila.task_done()
        if acao == "fim":
            return


_sdl = None


def sdl_controle(ident):
    """(SDL, ponteiro do controle): o que o pygame nao expoe, pedimos ao SDL dele."""
    global _sdl
    if _sdl is None:
        pasta = os.path.dirname(pygame.__file__)
        achados = (glob.glob(os.path.join(pasta, "SDL2.dll"))
                   + glob.glob(os.path.join(pasta, "..", "pygame*.libs", "*SDL2-*")))
        if not achados:
            return None, None
        _sdl = ctypes.CDLL(achados[0])
        _sdl.SDL_GameControllerFromInstanceID.restype = ctypes.c_void_p
        _sdl.SDL_GameControllerFromInstanceID.argtypes = [ctypes.c_int32]
        _sdl.SDL_GameControllerSetLED.argtypes = [ctypes.c_void_p] + [ctypes.c_uint8] * 3
        _sdl.SDL_GameControllerGetButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
        _sdl.SDL_GameControllerGetButton.restype = ctypes.c_uint8
        _sdl.SDL_GameControllerGetNumTouchpads.argtypes = [ctypes.c_void_p]
        _sdl.SDL_GameControllerGetTouchpadFinger.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
            ctypes.POINTER(ctypes.c_float)]
        _sdl.SDL_JoystickFromInstanceID.argtypes = [ctypes.c_int32]
        _sdl.SDL_JoystickFromInstanceID.restype = ctypes.c_void_p
        _sdl.SDL_JoystickPath.argtypes = [ctypes.c_void_p]
        _sdl.SDL_JoystickPath.restype = ctypes.c_char_p
        _sdl.SDL_hid_open_path.argtypes = [ctypes.c_char_p, ctypes.c_int]
        _sdl.SDL_hid_open_path.restype = ctypes.c_void_p
        _sdl.SDL_hid_read_timeout.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
        _sdl.SDL_hid_close.argtypes = [ctypes.c_void_p]
    ponteiro = _sdl.SDL_GameControllerFromInstanceID(ident)
    return (_sdl, ponteiro) if ponteiro else (None, None)


def pintar_led(ident, cor):
    sdl, ponteiro = sdl_controle(ident)
    if ponteiro:
        sdl.SDL_GameControllerSetLED(ponteiro, *bytes.fromhex(cor[1:]))


def ler_touchpad(ident):
    """(dedos [[x, y], ...] de 0 a 1, clique apertado)."""
    sdl, ponteiro = sdl_controle(ident)
    if not ponteiro:
        return [], False
    dedos = []
    if sdl.SDL_GameControllerGetNumTouchpads(ponteiro) > 0:
        for dedo in (0, 1):
            estado = ctypes.c_uint8()
            x, y, forca = ctypes.c_float(), ctypes.c_float(), ctypes.c_float()
            ok = sdl.SDL_GameControllerGetTouchpadFinger(
                ponteiro, 0, dedo, ctypes.byref(estado), ctypes.byref(x),
                ctypes.byref(y), ctypes.byref(forca))
            if ok == 0 and estado.value:
                dedos.append([round(x.value, 2), round(y.value, 2)])
    return dedos, bool(sdl.SDL_GameControllerGetButton(ponteiro, 20))  # 20 = touchpad


def bateria_do_relatorio(dados):
    """{"pct", "carregando"} a partir de um relatorio do DualSense, ou None."""
    if len(dados) == 64 and dados[0] == 0x01:  # cabo USB
        status = dados[53]
    elif len(dados) >= 78 and dados[0] == 0x31:  # Bluetooth
        status = dados[54]
    else:
        return None
    nivel, carga = status & 0x0F, status >> 4
    if carga == 2:
        return {"pct": 100, "carregando": True}
    if carga not in (0, 1):
        return None
    return {"pct": min(nivel * 10 + 5, 100), "carregando": carga == 1}


def ler_bateria(ident):
    """Le a porcentagem direto do controle (o SDL2 so informa cheia/media/baixa)."""
    sdl, ponteiro = sdl_controle(ident)
    if not ponteiro:
        return None
    caminho = sdl.SDL_JoystickPath(sdl.SDL_JoystickFromInstanceID(ident))
    aparelho = sdl.SDL_hid_open_path(caminho, 0) if caminho else None
    if not aparelho:
        return None
    try:
        dados = (ctypes.c_uint8 * 1024)()
        for _ in range(5):
            n = sdl.SDL_hid_read_timeout(aparelho, dados, len(dados), 50)
            if n <= 0:
                break
            bateria = bateria_do_relatorio(bytes(dados[:n]))
            if bateria:
                return bateria
        return None
    finally:
        sdl.SDL_hid_close(aparelho)


class Jogador:
    def __init__(self):
        self.fisico = self.id = self.virtual = self.joy = None
        self.estado = {"ligado": False}
        self.motores, self.tremendo, self.quando, self.teste_ate = (0, 0), (0, 0), 0, 0
        self.carga, self.carga_quando = None, 0

    def criar_virtual(self):
        self.virtual = vg.VX360Gamepad()
        try:  # o jogo avisa por aqui quando quer vibrar
            self.virtual.register_notification(self.ao_vibrar)
        except Exception:
            logging.exception("vibracao")

    def ao_vibrar(self, client, target, large_motor, small_motor, led_number, user_data):
        self.motores = (large_motor, small_motor)

    def vibrar(self, ligada):
        if self.fisico is None:
            return
        agora = time.monotonic()
        alvo = (180, 180) if agora < self.teste_ate else self.motores
        if not ligada:
            alvo = (0, 0)
        if alvo != self.tremendo or (alvo != (0, 0) and agora - self.quando > 0.5):
            self.fisico.rumble(alvo[0] / 255, alvo[1] / 255, 1000 if alvo != (0, 0) else 1)
            self.tremendo, self.quando = alvo, agora

    def soltar(self):
        if self.fisico is not None and self.fisico.attached():
            self.fisico.rumble(0, 0, 1)
        self.fisico = self.id = self.joy = None
        self.carga, self.carga_quando = None, 0
        self.estado = {"ligado": False}
        self.motores, self.tremendo, self.teste_ate = (0, 0), (0, 0), 0
        if self.virtual:  # fica vivo para o jogo nao perder o jogador
            self.virtual.reset()
            self.virtual.update()

    def remover(self):
        self.soltar()
        if self.virtual:
            try:
                self.virtual.unregister_notification()
            except Exception:
                logging.exception("vibracao")
            self.virtual = None

    def atualizar(self, mapa):
        if self.fisico is None:
            return
        if not self.fisico.attached():
            self.soltar()
            return

        def eixo(nome):
            return self.fisico.get_axis(getattr(pygame, "CONTROLLER_AXIS_" + nome))

        apertados = [k for k, (sdl, _) in BOTOES.items() if k != "tp"
                     and self.fisico.get_button(getattr(pygame, "CONTROLLER_BUTTON_" + sdl))]
        dedos, clique = ler_touchpad(self.id)
        if clique:
            apertados.append("tp")
        lx, ly, rx, ry = (eixo(n) for n in ("LEFTX", "LEFTY", "RIGHTX", "RIGHTY"))
        l2, r2 = (max(0, eixo(n)) for n in ("TRIGGERLEFT", "TRIGGERRIGHT"))
        if self.virtual:
            destinos = {mapa[k] for k in apertados}
            for nome, xusb in XBOX.items():
                botao = getattr(vg.XUSB_BUTTON, "XUSB_GAMEPAD_" + xusb)
                if nome in destinos:
                    self.virtual.press_button(button=botao)
                else:
                    self.virtual.release_button(button=botao)
            self.virtual.left_joystick(x_value=lx, y_value=min(32767, -ly))
            self.virtual.right_joystick(x_value=rx, y_value=min(32767, -ry))
            self.virtual.left_trigger(value=l2 >> 7)
            self.virtual.right_trigger(value=r2 >> 7)
            self.virtual.update()
        if time.monotonic() - self.carga_quando > 5:  # bateria muda devagar
            self.carga = ler_bateria(self.id) or self.carga
            self.carga_quando = time.monotonic()
        self.estado = {
            "ligado": True, "bateria": self.joy.get_power_level(), "carga": self.carga,
            "b": apertados,
            "dedos": dedos,
            "s": [round(v / 32768, 2) for v in (lx, ly, rx, ry)],
            "t": [round(l2 / 32767 * 100), round(r2 / 32767 * 100)],
        }


class Motor:
    def __init__(self):
        self.cfg = carregar_config()
        self.jogadores = [Jogador() for _ in range(MAX)]
        self.comandos = queue.Queue()
        self.hid = HidHide()
        self.fila_hid = queue.Queue()
        self.foto = "{}"
        # o que falta no Windows e em que pe esta a instalacao
        self.faltam = ([n for n in instalador.DRIVERS if not instalador.instalado(n) and os.path.isfile(instalador.caminho(n))]
                       if sys.platform == "win32" else [])
        self.instalacao, self.erro_instalacao = "", ""
        if self.hid.cli:
            threading.Thread(target=trabalhador_hidhide,
                             args=(self.hid, self.fila_hid), daemon=True).start()

    def instalar(self, nomes):
        try:
            erro = instalador.instalar(nomes)
        except Exception as e:
            logging.exception("instalacao")
            erro = str(e)
        self.erro_instalacao = erro or ""
        self.instalacao = "erro" if erro else "reiniciar"

    def procurar(self):
        em_uso = {j.id for j in self.jogadores if j.fisico}
        novos = False
        for i in range(controller.get_count()):
            ativos = self.jogadores[:self.cfg["quantos"]]
            indice = next((n for n, j in enumerate(ativos) if not j.fisico), None)
            if indice is None:
                break
            if not controller.is_controller(i):
                continue
            joy = pygame.joystick.Joystick(i)
            nome = joy.get_name() or ""
            if "PS5" not in nome and "DualSense" not in nome:
                continue  # ignora os proprios controles virtuais
            c = controller.Controller(i)
            ident = c.as_joystick().get_instance_id()
            if ident in em_uso:
                continue
            j = self.jogadores[indice]
            if j.virtual is None and vg:
                try:
                    j.criar_virtual()
                except Exception:
                    logging.exception("ViGEmBus")
            j.fisico, j.id, j.joy = c, ident, joy
            em_uso.add(ident)
            pintar_led(ident, self.cfg["cores"][indice])
            novos = True
        if novos and self.cfg["esconder"] and self.hid.cli:
            self.fila_hid.put("esconder")

    def comando(self, c):
        tipo, i = c.get("tipo"), c.get("jogador")
        um = i in range(MAX)
        if tipo == "cor" and um and re.fullmatch("#[0-9a-fA-F]{6}", str(c.get("cor"))):
            self.cfg["cores"][i] = c["cor"]
            if self.jogadores[i].fisico:
                pintar_led(self.jogadores[i].id, c["cor"])
        elif tipo == "mapa" and um and c.get("botao") in BOTOES \
                and (c.get("destino") in XBOX or c.get("destino") == "Nada"):
            self.cfg["mapas"][i][c["botao"]] = c["destino"]
        elif tipo == "copiar" and um and c.get("de") in range(MAX):
            self.cfg["mapas"][i] = dict(self.cfg["mapas"][c["de"]])
        elif tipo == "vibra" and um:
            self.cfg["vibra"][i] = bool(c.get("valor"))
        elif tipo == "testar_vibra" and um:
            self.jogadores[i].teste_ate = time.monotonic() + 0.6
            return
        elif tipo == "instalar":
            if self.faltam and self.instalacao in ("", "erro"):
                self.instalacao = "instalando"
                threading.Thread(target=self.instalar, args=(list(self.faltam),),
                                 daemon=True).start()
            return
        elif tipo == "quantos" and c.get("valor") in (1, 2):
            self.cfg["quantos"] = c["valor"]
            if c["valor"] == 1:  # remove o segundo controle virtual do Windows
                self.jogadores[1].soltar()
                self.jogadores[1].virtual = None
            self.procurar()
        elif tipo == "atualizar":  # nao mexe em quem ja esta conectado
            for j in self.jogadores:
                if j.fisico and not j.fisico.attached():
                    j.soltar()
            self.procurar()
            return
        elif tipo == "quantos" and c.get("valor") in range(1, MAX + 1):
            self.cfg["quantos"] = c["valor"]
            for j in self.jogadores[c["valor"]:]:  # tira os controles virtuais que sobram
                j.remover()
            self.procurar()
        elif tipo == "atualizar":  # nao mexe em quem ja esta conectado
            for j in self.jogadores:
                if j.fisico and not j.fisico.attached():
                    j.soltar()
            self.procurar()
            return
        elif tipo == "restaurar" and um:
            self.cfg["mapas"][i] = mapa_padrao()
        elif tipo == "esconder" and self.hid.cli:
            self.cfg["esconder"] = bool(c.get("valor"))
            self.fila_hid.put("esconder" if self.cfg["esconder"] else "mostrar")
        else:
            return
        salvar_config(self.cfg)

    def passo(self):
        pygame.event.pump()
        while not self.comandos.empty():
            self.comando(self.comandos.get())
        for j, mapa, vibra in zip(self.jogadores, self.cfg["mapas"], self.cfg["vibra"]):
            j.atualizar(mapa)
            j.vibrar(vibra)
        self.foto = json.dumps({
            "jogadores": [j.estado for j in self.jogadores],
            "cores": self.cfg["cores"], "mapas": self.cfg["mapas"],
            "vibra": self.cfg["vibra"],
            "quantos": self.cfg["quantos"],
            "esconder": self.cfg["esconder"],
            "vigem": vg is not None and ERRO_VIGEM is None,
            "hidhide": self.hid.cli is not None, "erroHid": self.hid.erro,
            "faltam": self.faltam, "instalacao": self.instalacao,
            "erroInstalacao": self.erro_instalacao,
        })

    def encerrar(self):
        for j in self.jogadores:
            j.soltar()
        if self.hid.cli and (self.hid.meus or self.hid.liguei):
            self.fila_hid.put("fim")
            self.fila_hid.join()


def criar_servidor(motor, token, porta=PORTA):
    class Pedido(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def permitido(self):
            host = self.headers.get("Host", "")
            return host == f"127.0.0.1:{porta}" and f"token={token}" in self.path

        def responder(self, codigo, tipo, corpo=b""):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            if not self.permitido():
                return self.responder(403, "text/plain")
            if self.path.startswith("/eventos"):
                return self.eventos()
            with open(os.path.join(RECURSOS, "ui.html"), "rb") as f:
                self.responder(200, "text/html; charset=utf-8", f.read())

        def eventos(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with self.server.trava:
                self.server.abertas += 1
                self.server.ja_abriu = True
            antes, quando = None, 0
            try:
                while True:
                    foto = motor.foto
                    if foto != antes or time.monotonic() - quando > 0.5:
                        self.wfile.write(f"data: {foto}\n\n".encode())
                        self.wfile.flush()
                        antes, quando = foto, time.monotonic()
                    time.sleep(0.016)
            except OSError:
                pass  # janela fechada
            finally:
                with self.server.trava:
                    self.server.abertas -= 1

        def do_POST(self):
            if not self.permitido():
                return self.responder(403, "text/plain")
            try:
                tamanho = min(int(self.headers.get("Content-Length", 0)), 1000)
                dados = json.loads(self.rfile.read(tamanho))
                if isinstance(dados, dict):
                    motor.comandos.put(dados)
            except ValueError:
                pass
            self.responder(204, "text/plain")

    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Pedido, bind_and_activate=False)
    servidor.daemon_threads = True
    servidor.allow_reuse_address = False
    servidor.server_bind()
    servidor.server_activate()
    servidor.trava = threading.Lock()
    servidor.abertas, servidor.ja_abriu = 0, False
    return servidor


def abrir_janela(url):
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        edge = os.path.join(os.environ.get(base, ""), "Microsoft", "Edge",
                            "Application", "msedge.exe")
        if os.path.isfile(edge):
            subprocess.Popen([edge, f"--app={url}", "--window-size=1280,940",
                              f"--user-data-dir={os.path.join(PASTA, 'janela')}",
                              "--no-first-run"])
            return
    webbrowser.open(url)


def avisar(texto):
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(0, texto, "JoyDeck", 0x40)
    else:
        print(texto)


def main():
    os.makedirs(PASTA, exist_ok=True)
    logging.basicConfig(filename=os.path.join(PASTA, "erros.log"), level=logging.INFO)
    motor = Motor()
    token = secrets.token_hex(16)
    try:
        servidor = criar_servidor(motor, token)
    except OSError:
        avisar("O JoyDeck (ou o Dois Controles) ja esta aberto.")
        return
    if sys.platform == "win32":
        ctypes.windll.winmm.timeBeginPeriod(1)
    pygame.init()
    controller.init()
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    abrir_janela(f"http://127.0.0.1:{PORTA}/?token={token}")
    print("JoyDeck aberto. Para sair, feche a JANELA do app (nao esta).")
    inicio = ultima_busca = sem_janela = time.monotonic()
    try:
        while True:
            agora = time.monotonic()
            if agora - ultima_busca > 1 or ultima_busca == inicio:
                motor.procurar()
                ultima_busca = agora
            motor.passo()
            if servidor.abertas:
                sem_janela = agora
            elif motor.instalacao != "instalando" \
                    and agora - sem_janela > (8 if servidor.ja_abriu else 90):
                break
            time.sleep(0.004)
    except KeyboardInterrupt:
        pass
    finally:
        motor.encerrar()
        servidor.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        logging.exception("falhou")
        avisar(f"O app parou com um erro:\n{erro}")
        raise
