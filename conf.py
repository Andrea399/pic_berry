#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
conf.py — strumento di amministrazione di Pic & Berry (versione Trixie).

Permette di:
  0. modificare i record della tabella `devices` del database
     (nome, indirizzo, rete, password, config, strconf)
  1. inviare la configurazione a un modulo PIC via radio
     (cambio indirizzo o invio configurazioni)

Uso (dal venv del progetto, servizio peb fermo se si usa la radio):

    sudo systemctl stop peb
    peb-venv/bin/python conf.py

Non usare "python conf.py": i moduli PeB e MySQLdb stanno nel venv.

Basato sul conf.py originale, con queste correzioni (gennaio 2027):
  - niente eval(input(...)): Invio accetta il valore proposto, gli errori
    di battitura non mandano in crash lo script
  - niente RPi.GPIO (rimosso dallo stack Trixie): l'opzione non valida
    del menu non genera piu' NameError
  - connessione al DB con messaggi chiari (manca il DB? lanciare install.py)
  - SQL parametrizzato invece di stringhe %-formattate
  - la radio e' opzionale: senza radio (o con il modulo assente) resta
    utilizzabile la modifica del database
"""

import os
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import MySQLdb
try:
    import PeB
except ImportError:
    sys.exit("ERRORE: modulo PeB non trovato — esegui con:\n    peb-venv/bin/python conf.py")

try:
    from Pic_Berry_C import dbUser, passMy
except ImportError:
    sys.exit("ERRORE: Pic_Berry_C.py non trovato accanto a conf.py")

MyID = []


# ---------- funzioni radio (identiche all'originale) ----------

def initRadio():
    PeB.spiInit()
    PeB.rfmInit()
    return


def checkRX(timeout, deviceAtteso=255):
    """Attende la risposta e controlla che arrivi dal dispositivo atteso."""
    global MyID
    PeB.rfmEn()
    strRep = PeB.rfmRX(timeout, *MyID)
    if deviceAtteso == 255:
        return strRep
    if (strRep is not None and strRep[6] != deviceAtteso):
        print("risponditore: " + str(strRep[6]) + " atteso da: " + str(deviceAtteso))
        return None
    return strRep


def confPic(device, deviceOld):
    """Cambia l'indirizzo di un modulo PIC (comando 'C')."""
    pack = ["C"] + device[1:5] + [0, deviceOld, MyID[0], MyID[1], MyID[2]]
    print(pack)
    PeB.rfmTX(*pack)
    return checkRX(True, device[1])


def confPicW(device):
    """Invia configurazioni a un modulo PIC (comando 'D')."""
    print(device)
    pack = ["D"] + device[4:7] + [0, 0, device[1], MyID[0], MyID[1], MyID[2]]
    print(pack)
    PeB.rfmTX(*pack)
    return checkRX(True, device[1])


# ---------- helper di input ----------

def chiedi_int(prompt, attuale):
    """Chiede un intero; Invio accetta il valore attuale."""
    while True:
        v = input(f"\n{prompt}: {attuale} diventa: ").strip()
        if not v:
            return attuale
        try:
            return int(v)
        except ValueError:
            print("  valore non valido (serve un numero) — riprova o premi INVIO per confermare")


def chiedi_str(prompt, attuale):
    """Chiede una stringa; Invio accetta il valore attuale."""
    v = input(f"\n{prompt}: {attuale} diventa: ").strip()
    return v if v else attuale


def scegli_device(devices):
    """Chiede il numero del device (1 = io) con controllo dei limiti."""
    while True:
        v = input("\n device da configurare (io = 1): ").strip()
        try:
            n = int(v)
        except ValueError:
            print("  serve un numero")
            continue
        if 1 <= n <= len(devices):
            return n - 1
        print(f"  numero fuori range (1..{len(devices)})")


# ---------- avvio ----------

print("Pic & Berry — configurazione  (PeB", getattr(PeB, "__version__", "?"), ")")

try:
    r = subprocess.run(["systemctl", "is-active", "--quiet", "peb"],
                       capture_output=True)
    if r.returncode == 0:
        print("\nATTENZIONE: il servizio 'peb' e' ATTIVO: fermalo prima di usare la radio")
        print("  sudo systemctl stop peb")
except Exception:
    pass

# connessione al database
try:
    db = MySQLdb.connect(host="localhost", user=dbUser, passwd=passMy, db="pic_berry")
except Exception as e:
    sys.exit(f"ERRORE di connessione al database: {e}\n"
             "  Il database esiste? Se no:  peb-venv/bin/python install.py\n"
             "  Credenziali in Pic_Berry_C.py (dbUser/passMy)")
cursore = db.cursor()
try:
    cursore.execute("SELECT * FROM devices;")
    devices = list(cursore.fetchall())
except Exception as e:
    sys.exit(f"ERRORE lettura tabella devices: {e}\n"
             "  Tabelle mancanti? lancia:  peb-venv/bin/python install.py")

if not devices or devices[0][0] != 'io':
    sys.exit("ERRORE: la tabella devices non contiene il record 'io' (il Raspberry).\n"
             "Controlla la tabella o rilancia install.py")

MyID = list(devices[0][1:4])     # [adr, net, pwd] del Raspberry
print("ID radio del Raspberry:", MyID)

# la radio e' opzionale (serve solo per l'opzione 1)
radio_ok = True
try:
    initRadio()
except Exception as e:
    radio_ok = False
    print(f"\nRadio non disponibile ({e})")
    print("Potrai solo modificare il database (opzione 0).")

# ---------- menu principale ----------

req = None
print("\nCTRL+c per uscire")
try:
    while True:
        print("\n")
        for i in devices:
            print(i)
        azione = input("\nCosa vuoi fare?  0-> modificare impostazioni database,"
                       " 1-> inviare configurazione al modulo: ").strip()
        if azione == "0":
            dToC = scegli_device(devices)
            devToConf = list(devices[dToC])
            print("\nSTAI MODIFICANDO IL RECORD:")
            print(devToConf)
            devMod0 = chiedi_str("device",  devToConf[0])
            devMod1 = chiedi_int("adr",     devToConf[1])
            devMod2 = chiedi_int("net",     devToConf[2])
            devMod3 = chiedi_int("pwd",     devToConf[3])
            devMod4 = chiedi_int("config",  devToConf[4])
            devMod5 = chiedi_int("config1", devToConf[5])
            devMod6 = chiedi_int("config2", devToConf[6])
            devMod9 = chiedi_str("strconf", devToConf[9])
            sql = ("UPDATE devices SET device=%s, adr=%s, net=%s, pwd=%s, "
                   "config=%s, config1=%s, config2=%s, strconf=%s WHERE adr=%s")
            cursore.execute(sql, (devMod0, devMod1, devMod2, devMod3,
                                  devMod4, devMod5, devMod6, devMod9, devToConf[1]))
            db.commit()
            cursore.execute("SELECT * FROM devices;")
            devices = list(cursore.fetchall())
            print("record aggiornato")
        elif azione == "1":
            if not radio_ok:
                print("radio non disponibile: usa prima l'opzione 0 o sistemare la radio")
                continue
            dToC = scegli_device(devices)
            devToConf = list(devices[dToC])
            a = input(" scegli cosa fare: c(cambia indirizzo),"
                      " d(invia configurazioni), x(esci): ").strip().lower()
            if a == "c":
                vecchio = chiedi_int("vecchio indirizzo del modulo " + str(devToConf), devToConf[1])
                req = confPic(devToConf, vecchio)
            elif a == "d":
                req = confPicW(devToConf)
            elif a == "x":
                break
            else:
                print("opzione non valida")
            print(req)
        elif azione in ("x", "q"):
            break
        elif azione == "":
            continue
        else:
            print("scelta non valida: 0, 1 (CTRL+c per uscire)")
except KeyboardInterrupt:
    print("\nuscita")
finally:
    db.close()
    print("database chiuso — fine")
