#!/usr/bin/env python3
"""Free a stuck Elden Ring (Seamless Co-op) loading screen on Windows or Linux/Proton.

Makes the same two memory edits as The Grand Archives cheat table's
"Loading screen stuck fix": current map -> Roundtable Hold, and last grace ->
Church of Elleh. Unlike that script it does not warp you afterwards, so fast
travel from the map once you have loaded in.

  er_unstick.py          apply the fix
  er_unstick.py --check  only read and report, write nothing
"""
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
import time

WINDOWS = os.name == "nt"
HOME = os.path.expanduser("~")
INVOKER = None  # the real user, when started through sudo
if not WINDOWS and os.geteuid() == 0 and os.environ.get("SUDO_USER", "root") != "root":
    import pwd
    INVOKER = pwd.getpwnam(os.environ["SUDO_USER"])
    HOME = INVOKER.pw_dir
if WINDOWS:
    DATA = os.path.join(os.environ.get("LOCALAPPDATA", HOME), "er-unstick")
else:
    DATA = os.path.join(HOME, ".local/share/er-unstick")
KEEP_BACKUPS = 10

ROUNDTABLE_MAP = bytes([0, 0, 10, 11])   # m11_10_00_00
ELLEH_GRACE = 1042362950
PATTERNS = {
    "GameMan": "48 8B 05 ?? ?? ?? ?? 80 B8 ?? ?? ?? ?? 0D 0F 94 C0 C3",
    "FieldArea": "48 8B 3D ?? ?? ?? ?? 49 8B D8 48 8B F2 4C 8B F1 48 85 FF",
    "EventFlags": "48 8B 3D ?? ?? ?? ?? 48 85 FF 74 ?? 48 8B 49",
}


from common import Stop


if WINDOWS:
    from backend_windows import find_game
else:
    from backend_linux import find_game


def log(text):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "log.txt"), "a") as f:
        f.write(time.strftime("%F %T ") + text + "\n")


def say(text):
    print(text)
    log(text)
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Elden Ring Unstick",
                        "Elden Ring Unstick", text], check=False)


class Memory:
    def __init__(self, game, writable):
        self.game, self.writable = game, writable
        game.open(writable)

    def read(self, addr, size):
        data = self.game.pread(addr, size)
        if len(data) != size:
            raise Stop("Could not read the game's memory. Nothing changed.")
        return data

    def num(self, addr, fmt):
        return struct.unpack(fmt, self.read(addr, struct.calcsize(fmt)))[0]

    def pointer(self, addr):
        value = self.num(addr, "<Q")
        if not 0x10000 <= value < 0x7FFFFFFFFFFF:
            raise Stop("The game is not in a state I recognise. Nothing changed.")
        return value

    def write(self, addr, data):
        if self.game.pwrite(addr, data) != len(data) or self.read(addr, len(data)) != data:
            raise Stop("Writing to the game failed. Close the game and restart it.")


def read_image(mem):
    """Return (base, [(start, bytes)]) for the eldenring.exe module."""
    base = mem.game.base()
    if base is None:
        raise Stop("Could not find the game module. Nothing changed.")
    pe = base + mem.num(base + 0x3C, "<I")
    if mem.read(base, 2) != b"MZ" or mem.read(pe, 4) != b"PE\0\0":
        raise Stop("Unexpected game module layout. Nothing changed.")
    end = base + mem.num(pe + 24 + 56, "<I")
    blocks = []  # neighbouring regions are joined so no match is split
    for lo, hi in mem.game.readable(base, end):
        data = mem.game.pread(lo, hi - lo)
        if not data:
            continue
        if blocks and blocks[-1][0] + len(blocks[-1][1]) == lo:
            blocks[-1][1].extend(data)
        else:
            blocks.append((lo, bytearray(data)))
    return base, blocks


def find_global(blocks, name):
    """Address of the static pointer used by the instruction matching a pattern."""
    regex = b"".join(b"." if t == "??" else re.escape(bytes([int(t, 16)]))
                     for t in PATTERNS[name].split())
    targets = []
    for start, data in blocks:
        for m in re.finditer(regex, data, re.DOTALL):
            disp = struct.unpack_from("<i", data, m.start() + 3)[0]
            targets.append(start + m.start() + 7 + disp)
    if not targets:
        raise Stop(f"{name} not found (game update?). Nothing changed.")
    if len(set(targets)) > 1:
        log(f"note: {name} has {len(set(targets))} candidates, using the first")
    return targets[0]


def drop_privileges():
    """Under sudo, go back to the real user before touching any of their files."""
    if not INVOKER or os.geteuid() != 0:
        return
    os.initgroups(INVOKER.pw_name, INVOKER.pw_gid)
    os.setgid(INVOKER.pw_gid)
    os.setuid(INVOKER.pw_uid)
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path=/run/user/{INVOKER.pw_uid}/bus"


def save_files():
    """Seamless Co-op saves, in every Steam library we can find."""
    if WINDOWS:
        return glob.glob(os.path.join(os.environ.get("APPDATA", HOME), "EldenRing", "*", "ER0000.co2"))
    roots = [os.path.join(HOME, p) for p in (
        ".local/share/Steam", ".steam/steam",
        ".var/app/com.valvesoftware.Steam/.local/share/Steam")]
    for root in list(roots):
        try:
            with open(os.path.join(root, "steamapps/libraryfolders.vdf"), errors="replace") as f:
                roots += re.findall(r'"path"\s+"([^"]+)"', f.read())
        except OSError:
            pass
    found = {}
    for root in roots:
        pattern = os.path.join(
            glob.escape(root), "steamapps/compatdata/1245620/pfx/drive_c/users/"
            "steamuser/AppData/Roaming/EldenRing/*/ER0000.co2")
        for save in glob.glob(pattern):
            found[os.path.realpath(save)] = save
    return list(found.values())


def backup_saves():
    folder = os.path.join(DATA, "backups")
    os.makedirs(folder, exist_ok=True)
    saves = save_files()
    if not saves:
        raise Stop("No save file found to back up, so nothing was changed.")
    for number, save in enumerate(saves):
        who = os.path.basename(os.path.dirname(save))
        shutil.copy2(save, os.path.join(folder, f"{time.strftime('%Y%m%d-%H%M%S')}_{who}_{number}.co2"))
    for old in sorted(glob.glob(folder + "/*.co2"))[:-KEEP_BACKUPS]:
        os.remove(old)


def asked_recently():
    """True if the 'are you sure' message was shown in the last 30 seconds."""
    marker = os.path.join(DATA, "confirm")
    if os.path.exists(marker) and time.time() - os.path.getmtime(marker) < 30:
        os.remove(marker)
        return True
    os.makedirs(DATA, exist_ok=True)
    open(marker, "w").close()
    return False


def main(check):
    game = find_game()
    lowered = game.modules()
    if "easyanticheat" in lowered:
        raise Stop("Easy Anti-Cheat is active, so I will not touch the game.")
    if "ersc.dll" not in lowered:
        raise Stop("Seamless Co-op is not loaded, so I will not touch the game.")

    mem = Memory(game, writable=not check)
    drop_privileges()  # the memory handle stays open
    _, blocks = read_image(mem)
    where = {name: find_global(blocks, name) for name in PATTERNS}
    game_man = mem.pointer(where["GameMan"])
    field_area = mem.pointer(where["FieldArea"])
    flags = mem.pointer(mem.pointer(where["EventFlags"]) + 0x28)

    loading = lambda: mem.num(flags + 0x113, "<B")
    current_map = "m" + "_".join(f"{b:02d}" for b in reversed(mem.read(field_area + 0x2C, 4)))
    grace = mem.num(game_man + 0xB60, "<i")
    state = f"loading flag={loading()} map={current_map} last grace={grace}"

    if check:
        say("Check OK: " + state + ". Nothing was written.")
        return
    log("before fix: " + state)

    was_loading = loading() != 0
    if not was_loading and not asked_recently():
        say("This does not look like a loading screen. If you really are stuck, "
            "run me again within 30 seconds.")
        return

    backup_saves()
    mem.write(field_area + 0x2C, ROUNDTABLE_MAP)
    mem.write(game_man + 0xB60, struct.pack("<i", ELLEH_GRACE))

    if not was_loading:
        say("Fix applied. If nothing happens within a minute, restart the game.")
        return
    say("Fix applied, waiting for the game to load...")
    for _ in range(600):
        time.sleep(0.1)
        if loading() == 0:
            say("Loaded. Open the map and fast travel to a grace now.")
            return
    say("Still loading after a minute. Close the game and restart it.")


if __name__ == "__main__":
    try:
        main("--check" in sys.argv[1:])
    except Stop as e:
        drop_privileges()
        say(str(e))
        sys.exit(1)
    except PermissionError:
        drop_privileges()
        say("Not allowed to access the game. On Arch and similar systems, "
            "run it with: sudo er-unstick")
        sys.exit(1)
    except (OSError, struct.error) as e:
        drop_privileges()
        say(f"Failed: {e}. If the game misbehaves, restart it.")
        sys.exit(1)
