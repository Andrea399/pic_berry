"""phases.py — fasi di test identiche per il modulo ORIGINALE (bcm2835)
e per il NUOVO (spidev). Ogni fase stampa "JSON:{...}" con i valori di
ritorno; i comandi SPI finiscono nel log di fake_common.h (PEB_LOG)."""
import json
import sys
import time

import PeB

phase = sys.argv[1]
out = {}


def show(name, val):
    if isinstance(val, bytes):
        val = val.hex()
    elif isinstance(val, tuple):
        val = list(val)
    out[name] = val


if phase == "init":
    PeB.spiInit()
    PeB.rfmInit()
    PeB.rfmEn()
    PeB.rfmDe()
    show("ti", PeB.rfmTi())
    show("wr0", PeB.rfmWr(0x0000))
    show("say", PeB.say_hello("ciao"))
elif phase == "tx":
    PeB.spiInit()
    PeB.rfmInit()
    PeB.rfmTX('S', 258, 772, 1286, 1790, 120, 10, 2, 1, 77)
elif phase == "rx-mine":
    PeB.spiInit()
    PeB.rfmInit()
    show("rx", PeB.rfmRX(False, 10, 1, 77))
elif phase == "rx-timeout":
    PeB.spiInit()
    PeB.rfmInit()
    show("rx", PeB.rfmRX(1, 10, 1, 77))
elif phase == "thread":
    PeB.spiInit()
    PeB.rfmInit()
    PeB.rfmStart()
    time.sleep(0.3)
    show("check", PeB.rfmCheck())
    show("stats", PeB.rfmStats())
    show("wr0", PeB.rfmWr(0x0000))
elif phase == "thread-paced":
    # pattern a becchi: il thread deve aspettare nIRQ basso PRIMA di
    # ogni byte (lettura byte-per-byte, non in burst)
    PeB.spiInit()
    PeB.rfmInit()
    PeB.rfmStart()
    time.sleep(0.3)
    show("check", PeB.rfmCheck())
    show("stats", PeB.rfmStats())
elif phase == "thread-abort":
    # i byte finiscono dopo il terzo: il thread deve abortire con
    # il timeout per byte e resettare la FIFO
    PeB.spiInit()
    PeB.rfmInit()
    PeB.rfmStart()
    time.sleep(0.5)
    show("check", PeB.rfmCheck())
    show("stats", PeB.rfmStats())
else:
    raise SystemExit("fase sconosciuta: " + phase)

print("JSON:" + json.dumps(out))
