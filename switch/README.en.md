# VERA20K for Nintendo Switch homebrew

[简体中文](README.md) · [Building](DEVELOPMENT.md) · [Controls](GAMEPAD.md)

This experimental shell builds a standalone homebrew `.nro`. The client still needs a full hardware test. A source build or an ARM64 check alone cannot establish that graphics, audio, input, saving and reloading work on a console.

## Launch the client

1. Close the game before updating. Copy `dist/vera20k-client.nro` to `SD:/switch/vera20k/vera20k-client.nro`.
2. Copy your own Yuri’s Revenge installation to `SD:/game/`. Keep its other files and folders alongside `ra2.mix` and `ra2md.mix`. Game data is not included.
3. On a system set up for homebrew, hold **R** while starting a game and keep holding it until the homebrew menu opens. Choose **VERA20K**. The Album launch has limited memory and shows a guide. Press **B** or **+** to leave that guide.

## Your files

The shell uses the SD card. It never mounts the save area of the game used to open the homebrew menu.

- Profiles live under `SD:/switch/vera20k/profiles/`. A preselected user gets a folder named with the full 32-digit hexadecimal account ID. Launches without a preselected user share the **local** folder.
- Each profile has its own settings, saves and `logs/ra2.log`. First launch creates `config.toml` if missing. The default `../../../../game` resolves from the profile to the game folder on the card.
- Earlier ports’ data is not imported automatically. Back up your files before testing. To update the client, replace only the NRO.
- A startup error may leave `SD:/switch/vera20k/client.last-error.txt`. Remove personal information before sharing log excerpts.
