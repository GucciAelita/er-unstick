"""Run er_unstick.py against a stand-in process that mimics the memory it expects."""
import ctypes, glob, mmap, os, shutil, struct, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "er_unstick.py")
BASE = 0x140000000

FAKE = r'''
import ctypes, mmap, os, struct, sys, time
work, loading, ersc, eac, clear_after = sys.argv[1], int(sys.argv[2]), sys.argv[3]=="1", sys.argv[4]=="1", float(sys.argv[5])
libc = ctypes.CDLL(None, use_errno=True)
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
def filemap(name, addr, size):
    p = os.path.join(work, name)
    fd = os.open(p, os.O_RDWR | os.O_CREAT); os.ftruncate(fd, size)
    got = libc.mmap(addr, size, 3, 1 | (0x10 if addr else 0), fd, 0)
    assert got and got != 2**64-1
    return got
BASE = 0x140000000
SIZE = 0x40000
filemap("eldenring.exe", BASE, SIZE)
if ersc: filemap("ersc.dll", None, 4096)
if eac: filemap("easyanticheat_x64.dll", None, 4096)
def put(a, b): ctypes.memmove(a, b, len(b))
put(BASE, b"MZ"); put(BASE+0x3C, struct.pack("<I", 0x80)); put(BASE+0x80, b"PE\0\0")
put(BASE+0x80+24+56, struct.pack("<I", SIZE))
objs = [ctypes.create_string_buffer(0x2000) for _ in range(4)]
gm, fa, ev, flags = (ctypes.addressof(o) for o in objs)
def code(at, pattern, target):
    b = bytearray(0 if t == "??" else int(t, 16) for t in pattern.split())
    b[3:7] = struct.pack("<i", target - (at + 7))
    put(at, bytes(b))
glob_gm, glob_fa, glob_ev = BASE+0x30000, BASE+0x30008, BASE+0x30010
put(glob_gm, struct.pack("<Q", gm)); put(glob_fa, struct.pack("<Q", fa)); put(glob_ev, struct.pack("<Q", ev))
code(BASE+0x1000, "48 8B 05 ?? ?? ?? ?? 80 B8 ?? ?? ?? ?? 0D 0F 94 C0 C3", glob_gm)
code(BASE+0x2000, "48 8B 3D ?? ?? ?? ?? 49 8B D8 48 8B F2 4C 8B F1 48 85 FF", glob_fa)
code(BASE+0x3000, "48 8B 3D ?? ?? ?? ?? 48 85 FF 74 ?? 48 8B 49", glob_ev)
put(ev+0x28, struct.pack("<Q", flags))
put(flags+0x113, bytes([loading]))
put(fa+0x2C, bytes([0,0,0,10])); put(gm+0xB60, struct.pack("<i", 1000000))
libc.prctl(15, b"eldenring.exe", 0, 0, 0)
open(os.path.join(work, "ready"), "w").close()
start = time.time()
while not os.path.exists(os.path.join(work, "stop")):
    if clear_after and time.time()-start > clear_after: put(flags+0x113, b"\0")
    time.sleep(0.05)
with open(os.path.join(work, "result"), "w") as f:
    f.write(ctypes.string_at(fa+0x2C, 4).hex() + " " + str(struct.unpack("<i", ctypes.string_at(gm+0xB60, 4))[0]))
'''

def run(name, loading=1, ersc=True, eac=False, clear_after=1.5, args=(), runs=1, save=True):
    home = tempfile.mkdtemp(); work = tempfile.mkdtemp()
    sd = os.path.join(home, ".local/share/Steam/steamapps/compatdata/1245620/pfx/drive_c/users/steamuser/AppData/Roaming/EldenRing/7656")
    if save:
        os.makedirs(sd); open(sd + "/ER0000.co2", "wb").write(b"SAVE" * 100)
    fake = subprocess.Popen([sys.executable, "-c", FAKE, work, str(loading), str(int(ersc)), str(int(eac)), str(clear_after)])
    while not os.path.exists(work + "/ready"):
        assert fake.poll() is None, "fake game died"
        time.sleep(0.05)
    env = dict(os.environ, HOME=home, PATH="/nonexistent")
    outs = []
    for _ in range(runs):
        p = subprocess.run([sys.executable, TOOL, *args], env=env, capture_output=True, text=True, timeout=90)
        outs.append((p.returncode, p.stdout.strip(), p.stderr.strip()))
    open(work + "/stop", "w").close(); fake.wait(timeout=10)
    result = open(work + "/result").read()
    backups = len(glob.glob(home + "/.local/share/er-unstick/backups/*.co2"))
    print(f"--- {name}: memory={result} backups={backups}")
    for o in outs: print("   ", o)
    shutil.rmtree(home); shutil.rmtree(work)
    return result, backups, outs

UNTOUCHED = "0000000a 1000000"
FIXED = "00000a0b 1042362950"
r = run("check mode writes nothing", args=("--check",)); assert r[0] == UNTOUCHED and r[1] == 0 and r[2][0][0] == 0
r = run("stuck loading screen"); assert r[0] == FIXED and r[1] == 1 and "Loaded" in r[2][0][1]
r = run("not loading: asks first", loading=0); assert r[0] == UNTOUCHED and r[1] == 0
r = run("not loading: second run applies", loading=0, runs=2); assert r[0] == FIXED and r[1] == 1
r = run("no Seamless Co-op", ersc=False); assert r[0] == UNTOUCHED and r[2][0][0] == 1
r = run("anti-cheat present", eac=True); assert r[0] == UNTOUCHED and r[2][0][0] == 1
r = run("no save to back up", save=False); assert r[0] == UNTOUCHED and r[2][0][0] == 1
p = subprocess.run([sys.executable, TOOL], env=dict(os.environ, HOME=tempfile.mkdtemp(), PATH="/nonexistent"), capture_output=True, text=True)
print("--- game not running:", p.returncode, p.stdout.strip()); assert p.returncode == 1
print("ALL PASSED")
