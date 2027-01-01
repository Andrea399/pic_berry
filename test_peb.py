#!/usr/bin/env python3
"""Test hardware del modulo PeB (spidev) — da eseguire sul Raspberry Pi.

Uso (dopo install-2026.sh, e col servizio peb FERMO):

    sudo systemctl stop peb        # se attivo: un solo processo per radio!
    peb-venv/bin/python test_peb.py [indirizzi-dispositivi...]

Senza argomenti interroga i dispositivi trovati nel DB (tabella devices);
se il DB non e' ancora configurato prova gli indirizzi 2 e 3 (fotov/scambio
come da install.py). L'interrogazione e' la stessa 'R' (richiesta lettura)
che Pic_Berry.py fa in reqData: read-only, non modifica nulla.

Fasi:
  1. liveness: lettura dello status PRIMA dell'init — se il bit POR
     (0x4000) e' attivo il modulo e' appena stato alimentato e risponde
  2. rfmInit + status dopo init + livello nIRQ
  3. TEST ATTIVO sincrono: interroga i moduli PIC via rfmTX+rfmRX
  4. TEST ASINCRONO: riaccende la FIFO con rfmEn (rfmRX la lascia spenta
     per design: e' il motivo per cui un ascolto senza rfmEn resta muto),
     interroga un dispositivo SENZA leggerne la risposta da Python e
     lascia che sia il thread C a catturarla (i PIC ritrasmettono la
     risposta piu' volte, quindi il thread ha diverse occasioni)
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import PeB
except ImportError:
    sys.exit("ERRORE: modulo PeB non installato nel venv — esegui prima install-2026.sh")

print("PeB", getattr(PeB, "__version__", "?"))
if not getattr(PeB, "__version__", "").startswith("3.1.3"):
    sys.exit("ERRORE: versione vecchia del modulo — rilancia install-2026.sh")

try:
    from Pic_Berry_C import io, net, pwd
except ImportError:
    sys.exit("ERRORE: Pic_Berry_C.py non trovato accanto a test_peb.py")
MyID = (io, net, pwd)
print(f"ID radio del Raspberry: To={io} Net={net} Pwd={pwd}")

try:
    if subprocess.run(["systemctl", "is-active", "--quiet", "peb"]).returncode == 0:
        print("\nATTENZIONE: il servizio 'peb' risulta ATTIVO.")
        print("Due processi sulla stessa radio si disturbano: fermane uno.")
        print("  sudo systemctl stop peb")
except Exception:
    pass


def dispositivi():
    """Indirizzi da interrogare: argomenti > DB > default [2, 3]."""
    if len(sys.argv) > 1:
        return [int(a) for a in sys.argv[1:]]
    try:
        import MySQLdb
        from Pic_Berry_C import dbUser, passMy
        db = MySQLdb.connect(host="localhost", user=dbUser, passwd=passMy, db="pic_berry")
        c = db.cursor()
        c.execute("SELECT adr FROM devices WHERE device != 'io' ORDER BY adr")
        addrs = [int(r[0]) for r in c.fetchall()]
        db.close()
        if addrs:
            print("dispositivi dal DB:", addrs)
            return addrs
    except Exception as e:
        print(f"(DB non disponibile: {e})")
    print("uso gli indirizzi di default 2 e 3 (fotov, scambio)")
    return [2, 3]


# ---------- 1-2. liveness e inizializzazione ----------
try:
    PeB.spiInit()
except Exception as e:
    sys.exit(
        f"ERRORE spiInit: {e}\n"
        "  Controlla:\n"
        "  - SPI abilitato:        sudo raspi-config -> Interface Options -> SPI\n"
        "  - utente nei gruppi:    sudo usermod -aG spi,gpio $USER  (poi riloggarsi)\n"
        "  - cablaggio su CE1:     /dev/spidev0.1 = pin 26 (CE1), nIRQ = pin 15 (GPIO22)"
    )

s0 = PeB.rfmWr(0x0000) & 0xFFFF
if s0 & 0x4000:
    print(f"status prima dell'init: 0x{s0:04x}  -> bit POR attivo: MODULO VIVO (appena alimentato)")
else:
    print(f"status prima dell'init: 0x{s0:04x}  (POR non attivo: gia' inizializzato oppure silente)")
    print("   Nota: dopo un riavvio del Pi il bit POR deve apparire; se la radio")
    print("   risponde alle interrogazioni qui sotto, il modulo e' comunque vivo.")

PeB.rfmInit()
s1 = PeB.rfmWr(0x0000) & 0xFFFF
print(f"status dopo l'init:    0x{s1:04x}")
print("nIRQ (GPIO22):", "LOW" if PeB.rfmTi() else "HIGH", "(HIGH = idle, e' lo stato normale)")
if s1 in (0x0000, 0xFFFF) and not (s0 & 0x4000):
    print("ATTENZIONE: status piatto e niente POR -> controllare alimentazione (3,3 V) e cablaggio")

# ---------- 3. test attivo sincrono: interrogazione moduli PIC ----------
TUTTI = dispositivi()
print("\n--- TEST ATTIVO (sincrono): interrogazione moduli PIC (10 tentativi ciascuno) ---")
risposti = []
for adr in TUTTI:
    pack = ['R', 0, 0, 0, 0, 0, adr, MyID[0], MyID[1], MyID[2]]
    risp = None
    for tent in range(10):
        PeB.rfmTX(*pack)
        PeB.rfmEn()
        r = PeB.rfmRX(1, *MyID)
        if r is not None and r[6] == adr:      # come checkRX: guarda il mittente
            risp = (r, tent + 1)
            break
    if risp:
        print(f"  dispositivo {adr}: RISPOSTA al tentativo {risp[1]}: {risp[0]}  -> RADIO OK")
        risposti.append(adr)
    else:
        print(f"  dispositivo {adr}: nessuna risposta")

mancanti = [a for a in TUTTI if a not in risposti]
if mancanti:
    print(f"  (senza risposta: {mancanti} — la radio e' OK se altri rispondono:")
    print("   controllare alimentazione/batteria/antenna di quei moduli)")

# ---------- 4. test asincrono: la risposta la deve catturare il thread C ----------
print("\n--- TEST ASINCRONO (20 s): risposta catturata dal thread C ---")
rc = PeB.rfmStart()
if rc != 0:
    print(f"ERRORE: rfmStart ha ritornato {rc} (thread di ricezione non partito)")
else:
    print("thread di ricezione avviato")
# rfmRX lascia il FIFO fill DISABILITATO (0xCA81, per design): senza
# rfmEn il modulo non accumula byte e nIRQ non scende mai — era il motivo
# per cui l'ascolto "passivo" di ieri restava a zero eventi.
PeB.rfmEn()

if risposti:
    target = risposti[0]
    print(f"interrogo il dispositivo {target} SENZA leggere la risposta da Python:")
    print("deve arrivare al thread C (che la ritrasmette piu' volte) e uscire da rfmCheck()")
    pack = ['R', 0, 0, 0, 0, 0, target, MyID[0], MyID[1], MyID[2]]
    PeB.rfmTX(*pack)
else:
    print("nessun dispositivo ha risposto prima: ascolto passivo")
    print("(vedra' solo i PIC che trasmettono di propria iniziativa, se esistono)")

t0 = time.time()
n = 0
while time.time() - t0 < 20:
    d = PeB.rfmCheck()
    if d:
        n += 1
        print(f"  pacchetto {n} (via thread): {d}")
    time.sleep(0.05)
irq, ok, crcerr, abort, reject = PeB.rfmStats()
print(f"statistiche thread: eventi nIRQ={irq}, pacchetti ok={ok}, "
      f"CRC errati={crcerr}, abortiti={abort}, non per me={reject}")

# ---------- verdetto ----------
print("\n--- ESITO ---")
if risposti and (ok > 0 or n > 0):
    print(f"RADIO OK AL 100%: interrogazione sincrona ({risposti}) e ricezione")
    print(f"asincrona ({ok} pacchetti consegnati dal thread) entrambe funzionanti.")
    print("Il sistema puo' partire: sudo systemctl start peb")
elif risposti:
    print(f"INTERROGAZIONE OK ({risposti}) ma il thread non ha consegnato nulla")
    print(f"(statistiche: nIRQ={irq}, ok={ok}, CRC errati={crcerr})")
    if crcerr > 0:
        print("CRC errati > 0: il thread sente la radio ma i pacchetti arrivano rovinati")
        print("→ possibile antenna debole o interferenze; riprova il test")
    elif irq == 0:
        print("zero eventi nIRQ: riporta questo output (anomalia)")
    else:
        print("eventi visti ma nessun pacchetto valido: riporta questo output")
elif ok > 0 or n > 0:
    print("RICEZIONE ASINCRONA OK ma nessun PIC ha risposto all'interrogazione")
    print("sincrona: strano — riporta questo output")
else:
    print("NESSUN TRAFFICO RADIO in nessuna modalita'")
    print("controlla alimentazione 3,3 V, cablaggio (MOSI/MISO/SCLK/nSEL/nIRQ),")
    print("antenna, e che i moduli PIC siano alimentati; poi riprova")
print("test completato")
