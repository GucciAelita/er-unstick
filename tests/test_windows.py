"""Run er_unstick.py on Windows against a compiled stand-in eldenring.exe.

Needs gcc (MinGW) on PATH.
"""
import glob, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "er_unstick.py")
BUILD = tempfile.mkdtemp()
GAME = os.path.join(BUILD, "eldenring.exe")
subprocess.run(["gcc", "-O0", "-static", "-o", GAME, os.path.join(HERE, "fake_game.c")], check=True)


def run(name, loading=1, ersc=True, eac=False, clear_after=4000, args=(), runs=1, save=True):
    home, work = tempfile.mkdtemp(), tempfile.mkdtemp()
    env = dict(os.environ, USERPROFILE=home, APPDATA=home, LOCALAPPDATA=home)
    if save:
        folder = os.path.join(home, "EldenRing", "7656")
        os.makedirs(folder)
        with open(os.path.join(folder, "ER0000.co2"), "wb") as f:
            f.write(b"SAVE" * 100)
    fake = subprocess.Popen([GAME, work, str(loading), str(int(ersc)), str(int(eac)), str(clear_after)])
    try:
        while not os.path.exists(os.path.join(work, "ready")):
            assert fake.poll() is None, "fake game died"
            time.sleep(0.05)
        outs = []
        for _ in range(runs):
            p = subprocess.run([sys.executable, TOOL, *args], env=env, capture_output=True,
                               text=True, timeout=90)
            outs.append((p.returncode, p.stdout.strip(), p.stderr.strip()))
    finally:
        open(os.path.join(work, "stop"), "w").close()
        fake.wait(timeout=10)
    with open(os.path.join(work, "result")) as f:
        result = f.read()
    backups = len(glob.glob(os.path.join(home, "er-unstick", "backups", "*.co2")))
    print(f"--- {name}: memory={result} backups={backups}")
    for out in outs:
        print("   ", out)
    return result, backups, outs


UNTOUCHED = "0000000a 1000000"
FIXED = "00000a0b 1042362950"
r = run("check mode writes nothing", args=("--check",)); assert r[:2] == (UNTOUCHED, 0) and r[2][0][0] == 0
r = run("stuck loading screen"); assert r[:2] == (FIXED, 1) and "Loaded" in r[2][0][1]
r = run("not loading: asks first", loading=0); assert r[:2] == (UNTOUCHED, 0)
r = run("not loading: second run applies", loading=0, runs=2); assert r[:2] == (FIXED, 1)
r = run("no Seamless Co-op", ersc=False); assert r[0] == UNTOUCHED and r[2][0][0] == 1
r = run("anti-cheat present", eac=True); assert r[0] == UNTOUCHED and r[2][0][0] == 1
r = run("no save to back up", save=False); assert r[0] == UNTOUCHED and r[2][0][0] == 1
p = subprocess.run([sys.executable, TOOL], capture_output=True, text=True,
                   env=dict(os.environ, LOCALAPPDATA=tempfile.mkdtemp()))
print("--- game not running:", p.returncode, p.stdout.strip()); assert p.returncode == 1
print("ALL PASSED")
