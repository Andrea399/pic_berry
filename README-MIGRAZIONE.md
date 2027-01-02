# Pic & Berry — migrazione a Trixie 32-bit con modulo PeB su spidev

Questo pacchetto sostituisce il cuore hardware del progetto (il modulo C
`PeB`) mantenendo **la stessa API Python e lo stesso protocollo radio**,
eliminando la dipendenza dalla libreria `bcm2835` e l'esecuzione come root.

| | Vecchio (PeBmodule.c) | Nuovo (PeBmodule_spidev.c) |
|---|---|---|
| Accesso SPI | registri mappati via `/dev/mem` (libbcm2835) | `/dev/spidev0.1` (CE1, pin 26) |
| Lettura nIRQ (GPIO22/pin 15) | `bcm2835_gpio_lev` | `/dev/gpiochip0` via ioctl |
| Permessi | **root obbligatorio** | utente normale nei gruppi `spi` e `gpio` |
| Dipendenze | libbcm2835 1.75 (ferma dal 2020) | solo libc e header kernel |
| Config richiesta | nessuna (bus bypassato) | **SPI abilitato** con raspi-config |

`Pic_Berry.py` **non cambia di una riga**: `import PeB` e tutte le funzioni
(`spiInit`, `rfmInit`, `rfmTX`, `rfmRX`, `rfmStart`, `rfmCheck`, `rfmEn`,
`rfmDe`, `rfmTi`, `rfmWr`, `say_hello`) hanno firma e semantica identiche.
Identica anche la sequenza di comandi a 16 bit verso l'RFM12b (banda 433 MHz,
434,15 MHz, 4,8 kbps, sync 0x2DD4, criptazione con RAND, CRC 0x99): i moduli
PIC remoti non si accorgono di nulla.

> **Versione 3.1.1 (2 gennaio 2027) — fix della ricezione asincrona.**
> Il test sul hardware ha rivelato che il thread di ricezione del modulo
> originale (dic 2025) **non poteva funzionare**: leggeva i 16 byte del
> pacchetto in burst appena nIRQ scendeva, ma la FIFO dell'RFM12b è
> profonda 2 byte e a 4,8 kbps ne arriva uno ogni ~1,7 ms → il burst
> leggeva 2 byte validi e 14 di spazzatura → CRC sempre errato → nessun
> pacchetto asincrono consegnato, mai (e il reset FIFO a metà pacchetto
> poteva corrompere anche le risposte alle interrogazioni). In più
> `rfmCheck()` restituiva i 16 byte grezzi mentre `leggiReq()` in
> Pic_Berry.py si aspetta i dati già decodificati. Il 3.1.1 corregge
> entrambi (dettaglio in "Differenze volute").
>
> **Versione 3.1.2 (2 gennaio 2027) — poll del thread a 2 ms.** Con il
> poll a 5 ms il thread rischiava di svegliarsi troppo tardi: la FIFO
> da 2 byte va in overrun ~5 ms dopo il primo byte, quindi serve margine
> (v. punto 12). Il test radio sul B+ (interrogazione sincrona di 4
> dispositivi su 5 OK, dati decodificati corretti) ha validato lo stack;
> l'ascolto asincrono "muto" del primo test era invece il test stesso
> che non riaccendeva la FIFO dopo l'ultima `rfmRX` (`rfmEn` mancante),
> non un difetto della radio.
>
> **Versione 3.1.3 (2 gennaio 2027) — fix del deadlock "wait for pin
> high".** Il secondo test sul hardware ha mostrato il difetto residuo:
> un pacchetto consegnato dal thread e poi sordità totale. Cause: dopo
> ogni pacchetto il thread attendeva che nIRQ tornasse alto, ma durante
> un burst fitto di ritrasmissioni (o con un byte di rumore) la FIFO
> andava in overrun con nIRQ bloccato basso → il thread non tornava mai
> al loop (v. punto 13). Eliminata ogni attesa senza limite: ora tutte
> le attese sono a tempo (clock monocrono, non a conteggio di poll — su
> CPU lente un conteggio fisso non ha durata affidabile) e dopo ogni
> evento il thread esegue il rituale di `rfmEn`.
>
> Se avevi già installato una versione precedente: rilancia
> `bash install-2026.sh`, ora forza la reinstallazione del modulo.

## Contenuto

```
<cartella del progetto>/
├── README-MIGRAZIONE.md      ← questo file
├── install-2026.sh           ← installazione automatica (vedi sotto)
├── peb.service               ← unit systemd (template, lo compila lo script)
├── test_peb.py               ← test hardware da fare al primo avvio
├── Pic_Berry.py              ← il programma principale (invariato)
├── Pic_Berry_C.py            ← la tua configurazione (utente, DB, radio)
├── conf.py                   ← tool di amministrazione (tabella devices + radio)
├── module-spidev/
│   ├── PeBmodule_spidev.c    ← il nuovo modulo (stessa API di PeBmodule.c)
│   ├── rfm12b.h              ← copia dell'header originale del protocollo
│   ├── setup.py              ← build del modulo (nessuna libreria esterna)
│   ├── pyproject.toml
│   └── test-equivalenza/     ← harness che dimostra la fedeltà del port
└── module/                   ← il vecchio modulo bcm2835 (rollback + test)
```

## Installazione (immagine Raspberry Pi OS Trixie 32-bit Lite, dic 2026)

1. Unisci il contenuto di questa cartella alla radice del progetto
   (i file `install-2026.sh`, `peb.service`, `test_peb.py` e la cartella
   `module-spidev/` finiscono accanto a `Pic_Berry.py` e alla vecchia
   `module/` del repo, che resta al suo posto per il rollback).
2. Da SSH:

```bash
bash install-2026.sh
```

Lo script: installa i pacchetti apt (`python3-mysqldb`, `python3-paho-mqtt`,
`python3-dateutil`, `python3-gpiozero`, `mariadb-server`, `mosquitto`,
`python3-dev`, `gcc`), abilita il SPI, mette l'utente nei gruppi `spi`/`gpio`,
crea `peb-venv`, compila il modulo e installa `peb.service`.

3. Al primo avvio fai il test radio: `peb-venv/bin/python test_peb.py`
4. Avvia: `sudo systemctl start peb` — log: `journalctl -u peb -f`

Installazione manuale (senza script), in sintesi:

```bash
sudo apt install python3-venv python3-dev gcc python3-mysqldb \
                 python3-paho-mqtt python3-dateutil python3-gpiozero
sudo raspi-config nonint do_spi 0
sudo usermod -aG spi,gpio $USER        # poi riloggarsi
python3 -m venv --system-site-packages peb-venv
peb-venv/bin/pip install ./module-spidev
# servizio: adatta peb.service (utente e percorsi) e copialo in
# /etc/systemd/system/, poi systemctl daemon-reload && systemctl enable peb
```

## Differenze volute rispetto all'originale

Sono le uniche differenze di comportamento, tutte miglioramenti invisibili
al protocollo:

1. **`spiInit()` in caso di errore solleva `PeB.error`** con un messaggio
   utile (l'originale faceva `exit(1)`, uccidendo Python senza traceback).
2. **GIL rilasciato durante le attese radio** di `rfmTX`/`rfmRX`: gli altri
   thread Python (server TCP per il PHP, callback MQTT) non si bloccano più
   mentre il C aspetta la radio. Il thread di ricezione in C non è toccato
   (non ha mai usato il GIL).
3. **`rfmStart()` è idempotente**: una seconda chiamata non crea un secondo
   thread (nell'originale ne partiva un altro, con buffer condiviso corrotto).
4. **Corretto un leak di memoria** nel percorso "pacchetto non mio" di
   `rfmRX` (l'originale non liberava `resdata`).
5. Il modulo si compila con **`-funsigned-char`** (vedi `setup.py`): su ARM
   è il comportamento nativo — `char` è unsigned sul Pi — ma reso esplicito
   il modulo ha la stessa semantita anche compilato altrove. L'originale su
   x86 avrebbe CRC e criptazione diversi: non è un problema sul Pi, ma era
   la fonte della differenza apparente nei test (v. sotto).

**Dalla versione 3.1.1** (fix ricezione asincrona, 2 gennaio 2027):

6. **Il thread di ricezione legge byte per byte**: prima di ogni byte
   aspetta nIRQ basso (con timeout di 60 ms per byte, per non bloccare il
   bus se il pacchetto muore a metà). Il burst-read dell'originale non
   poteva funzionare: FIFO da 2 byte, byte ogni ~1,7 ms → CRC sempre
   errato → `rfmCheck()` non consegnava mai nulla.
7. **`rfmCheck()` restituisce la tupla decodificata** `(c1,d1,d2,d3,d4,
   c2,From,Net,Pwd)` — esattamente il formato che `leggiReq()` in
   Pic_Berry.py si aspetta (prima: 16 byte grezzi, che leggiReq non
   interpretava).
8. **Il thread filtra i pacchetti "per me"** come fa `rfmRX`: l'ID radio
   (To/Net/Pwd) lo impara dalle chiamate `rfmTX`/`rfmRX` di Python.
9. **`rfmRX` tiene il mutex SPI per tutta la lettura**: il thread non può
   più intromettersi sulle risposte alle interrogazioni.
10. **Attese di `rfmRX` limitate e paced** (~1 s max invece dello spin da
    9M di iterazioni: con bcm2835 durava ~0,2 s, con la lettura GPIO via
    ioctl sarebbe stato un hang di decine di secondi).
11. Nuovo metodo **`rfmStats()`**: `(eventi_nIRQ, pacchetti_ok,
    CRC_errati, abortiti, non_per_me)` — usato da `test_peb.py` per la
    diagnostica radio.
12. **Poll del thread a 2 ms** (3.1.2): la FIFO dell'RFM12b tiene 2 byte
    e a 4,8 kbps il terzo byte arriva ~5 ms dopo il primo → il thread
    deve reagire in meno di ~5 ms o perde l'inizio del pacchetto
    (overrun). Con il poll a 2 ms il ritardo di sveglia resta ~2-3 ms,
    con margine; il costo è una lettura ioctl ogni 2 ms (trascurabile).
13. **Nessuna attesa senza limite + rituale `rfmEn` nel thread** (3.1.3):
    dopo ogni evento il 3.1.2 attendeva che nIRQ tornasse alto — ma con
    un burst fitto di ritrasmissioni (o un byte di rumore) la FIFO andava
    in overrun e nIRQ restava basso per sempre → il thread si bloccava
    lì definitivamente (un pacchetto ricevuto, poi sordità totale: era
    esattamente il sintomo osservato sul B+). Ora: attese tutte a tempo
    reale via clock monocrono (10 ms per byte nel thread; 1 s il primo
    byte di `rfmRX`, 10 ms i successivi), e dopo ogni pacchetto o abort
    il thread esegue lo stesso rituale di `rfmEn` (CA81, CA83, 82d9,
    status con reinizializzazione se il bit POR è attivo) — il
    "riparatore" messo a punto sul campo negli anni del sistema
    originale, che ora gira anche in automatico dopo ogni evento.

In più: `PeB.__version__` espone la versione del modulo.

## Verifica di equivalenza (già eseguita)

`module-spidev/test-equivalenza/` contiene l'harness usato per verificare
il port: entrambi i moduli compilati con trasporti simulati identici
(risposte SPI e pin nIRQ pilotati dallo stesso script), guidati dalla
stessa sequenza di chiamate. Su **Python 3.13** (come sul Pi):

**Equivalenza orig-vs-new** (log comandi SPI + stdout + valori di ritorno
identici; il contatore di timeout è normalizzato perché il nuovo modulo
usa l'attesa paced del punto 10):

| Fase | Cosa copre |
|---|---|
| `init` | spiInit, rfmInit (15 comandi di config), rfmEn, rfmDe, rfmTi, rfmWr |
| `tx` | rfmTX completo: criptazione con RAND, CRC, preambolo, sync, 16 byte |
| `rx-mine` | rfmRX: FIFO, CRC, decriptazione, check destinazione, tupla di ritorno |
| `rx-timeout` | rfmRX con attesa ack scaduta (percorso di timeout) |

**Solo-nuovo** (il thread 3.1.1 è volutamente diverso dall'originale:
si verifica la sequenza esatta dei comandi, il pacchetto decodificato e
le statistiche):

| Fase | Cosa copre |
|---|---|
| `thread` | pacchetto ricevuto dal thread → `rfmCheck()` restituisce la tupla decodificata, statistiche sane, e Python accede al bus col thread attivo |
| `thread-paced` | nIRQ scende prima di OGNI byte: dimostra la lettura byte-per-byte (non burst) |
| `thread-abort` | il pacchetto muore al terzo byte: abort pulito con reset FIFO |

Esempio di risultato (identico nei due moduli per `rfmRX`, e in uscita dal
thread per `rfmCheck`):

- `rfmRX` → `('S', 258, 772, 1286, 1800, 99, 2, 1, 77)`
- `rfmCheck()` → `('S', 258, 772, 1286, 1800, 99, 2, 1, 77)` (3.1.1; il 3.1.0 restituiva i byte grezzi)
- `rfmStats()` → `(1, 1, 0, 0, 0)`

Per rieseguirlo (serve `gcc` e `python3-dev`):

```bash
PEB_TEST_PYTHON=python3.13 python3 module-spidev/test-equivalenza/drive.py
```

## Strumenti: conf.py

Tool interattivo per modificare i record della tabella `devices` e inviare
configrazioni ai moduli PIC via radio. Versione aggiornata per lo stack
Trixie (gennaio 2027): niente `eval(input())` (Invio accetta il valore
proposto, gli errori di battitura non mandano in crash), niente RPi.GPIO,
SQL parametrizzato, radio opzionale (senza radio resta utilizzabile la
modifica del database), messaggi d'errore chiari.

```bash
sudo systemctl stop peb          # se si usa la radio
peb-venv/bin/python conf.py      # NON "python conf.py": i moduli stanno nel venv
```

## Rollback

Il vecchio modulo continua a funzionare (richiede root e `libbcm2835-dev`):
il suo sorgente resta in `module/` insieme a questo pacchetto.

```bash
sudo apt install libbcm2835-dev
peb-venv/bin/pip install --force-reinstall ./module/
# e nel servizio systemd: User=root, poi systemctl daemon-reload
```

## Note

- **SPI va abilitato** con raspi-config: il vecchio modulo bypassava il
  kernel con `/dev/mem`, il nuovo usa il driver ufficiale (`/dev/spidev0.1`,
  CE1 = pin 26). Con `dtparam=spi=on` il kernel espone sia spidev0.0 che
  spidev0.1: il tuo cablaggio non cambia.
- La velocità SPI richiesta è 1.953.125 Hz = 250 MHz/128, identica al
  `BCM2835_SPI_CLOCK_DIVIDER_128` dell'originale sul Pi 1 B+.
- Il vecchio `PeB.sh` (SysV, utente `pi`, `sudo python`) va rimosso: su
  Trixie non esiste `python` (solo `python3`) né l'utente `pi`, e systemd
  lo sostituisce integralmente.
- Il vecchio modulo resta in `module/` come rollback (da ricompilare con
  `libbcm2835-dev`, v. sopra); il nuovo si compila in ~10 s sul B+ senza
  dipendenze.
