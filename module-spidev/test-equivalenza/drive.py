#!/usr/bin/env python3
"""drive.py — harness di verifica del modulo PeB (spidev).

Due categorie di fasi:

1. EQUIVALENZA (originale vs nuovo): init, tx, rx-mine, rx-timeout.
   Il modulo ORIGINALE (module/PeBmodule.c, con bcm2835 finta) e il
   NUOVO (module-spidev/PeBmodule_spidev.c, con spidev/gpiochip simulati
   via LD_PRELOAD) vengono pilotati con lo stesso script di risposte SPI
   e lo stesso pattern del pin nIRQ: log dei comandi SPI, stdout e
   valori di ritorno verso Python devono coincidere. Il contatore di
   timeout e' normalizzato: il nuovo modulo sostituisce lo spin da 9M
   iterazioni dell'originale con un'attesa paced da ~1 s (v. README).

2. SOLO-NUOVO (comportamento atteso fisso): thread, thread-paced,
   thread-abort. Il thread di ricezione del nuovo modulo e'
   VOLONTARIAMENTE diverso da quello originale, che leggeva il
   pacchetto in burst (FIFO da 2 byte -> CRC sempre errati -> nessun
   pacchetto mai consegnato): qui si verifica la sequenza esatta dei
   comandi SPI, il pacchetto decodificato e le statistiche del thread.

Uso (Python 3.13 consigliato, come sul Pi):
    PEB_TEST_PYTHON=python3.13 python3 test-equivalenza/drive.py
"""
import os
import pathlib
import re
import subprocess
import sys

TEST = pathlib.Path(__file__).resolve().parent
NEW_DIR = TEST.parent                       # module-spidev/
PROJECT_ROOT = NEW_DIR.parent               # radice del progetto (con Pic_Berry.py)

# Cerca la module/ originale del repo: radice del progetto e, per sicurezza,
# anche le cartelle superiori (caso pacchetto annidato in una sottocartella).
_orig_candidates = [PROJECT_ROOT / "module",
                    PROJECT_ROOT.parent / "module",
                    PROJECT_ROOT.parent.parent / "module"]
REPO_MODULE = next((p for p in _orig_candidates
                    if (p / "PeBmodule.c").exists()), _orig_candidates[0])

ORIG_C = pathlib.Path(os.environ.get("PEB_ORIG_C", REPO_MODULE / "PeBmodule.c"))
BCM_TARBALL = pathlib.Path(os.environ.get("PEB_BCM_TARBALL",
                                          REPO_MODULE / "bcm2835-1.75.tar.gz"))
NEW_C = NEW_DIR / "PeBmodule_spidev.c"
WORK = TEST / "run"
WORK.mkdir(exist_ok=True)

PY = os.environ.get("PEB_TEST_PYTHON", sys.executable)


def out(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


EXT = out([PY, "-c", "import sysconfig; print(sysconfig.get_config_var('EXT_SUFFIX'))"])
INC = out([PY, "-c", "import sysconfig; print(sysconfig.get_paths()['include'])"])

BUILD_ORIG = TEST / "build_orig"
BUILD_NEW = TEST / "build_new"
for d in (BUILD_ORIG, BUILD_NEW):
    d.mkdir(exist_ok=True)

BCM_HDR_DIR = TEST / "bcm2835-1.75" / "src"
if not (BCM_HDR_DIR / "bcm2835.h").exists():
    if not BCM_TARBALL.exists():
        sys.exit(f"ERRORE: non trovo {BCM_TARBALL} (header bcm2835 per il test)")
    subprocess.run(["tar", "xzf", str(BCM_TARBALL), "-C", str(TEST),
                    "bcm2835-1.75/src/bcm2835.h"], check=True)


def build():
    steps = [
        (
            ["gcc", "-shared", "-fPIC", f"-I{INC}",
             "-I" + str(BCM_HDR_DIR),
             "-I" + str(ORIG_C.parent),   # per rfm12b.h del modulo originale
             "-funsigned-char",  # su ARM (il Pi) char e' unsigned per default:
                                 # emuliamo la semantica della piattaforma target
             str(ORIG_C),
             str(TEST / "fake_bcm2835.c"),
             "-lpthread", "-o", str(BUILD_ORIG / ("PeB" + EXT))],
            "modulo ORIGINALE (bcm2835 fake)",
        ),
        (
            ["gcc", "-shared", "-fPIC", f"-I{INC}",
             "-funsigned-char",
             str(NEW_C),
             "-lpthread", "-o", str(BUILD_NEW / ("PeB" + EXT))],
            "modulo NUOVO (spidev)",
        ),
        (
            ["gcc", "-shared", "-fPIC", str(TEST / "fakeshim.c"),
             "-ldl", "-o", str(TEST / "fakeshim.so")],
            "shim LD_PRELOAD",
        ),
    ]
    ok = True
    for cmd, label in steps:
        r = subprocess.run(cmd, capture_output=True, text=True)
        status = "OK" if r.returncode == 0 else "FALLITO"
        print(f"build [{label}]: {status}")
        if r.returncode != 0:
            print(r.stderr)
            ok = False
    return ok


# Pattern del pin nIRQ per fase.
# "low"/"high" = sempre basso/alto; una stringa di H/L viene consumata
# una lettera per lettura (l'ultimo carattere e' "sticky").
PIN = {
    "init": "high",
    "tx": "HL",
    "rx-mine": "low",
    "rx-timeout": "high",
    # thread: pacchetto immediato (18 letture L: rilevamento, riconferma
    # e 16 byte), poi radio silenziosa (H sticky): il thread NON deve
    # piu' generare eventi e non deve bloccarsi da nessuna parte
    "thread": "L" * 18 + "H",
    # thread-paced: L iniziale + riconferma, poi H,L prima di ogni byte:
    # dimostra l'attesa per byte (non burst)
    "thread-paced": "LL" + "HL" * 16 + "H",
    # thread-abort: i byte validi finiscono dopo il terzo -> abort pulito
    "thread-abort": "L" * 5 + "H",
}

# Coda di comandi attesa dopo ogni evento del thread (rituale rfmEn):
# reset FIFO, fill on, receiver on, lettura status (POR=0 -> niente reinit)
THREAD_RITUAL = ["CMD ca81", "CMD ca83", "CMD 82d9", "CMD 0000"]

# Sequenza di init emessa da spiInit+rfmInit (identica nei due moduli)
INIT_CMDS = [0x80d7, 0x82d9, 0xa67c, 0xc647, 0x94a4, 0xc2ac, 0xca81,
             0xced4, 0xc483, 0x9850, 0xcc77, 0xe000, 0xc800, 0xc0e0, 0xca83]


def run_phase(which, phase, resp_file):
    log = WORK / f"{which}_{phase}.log"
    if log.exists():
        log.unlink()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BUILD_ORIG if which == "orig" else BUILD_NEW)
    env["PEB_PIN"] = PIN[phase]
    env["PEB_LOG"] = str(log)
    if resp_file:
        env["PEB_RESP"] = str(resp_file)
    else:
        env.pop("PEB_RESP", None)
    if which == "new":
        env["LD_PRELOAD"] = str(TEST / "fakeshim.so")
    r = subprocess.run(
        [PY, str(TEST / "phases.py"), phase],
        capture_output=True, text=True, env=env, timeout=300,
    )
    cmds = log.read_text() if log.exists() else ""
    js = None
    for line in r.stdout.splitlines():
        if line.startswith("JSON:"):
            js = line[5:]
    return {"rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr,
            "cmds": cmds, "json": js}


def calc_crc(crc, dato, mask=0x99):
    """Trascrizione fedele di calc_crc() in C (usata per costruire il pacchetto)."""
    for _ in range(15):
        if (crc ^ dato) & 1:
            crc = (crc >> 1) ^ mask
        else:
            crc >>= 1
        dato >>= 1
    return crc


def craft_packet():
    """Pacchetto criptato 'wire' valido per MyID=(To=10, Net=1, Pwd=77)."""
    W = [0] * 16
    half = 26                      # W[14]/2: RAND wire = 52
    W[0] = (0x53 + half) & 0xFF    # 'S'
    for i, b in enumerate([1, 2, 3, 4, 5, 6, 7, 8]):
        W[1 + i] = b
    W[9] = (0x63 + half) & 0xFF    # 'c'
    W[10] = (10 + half) & 0xFF     # DEST
    W[11] = (2 + half) & 0xFF      # TRAS
    W[12] = (1 + half) & 0xFF      # NET
    W[13] = (77 + half) & 0xFF     # PWD
    W[14] = 52                     # RAND wire
    crc = 0
    for i in range(15):
        crc = calc_crc(crc, W[i], 0x99)
    W[15] = crc & 0xFF
    return W


def decode_packet(W):
    """La tupla che rfmRX/rfmCheck devono restituire per il pacchetto craftato."""
    S = list(W)
    for i in range(15):
        if i < 1 or i > 8:
            S[i] = (S[i] - S[14] // 2) & 0xFF
    d = lambda a, b: (S[a] << 8) + S[b]
    def s16(v):
        return v - 0x10000 if v >= 0x8000 else v
    return [chr(S[0]), s16(d(1, 2)), s16(d(3, 4)), s16(d(5, 6)), s16(d(7, 8)),
            S[9], S[11], S[12], S[13]]


def craft_resp(log_text):
    """Costruisce il file di risposte: pacchetto valido nelle 16 letture 0xB000."""
    cmds = log_text.splitlines()
    b000 = [i for i, l in enumerate(cmds) if l == "CMD b000"]
    if len(b000) != 16:
        return None
    pkt = craft_packet()
    resp = [0] * len(cmds)
    for k, i in enumerate(b000):
        resp[i] = pkt[k]
    return resp


def write_resp(name, resp):
    f = WORK / f"resp_{name}.txt"
    f.write_text("\n".join(f"{v:04x}" for v in resp) + "\n")
    return f


def normalize_stdout(text):
    """Il contatore di timeout dipende dal limite d'attesa (9000000 vs 20000):
    si normalizza per confrontare il comportamento, non il numero."""
    text = re.sub(r"timeout= \d+", "timeout= N", text)
    text = re.sub(r"TEMPO SCADUTO \d+", "TEMPO SCADUTO N", text)
    return text


def check_eq(phase, resp_file):
    """Equivalenza orig-vs-new per una fase della vecchia API."""
    golden = run_phase("orig", phase, resp_file)
    mine = run_phase("new", phase, resp_file)
    same_cmds = golden["cmds"] == mine["cmds"]
    same_json = golden["json"] == mine["json"]
    same_out = (normalize_stdout(golden["stdout"])
                == normalize_stdout(mine["stdout"]))
    ok = same_cmds and same_json and same_out and golden["rc"] == 0 and mine["rc"] == 0
    print(f"[{phase}] {'OK' if ok else 'DIVERGENZA'} "
          f"(cmd={'=' if same_cmds else '!'}, json={'=' if same_json else '!'}, "
          f"stdout={'=' if same_out else '!'}, rc={golden['rc']}/{mine['rc']})")
    if not ok:
        if not same_cmds:
            g = golden["cmds"].splitlines()
            m = mine["cmds"].splitlines()
            for i in range(max(len(g), len(m))):
                a = g[i] if i < len(g) else "<fine>"
                b = m[i] if i < len(m) else "<fine>"
                if a != b:
                    print(f"  cmd diff @ {i}: orig={a} new={b}")
        if not same_json:
            print("  json orig:", golden["json"])
            print("  json new :", mine["json"])
        if not same_out:
            print("  stdout orig:", repr(golden["stdout"][-300:]))
            print("  stdout new :", repr(mine["stdout"][-300:]))
        if mine["rc"] != 0:
            print("  stderr new:", mine["stderr"][-500:])
    return ok


def check_new(phase, nbytes, need_packet=True, tail=(), extra_json=None):
    """Fase solo-nuovo: sequenza di comandi attesa + pacchetto + statistiche."""
    probe = run_phase("new", phase, None)
    if probe["rc"] != 0:
        print(f"[{phase}] probe FALLITO:\n{probe['stderr']}")
        return False

    resp_file = None
    if need_packet:
        resp = craft_resp(probe["cmds"])
        if resp is None:
            print(f"[{phase}] PROBLEMA: attese 16 CMD b000 nel probe")
            return False
        resp_file = write_resp(phase, resp)

    r = run_phase("new", phase, resp_file)
    expected_cmds = ([f"CMD {v:04x}" for v in INIT_CMDS]
                     + ["CMD 0000"] + ["CMD b000"] * nbytes
                     + THREAD_RITUAL + list(tail))
    ok_cmds = r["cmds"].splitlines() == expected_cmds

    import json as _json
    got = _json.loads(r["json"]) if r["json"] else {}
    expected_json = dict(extra_json or {})
    if need_packet:
        expected_json["check"] = decode_packet(craft_packet())
        expected_json["stats"] = [1, 1, 0, 0, 0]
    else:
        expected_json["check"] = None
        expected_json["stats"] = [1, 0, 0, 1, 0]
    ok_json = got == expected_json
    ok = ok_cmds and ok_json and r["rc"] == 0
    print(f"[{phase}] {'OK' if ok else 'DIVERGENZA'} "
          f"(cmd={'=' if ok_cmds else '!'}, json={'=' if ok_json else '!'}, rc={r['rc']})")
    if not ok:
        if not ok_cmds:
            print("  cmd attesi:", expected_cmds)
            print("  cmd reali :", r["cmds"].splitlines())
        if not ok_json:
            print("  json reale:", r["json"])
    return ok


def main():
    if not ORIG_C.exists():
        sys.exit(f"ERRORE: non trovo il modulo originale {ORIG_C}")
    if not build():
        sys.exit(1)
    all_ok = True

    # --- 1. equivalenza orig-vs-new (API storica) ---
    for phase in ["init", "tx", "rx-timeout"]:
        if not check_eq(phase, None):
            all_ok = False

    # rx-mine con pacchetto valido (le risposte si posizionano dal probe orig)
    probe = run_phase("orig", "rx-mine", None)
    resp = craft_resp(probe["cmds"])
    if resp is None or not check_eq("rx-mine", write_resp("rx-mine", resp)):
        all_ok = False

    # --- 2. fasi solo-nuovo (thread rifatto, v. README) ---
    # "thread": il rfmWr finale verifica che Python acceda al bus anche
    # col thread attivo (atteso un comando 0000 in coda al log)
    if not check_new("thread", 16, need_packet=True, tail=["CMD 0000"],
                     extra_json={"wr0": 0}):
        all_ok = False
    if not check_new("thread-paced", 16, need_packet=True):
        all_ok = False
    if not check_new("thread-abort", 3, need_packet=False):
        all_ok = False

    print()
    print("ESITO:", "TUTTO OK — equivalenza mantenuta e thread verificato"
          if all_ok else "DIVERGENZE PRESENTI (vedi sopra)")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
