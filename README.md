# JoyDeck

Use controles **DualSense (PS5)** no PC em jogos que só entendem controle de Xbox, como os da Epic Games Store.

![Tela do JoyDeck](docs/tela.png)
*Tela capturada com controles simulados.*

## O que faz

- Até 4 controles, cada um visto pelo jogo como um controle de Xbox 360
- Mapeamento de botões separado por jogador
- Cor do LED, vibração (opcional por controle) e teste do touchpad
- Indicador de bateria
- Esconde os controles originais (via HidHide), para o jogo não ver tudo em dobro

## Instalar

Baixe o `JoyDeck-Instalar.exe` na página **Releases** e execute. Ele instala o app, os drivers que faltarem e cria o atalho. Requer Windows 10 ou 11 de 64 bits.

O instalador não tem assinatura digital, então o Windows pode avisar que "protegeu o computador". Se você baixou deste repositório, clique em **Mais informações > Executar assim mesmo**.

## Rodar ou compilar pelo código

Precisa do [Python](https://www.python.org/downloads/).

| Arquivo | O que faz |
|---|---|
| `iniciar.bat` | Instala as bibliotecas e abre o app |
| `construir_exe.bat` | Gera `dist\JoyDeck.exe` |
| `criar_instalador.bat` | Gera `instalador\JoyDeck-Instalar.exe` (usa o Inno Setup) |

Na primeira compilação, os instaladores oficiais do ViGEmBus e do HidHide são baixados e conferidos por SHA-256.

## Problemas comuns

- **Controles em dobro no jogo:** ative "Esconder controles originais", desligue e ligue os controles e só então abra o jogo.
- **Controle não aparece:** feche a Steam, o DS4Windows e programas parecidos, e clique em "Atualizar".
- **Registro de erros:** `%APPDATA%\JoyDeck\erros.log`

## Limitações

- O giroscópio não é repassado ao jogo.
- A bateria é informada pelo controle em degraus de 10%.
- O ViGEmBus foi descontinuado pelo autor. A versão final continua sendo usada aqui.

## Créditos

[ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) e [HidHide](https://github.com/nefarius/HidHide) (MIT), de Nefarius · [vgamepad](https://github.com/yannbouteiller/vgamepad) (MIT) · [pygame-ce](https://github.com/pygame-community/pygame-ce) (LGPL) · [SDL](https://libsdl.org) (zlib) · [Inno Setup](https://jrsoftware.org/isinfo.php)

## Aviso

Projeto independente, sem vínculo com a Sony ou a Microsoft. PlayStation, PS5 e DualSense são marcas da Sony Interactive Entertainment. Xbox é marca da Microsoft. Use por sua conta e risco.
