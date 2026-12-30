"""Instala os drivers que faltam com um unico pedido de administrador."""
import base64
import hashlib
import os
import subprocess
import sys

RECURSOS = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DRIVERS = {  # nome: (arquivo, sha256 do instalador oficial)
    "ViGEmBus": ("ViGEmBus_1.22.0_x64_x86_arm64.exe",
                 "89220a7865076b342892f98865f3499fb7c4cfd673159e89d352c360fd014c6a"),
    "HidHide": ("HidHide_1.5.230_x64.exe",
                "f4bbbcb82e6258641b887c74bc81c4c5f66e4aa811808dfc304347687b7605f6"),
}


def caminho(nome):
    return os.path.join(RECURSOS, "drivers", DRIVERS[nome][0])


def instalado(nome):
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            rf"SYSTEM\CurrentControlSet\Services\{nome}"))
        return True
    except OSError:
        return False


def confere(nome):
    try:
        with open(caminho(nome), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest() == DRIVERS[nome][1]
    except OSError:
        return False


def script_elevado(nomes):
    """PowerShell que roda como administrador: confere o hash e instala em silencio."""
    linhas = ["$ErrorActionPreference = 'Stop'", "try {"]
    for nome in nomes:
        arquivo = caminho(nome).replace("'", "''")
        linhas += [
            f"if ((Get-FileHash -LiteralPath '{arquivo}' -Algorithm SHA256).Hash "
            f"-ne '{DRIVERS[nome][1]}') {{ exit 2 }}",
            f"$p = Start-Process -FilePath '{arquivo}' "
            "-ArgumentList '/exenoui','/qn','/norestart' -Wait -PassThru",
            "if (@(0,1641,3010) -notcontains $p.ExitCode) { exit $p.ExitCode }",
        ]
    linhas += ["exit 0", "} catch { exit 1 }"]
    return "\n".join(linhas)


def codificar(texto):
    return base64.b64encode(texto.encode("utf-16-le")).decode("ascii")


def instalar(nomes):
    """Devolve None se deu certo, ou o texto do erro."""
    for nome in nomes:
        if not confere(nome):
            return f"O instalador do {nome} nao veio com o app ou esta alterado."
    interno = codificar(script_elevado(nomes))
    externo = (
        "try { $p = Start-Process powershell -Verb RunAs -WindowStyle Hidden "
        "-Wait -PassThru -ArgumentList '-NoProfile','-EncodedCommand',"
        f"'{interno}'; exit $p.ExitCode }} catch {{ exit 1223 }}")
    r = subprocess.run(
        ["powershell", "-NoProfile", "-EncodedCommand", codificar(externo)],
        stdin=subprocess.DEVNULL, capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode == 1223:
        return "Voce cancelou o pedido de administrador."
    if r.returncode:
        return f"A instalacao falhou (codigo {r.returncode})."
    faltou = [n for n in nomes if not instalado(n)]
    if faltou:
        return "Nao foi possivel confirmar a instalacao de: " + ", ".join(faltou)
    return None
