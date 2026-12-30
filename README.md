# er-unstick

Frees a stuck **Elden Ring Seamless Co-op** loading screen (for example at 20% after
a wipe to a boss) without restarting the game. Windows and Linux/Proton.

> **Experimental.** The Linux version has been tested against a stand-in program,
> not against a real hang. **The Windows version has never been run**; start with
> `--check`. It edits the game's memory: use it at your own risk.

## Windows

1. Install [Python 3](https://www.python.org/downloads/) (tick "Add python.exe to PATH").
2. Download this repository (Code > Download ZIP) and extract it.
3. When stuck, alt-tab and double-click **Elden Ring Unstick.bat**.
4. Once loaded, open the map and fast travel to a grace.

To test without changing anything, run `py er_unstick.py --check` while in game.

## Linux (Steam/Proton)

    python3 er_unstick.py --check
    python3 er_unstick.py

## Arch Linux

    git clone https://github.com/GucciAelita/er-unstick
    cd er-unstick/arch
    makepkg -si

Then, while stuck, run `sudo er-unstick` or open **Elden Ring Unstick** from the
application menu. `sudo er-unstick --check` only reads.

Arch normally only lets a program access another program's memory with `sudo`
(`kernel.yama.ptrace_scope=1`). The tool drops root as soon as it has the game
open, before it writes any files. The menu entry asks for `sudo` only when your
system needs it. You do not need to change that system setting.

## What it does

- Sets the current map to Roundtable Hold and the last grace to Church of Elleh.
- Does **not** warp you, so fast travel yourself and watch your dropped runes.
- Backs up `ER0000.co2` first (keeps the last 10).
- Refuses to run if Seamless Co-op is not loaded or Easy Anti-Cheat is active.
- If it does not detect a loading screen, it asks you to run it again within 30 seconds.

Backups and `log.txt` are in `%LOCALAPPDATA%\er-unstick` on Windows and
`~/.local/share/er-unstick` on Linux.

## Tests

    python3 tests/test_linux.py
    python tests/test_windows.py   # needs MinGW gcc; not yet run

## Credit

The two memory edits and the byte patterns come from the "Loading screen stuck fix"
script in [The Grand Archives Elden Ring cheat table](https://github.com/The-Grand-Archives/Elden-Ring-CT-TGA).

Not affiliated with FromSoftware, Bandai Namco or the Seamless Co-op author.
