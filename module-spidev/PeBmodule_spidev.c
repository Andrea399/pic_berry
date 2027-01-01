/*
 * PeBmodule_spidev.c — PeB 3.1 (port da bcm2835 a /dev/spidev + gpiochip)
 *
 * Port fedele di module/PeBmodule.c: stessa API Python, stesse sequenze di
 * comandi SPI verso l'RFM12b, stesso protocollo radio (criptazione, CRC,
 * pacchetto da 16 byte, sync 0x2DD4). Cambia SOLO il trasporto hardware:
 *
 *   - SPI:       /dev/spidev0.1  (CE1 = pin 26, come BCM2835_SPI_CS1)
 *                ioctl SPI_IOC_MESSAGE, full-duplex 2 byte per comando
 *                a 16 bit, mode 0, MSB first, 1.953.125 Hz
 *                (250 MHz / 128 = BCM2835_SPI_CLOCK_DIVIDER_128 sul Pi 1 B+)
 *   - GPIO nIRQ: /dev/gpiochip0, linea 22 (pin fisico 15) via
 *                GPIO_GET_LINEHANDLE_IOCTL con pull-up
 *
 * Vantaggi: non serve root (bastano i gruppi "spi" e "gpio"), nessuna
 * dipendenza dalla libreria bcm2835 (ferma alla 1.75), nessun /dev/mem.
 *
 * Richiede: SPI abilitato (sudo raspi-config -> Interface Options -> SPI)
 * affinché esistano /dev/spidev0.0 e /dev/spidev0.1.
 *
 * Differenze volute rispetto all'originale (vedi README-MIGRAZIONE.md):
 *   - spiInit() in caso di errore solleva PeB.error invece di fare exit(1)
 *   - il GIL viene rilasciato durante le attese radio di rfmTX/rfmRX:
 *     gli altri thread Python (socket server, MQTT) restano reattivi
 *   - rfmStart() è idempotente: un secondo avvio non crea un secondo thread
 *   - rimosso un leak di memoria nel percorso "pacchetto non mio" di rfmRX
 *
 * 3.1.1 — fix della ricezione asincrona (2 gennaio 2027):
 *   - il thread legge il pacchetto BYTE PER BYTE (attesa di nIRQ basso
 *     prima di ogni byte): l'originale leggeva 16 byte in burst, ma la
 *     FIFO dell'RFM12b e' profonda 2 byte e a 4,8 kbps arriva un byte
 *     ogni ~1,7 ms -> il burst produceva CRC sempre errati e nessun
 *     pacchetto asincrono veniva mai consegnato (difetto presente anche
 *     nell'originale bcm2835 di dic-2025)
 *   - rfmCheck() restituisce la TUPLA DECODIFICA (c1,d1,d2,d3,d4,c2,
 *     From,Net,Pwd) come rfmRX: e' quello che leggiReq() in
 *     Pic_Berry.py si aspetta ("dati decodificati"); prima restituiva i
 *     16 byte grezzi e leggiReq non li interpretava
 *   - il thread filtra i pacchetti con CheckDest usando l'ID imparato
 *     dalle chiamate rfmTX/rfmRX (From/To, Net, Pwd), come fa rfmRX
 *   - rfmRX tiene il mutex SPI per tutta la durata: il thread non puo'
 *     piu' corrompere le risposte alle interrogazioni
 *   - le attese di rfmRX sono limitate (~1 s) e paced: l'originale
 *     faceva spin da 9M iterazioni, che con bcm2835 durava ~0,2 s ma con
 *     una lettura GPIO via ioctl (questo port) sarebbe durata decine di
 *     secondi
 *   - nuovo metodo rfmStats(): (eventi_nIRQ, pacchetti_ok, CRC_errati,
 *     abortiti, scartati_non_per_me) per la diagnostica
 *
 * 3.1.2 — poll del thread ridotto a 2 ms (2 gennaio 2027): la FIFO
 *   dell'RFM12b tiene 2 byte e a 4,8 kbps il terzo byte arriva ~5 ms
 *   dopo il primo; con il poll a 5 ms il thread rischiava di svegliarsi
 *   in ritardo e perdere l'inizio del pacchetto (overrun della FIFO).
 *
 * 3.1.3 — fix del deadlock "wait for pin high" (2 gennaio 2027, dal test
 *   sul hardware): dopo ogni pacchetto il thread attendeva che nIRQ
 *   tornasse alto, ma durante un burst fitto di ritrasmissioni (o con
 *   un byte di rumore) la FIFO andava in overrun mentre il thread era
 *   fermo li': nIRQ resta basso finché qualcuno non legge la FIFO ->
 *   il thread non tornava MAI al loop -> sordita' permanente (nel test
 *   sul Pi: un pacchetto consegnato e poi piu' nulla). Fix:
 *     - eliminata ogni attesa senza limite: tutte le attese sono a tempo
 *     (clock monocrono), non a conteggio di poll — 10 poll sul Pi 1
 *     (CPU lenta) potevano durare meno dell'intervallo di 1,7 ms tra i
 *     byte e far fallire la ricezione
 *   - dopo ogni evento (pacchetto o abort) il thread esegue lo stesso
 *     rituale di rfmEn: CA81, CA83, 82d9, lettura status con eventuale
 *     reinizializzazione se il bit POR e' attivo (il "rituale" messo a
 *     punto sul campo negli anni del sistema originale)
 */

/* Necessario per i formati "y#" di Py_BuildValue (Python < 3.13;
 * su 3.13 il controllo non esiste piu' e il define e' innocuo). */
#define Py_SSIZET_CLEAN 0
#define Py_SSIZE_T_CLEAN 0

#include <Python.h>
#include "rfm12b.h"     /* costanti del protocollo: C1, D1..D4, DEST, TRAS, NET, PWD, RAND, CRC, TIMEOUT, TIMEOUT_ACK, RFM_IRQ */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
#include <stdint.h>
#include <fcntl.h>
#include <errno.h>
#include <time.h>
#include <sys/ioctl.h>
#include <pthread.h>
#include <linux/spi/spidev.h>
#include <linux/gpio.h>

/* ---------------- Configurazione dispositivi ---------------- */
#ifndef PEB_SPI_DEVICE
#define PEB_SPI_DEVICE   "/dev/spidev0.1"   /* CE1 (pin 26) — come BCM2835_SPI_CS1 nel modulo originale */
#endif
#ifndef PEB_GPIOCHIP
#define PEB_GPIOCHIP     "/dev/gpiochip0"
#endif
#ifndef PEB_SPI_SPEED_HZ
#define PEB_SPI_SPEED_HZ 1953125            /* 250 MHz / 128 — identico a BCM2835_SPI_CLOCK_DIVIDER_128 sul Pi 1 B+ */
#endif

/* Pull-up per la linea nIRQ: il nome e' GPIOHANDLE_REQUEST_BIAS_PULL_UP
 * dai kernel 5.5 in poi (.nome breve solo in 5.0-5.4) */
#ifndef GPIOHANDLE_REQUEST_BIAS_PULL_UP
#ifdef GPIOHANDLE_REQUEST_PULL_UP
#define GPIOHANDLE_REQUEST_BIAS_PULL_UP GPIOHANDLE_REQUEST_PULL_UP
#else
#define GPIOHANDLE_REQUEST_BIAS_PULL_UP (1UL << 5)
#endif
#endif

/* ---------------- Tempo monocrono (per le attese a tempo) ----------------
 * Le attese del thread e di rfmRX sono a TEMPO, non a conteggio di poll:
 * la durata di un poll varia con la velocita' della CPU (un conteggio
 * fisso sul Pi 1, ARMv6 a 700 MHz, puo' durare meno dell'intervallo di
 * 1,7 ms tra due byte radio e far fallire la ricezione).
 */
static unsigned long long peb_now_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (unsigned long long)ts.tv_sec * 1000ULL
         + (unsigned long long)ts.tv_nsec / 1000000ULL;
}

/* ---------------- Trasporto: file descriptor ---------------- */
static int spi_fd  = -1;   /* /dev/spidev0.1 */
static int gpio_fd = -1;   /* linehandle della linea nIRQ (GPIO 22) */

static PyObject *PeBError; /* eccezione PeB.error (definita in PyInit_PeB) */

/* ---------------- Trasporto: lettura nIRQ ----------------
 * Ritorna 0 (LOW) o 1 (HIGH). In caso di errore ritorna HIGH (idle),
 * come farebbe un bus non alimentato con pull-up attiva.
 */
static int gpio_read(void)
{
    struct gpiohandle_data data;
    if (gpio_fd < 0)
        return 1;
    if (ioctl(gpio_fd, GPIOHANDLE_GET_LINE_VALUES_IOCTL, &data) < 0)
        return 1;
    return data.values[0];
}

/* ---------------- Trasporto: comando SPI a 16 bit ----------------
 * Equivalente esatto di rf12_xfer() originale con bcm2835_spi_transfern:
 * full-duplex di 2 byte, MSB first, CS attivo basso per tutta la parola.
 */
uint16_t rf12_xfer(uint16_t cmd)
{
    uint8_t tx[2] = { (uint8_t)(cmd >> 8), (uint8_t)(cmd & 0xFF) };
    uint8_t rx[2] = { 0, 0 };
    struct spi_ioc_transfer tr;
    memset(&tr, 0, sizeof(tr));
    tr.tx_buf      = (unsigned long)tx;
    tr.rx_buf      = (unsigned long)rx;
    tr.len         = 2;
    tr.speed_hz    = PEB_SPI_SPEED_HZ;
    tr.bits_per_word = 8;
    tr.cs_change   = 0;
    tr.delay_usecs = 0;

    if (spi_fd < 0)
        return 0;
    if (ioctl(spi_fd, SPI_IOC_MESSAGE(1), &tr) < 1)
        return 0;

    return (uint16_t)((rx[0] << 8) | rx[1]);
}

/* ---------------- Thread di ricezione ----------------
 * Polla nIRQ ogni 5 ms; quando scende legge il pacchetto BYTE PER BYTE
 * (attesa di nIRQ basso prima di ogni byte, con timeout per byte).
 * L'originale leggeva i 16 byte in burst: la FIFO dell'RFM12b e'
 * profonda 2 byte e a 4,8 kbps arriva un byte ogni ~1,7 ms, quindi il
 * burst leggeva 2 byte validi e 14 byte di spazzatura -> CRC sempre
 * errato -> nessun pacchetto asincrono mai consegnato.
 * Il thread non tocca mai il GIL.
 */
/* Attesa massima per un singolo byte: i byte di un pacchetto arrivano
 * ogni ~1,7 ms (4,8 kbps); 10 ms = 6 volte il margine. Un evento di
 * rumore senza pacchetto dietro costa quindi al massimo 10 ms di bus. */
#define PEB_BYTE_TIMEOUT_MS 10

static pthread_t rf12_thread;
static pthread_mutex_t spi_mutex = PTHREAD_MUTEX_INITIALIZER;
static unsigned char shared_rx_buffer[16];
static int new_data_flag = 0;
static int thread_started = 0;

/* ID radio (To/Net/Pwd) imparato dalle chiamate rfmTX/rfmRX di Python:
 * usato dal thread per filtrare i pacchetti come fa rfmRX (CheckDest).
 * Scritto sotto spi_mutex, letto sotto spi_mutex. */
static unsigned char thread_myid[3] = {0, 0, 0};
static int thread_myid_set = 0;

/* Contatori diagnostici (esposti da rfmStats) */
static unsigned long stat_irq = 0;     /* eventi nIRQ elaborati        */
static unsigned long stat_ok = 0;      /* pacchetti validi consegnati  */
static unsigned long stat_crc = 0;     /* pacchetti con CRC errato     */
static unsigned long stat_abort = 0;   /* pacchetti morti a meta'      */
static unsigned long stat_reject = 0;  /* pacchetti non destinati a me */

static void* rfm12_interrupt_thread(void* arg)
{
    unsigned char resdata[16];
    short crc;
    unsigned int crcmask = 0x99;

    (void)arg;
    while (1) {
        if (gpio_read() == 0) {            /* nIRQ LOW: possibile pacchetto */

            pthread_mutex_lock(&spi_mutex);

            /* Riconferma dopo aver preso il lock: il LOW potrebbe essere
             * stato un evento di trasmissione ormai terminato */
            if (gpio_read() == 0) {
                unsigned long long deadline;
                int i, aborted = 0;

                stat_irq++;

                /* 1. Reset interrupt hardware */
                rf12_xfer(0x0000);

                /* 2. Lettura dei 16 byte, uno alla volta: ogni byte e'
                 * annunciato da nIRQ basso (FIFO >= 8 bit). Attesa a tempo:
                 * 10 ms per byte, molto piu' dei 1,7 ms reali. */
                for (i = 0; i < 16; i++) {
                    int got = 0;
                    deadline = peb_now_ms() + PEB_BYTE_TIMEOUT_MS;
                    while (peb_now_ms() < deadline) {
                        if (gpio_read() == 0) {
                            got = 1;    /* nIRQ basso: byte pronto */
                            break;
                        }
                        waitus(100);
                    }
                    if (!got) {
                        aborted = 1;    /* il pacchetto e' morto a meta' */
                        break;
                    }
                    resdata[i] = (unsigned char)rf12_xfer(0xB000);
                }

                if (aborted) {
                    stat_abort++;
                } else {
                    /* 3. Calcolo CRC */
                    crc = 0;
                    for (i = 0; i < 15; i++) {
                        crc = calc_crc(crc, resdata[i], crcmask);
                    }

                    /* 4. Controllo integrita' */
                    if (crc == resdata[15]) {
                        /* 5. DECRIPTAZIONE */
                        unsigned char rand_val = resdata[RAND];

                        for (i = 0; i < 15; i++) {
                            if (i < 1 || i > 8) {
                                resdata[i] = (unsigned char)(resdata[i] - (rand_val / 2));
                            }
                        }

                        if (thread_myid_set &&
                            !CheckDest((char*)resdata, (char*)thread_myid)) {
                            /* 6. Non e' per me: scartato (come rfmRX) */
                            stat_reject++;
                        } else {
                            /* 7. Copia nel buffer condiviso per Python */
                            memcpy(shared_rx_buffer, resdata, 16);
                            new_data_flag = 1;
                            stat_ok++;
                        }
                    } else {
                        /* CRC fallito: spazzatura radio */
                        stat_crc++;
                    }
                }

                /* 8. Reset FIFO e riarmo del ricevitore: il rituale di
                 * rfmEn (CA81 reset, CA83 fill on, 82d9 receiver on,
                 * status con reinizializzazione se il bit POR e' attivo).
                 * NOTA: qui NON si aspetta che nIRQ torni alto — durante
                 * un burst fitto la FIFO si riempirebbe e andrebbe in
                 * overrun con nIRQ bloccato basso per sempre (deadlock
                 * del 3.1.2). Se nIRQ e' gia' basso, il loop top legge
                 * e svuota: nessuna attesa puo' bloccare il thread. */
                rf12_xfer(0xCA81);
                rf12_xfer(0xCA83);
                waitms(2);
                rf12_xfer(0x82d9);
                waitms(2);
                if (rf12_xfer(0x0000) & 0x4000) {
                    rfm12b_reinitialize();
                }
            }

            pthread_mutex_unlock(&spi_mutex);
        }
        /* Intervallo di poll: la FIFO dell'RFM12b tiene 2 byte e a 4,8 kbps
         * il terzo byte arriva ~5 ms dopo il primo -> per non perdere l'inizio
         * del pacchetto il thread deve reagire in meno di ~5 ms. Con 2 ms di
         * pausa il ritardo di sveglia resta ~2-3 ms: margine sicuro. Il costo
         * e' una lettura ioctl ogni 2 ms (trascurabile). */
        usleep(2000);
    }
    return NULL;
}

static PyObject* Py_rfmStart(PyObject* self, PyObject* args)
{
    (void)self; (void)args;
    if (thread_started)
        return Py_BuildValue("i", 0);   /* già avviato: idempotente */
    if (pthread_create(&rf12_thread, NULL, rfm12_interrupt_thread, NULL)) {
        return Py_BuildValue("i", -1);
    }
    thread_started = 1;
    return Py_BuildValue("i", 0);
}

static PyObject* Py_rfmCheck(PyObject* self, PyObject* args)
{
    PyObject* result;

    (void)self; (void)args;
    pthread_mutex_lock(&spi_mutex);
    if (new_data_flag) {
        /* Stessa decodifica di rfmRX: e' il formato che leggiReq() in
         * Pic_Berry.py si aspetta ("dati gia' decodificati") */
        unsigned char c1   = shared_rx_buffer[C1];
        signed short d1 = (signed short int)(((unsigned int)shared_rx_buffer[D1] << 8) + shared_rx_buffer[D1 + 1]);
        signed short d2 = (signed short int)(((unsigned int)shared_rx_buffer[D2] << 8) + shared_rx_buffer[D2 + 1]);
        signed short d3 = (signed short int)(((unsigned int)shared_rx_buffer[D3] << 8) + shared_rx_buffer[D3 + 1]);
        signed short d4 = (signed short int)(((unsigned int)shared_rx_buffer[D4] << 8) + shared_rx_buffer[D4 + 1]);
        unsigned char c2   = shared_rx_buffer[C2];
        unsigned char From = shared_rx_buffer[TRAS];
        unsigned char Net  = shared_rx_buffer[NET];
        unsigned char Pwd  = shared_rx_buffer[PWD];

        new_data_flag = 0; /* Consumato */
        result = Py_BuildValue("Ciiiiiiii", c1, d1, d2, d3, d4, c2, From, Net, Pwd);
    } else {
        result = Py_None;
        Py_INCREF(Py_None);
    }
    pthread_mutex_unlock(&spi_mutex);

    return result;
}

/* Statistiche del thread di ricezione (diagnostica):
 * (eventi_nIRQ, pacchetti_ok, CRC_errati, abortiti, scartati_non_per_me) */
static PyObject* Py_rfmStats(PyObject* self, PyObject* args)
{
    (void)self; (void)args;
    return Py_BuildValue("(kkkkk)",
                         stat_irq, stat_ok, stat_crc, stat_abort, stat_reject);
}

/* ---------------- Funzioni di supporto (portate identiche) ---------------- */

static unsigned int debugvalue;

void waitus(unsigned int delaytime)
{
    usleep(delaytime);
}

void waitms(unsigned int delaytime)
{
    usleep(delaytime * 1000);
}

/* CRC "custom" — identico all'originale (il lato PIC replica lo stesso algoritmo) */
unsigned int calc_crc(unsigned int crc, unsigned int dato, unsigned int mask)
{
    unsigned char i;
    for (i = 0; i < 15; i++)
    {
        if ((crc ^ dato) & 1)
        {
            crc = (unsigned int)((crc >> 1) ^ mask);
        }
        else
        {
            crc >>= 1;
        }
        dato >>= 1;
    }
    return crc;
}

/* Attesa che nIRQ scenda a LOW (radio pronta per il byte successivo) */
unsigned int wait_rfm12(unsigned int Timeout)
{
    unsigned int T;
    T = 0;
    do
    {
        T += 1;
        waitus(100);
    }
    while ((gpio_read() == 1) && (T < Timeout));
    if (T < Timeout) return T;
    else return 0;
}

/* Ri-configurazione usata per sbloccare il modulo quando si "pianta" */
void rfm12b_reinitialize(void)
{
    printf("reinit...");
    waitms(500);

    rf12_xfer(0x80d7); /* el, ef, 433band, 15.5pf */
    rf12_xfer(0x82d9); /* er, ebb, !Et, Es, Ex, !eb, !ew, !dc */
    rf12_xfer(0xa67c); /* 434,15 MHz */
    rf12_xfer(0xc647); /* 4.8kbps */
    rf12_xfer(0x94a4); /* Vdi Fast, 134 kHz, 0db, -79dbm */
    rf12_xfer(0xc2ac); /* Al, !ml, Dig, Dqd4 */
    rf12_xfer(0xca81); /* Fifo8, Sync, !ff, !dr — init FIFO */
    rf12_xfer(0xced4); /* SYNC=2DD4 */
    rf12_xfer(0xc483); /* Keep Offset, No Rstric, !st, !fi, Oe, En */
    rf12_xfer(0x9850); /* 90 kHz, power -0 dB */
    rf12_xfer(0xcc77); /* OB1,OB0,LPX,!ddy,DDIT,BW0 */
    rf12_xfer(0xe000); /* no wakeup */
    rf12_xfer(0xc800); /* !en */
    rf12_xfer(0xc0E0); /* 10 MHz, 2.2V low battery detector */
    rf12_xfer(0xca83); /* enable FIFO */
    waitms(500);
}

/* Disabilita il riempimento del FIFO (ricevitore resta attivo) */
void Deactivate_receiver(void)
{
    rf12_xfer(0xca81);
}

/*
 * Trasmissione fisica: identica all'originale.
 * Attiva il trasmettitore, preambolo 3 volte, sync word, dati,
 * preambolo 3 volte, riabilita la ricezione.
 */
unsigned int rf12_txdata(char *data, unsigned char number)
{
    unsigned int i = 0;

    rf12_xfer(0x8279); /* !er, ebb, et, es, ex, !eb, !ew, !dc — SANT 2016 */

    if (wait_rfm12(TIMEOUT) == 0) return 0;
    debugvalue = rf12_xfer(0x0000); /* lettura status per riportare nIRQ alto */
    if (wait_rfm12(TIMEOUT) == 0) return 0;

    rf12_xfer(0xB8AA); /* Preamble AA */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); /* Preamble AA */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); /* Preamble AA */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB82D); /* SyncWord parte 1 */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8D4); /* SyncWord parte 2 */
    for (i = 0; i < number; i++)
    {
        if (wait_rfm12(TIMEOUT) == 0) return 0;
        rf12_xfer(0xB800 | *(data++));
        debugvalue = rf12_xfer(0x0000);
    }

    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); /* Preamble AA */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); /* Preamble AA */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); /* Preamble AA */
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0x82d9); /* riabilito ricezione */

    return 1;
}

/*
 * Ricezione fisica: come l'originale nei due rami (timeout=true: attesa
 * ack; timeout=false: attesa dati), ma con attese A TEMPO e limitate.
 *
 * L'originale faceva spin da TIMEOUT_ACK (9M) iterazioni — con bcm2835
 * ~0,2 s, ma con la lettura GPIO via ioctl sarebbero decine di secondi,
 * e su una CPU lenta un conteggio fisso di poll non ha durata affidabile.
 * Qui: primo byte fino a PEB_FIRST_TIMEOUT_MS (il tempo di risposta di
 * un PIC, ~decine/centinaia di ms), byte successivi PEB_BYTE_TIMEOUT_MS
 * (i byte arrivano ogni ~1,7 ms).
 */
#define PEB_FIRST_TIMEOUT_MS 1000

unsigned int rf12_rxdata(char* data, unsigned int number, bool timeout)
{
    unsigned char i;
    unsigned long long deadline;
    unsigned int T;

    for (i = 0; i < number; i++)
    {
        rf12_xfer(0x0000);
        if (timeout == true)
        {
            deadline = peb_now_ms() + ((i == 0) ? PEB_FIRST_TIMEOUT_MS
                                                : PEB_BYTE_TIMEOUT_MS);
            T = 0;
            while (gpio_read() && peb_now_ms() < deadline) {
                T++;
                waitus(100);
            }
            printf("timeout= %d", T);
            if (gpio_read() == 0)
            {
                rf12_xfer(0x0000);
                *data = rf12_xfer(0xB000);
                data++;
                timeout = false;
            }
            if (timeout == true)
            {
                Deactivate_receiver();
                printf("TEMPO SCADUTO %d\n", T);
                return 1;
            }
        }
        else
        {
            deadline = peb_now_ms() + ((i == 0) ? PEB_FIRST_TIMEOUT_MS
                                                : PEB_BYTE_TIMEOUT_MS);
            T = 0; /* uscita dopo timeout anche qui per evitare piantamenti */
            while (gpio_read() && peb_now_ms() < deadline) {
                T++;
                waitus(100);
            }
            rf12_xfer(0x0000);
            *data = rf12_xfer(0xB000);
            data++;
        }
    }
    Deactivate_receiver();
    return 0;
}

/* Il pacchetto è per me? (destinazione, rete, password) — firma identica a rfm12b.h */
bool CheckDest(char* Sdata_, char* MyID_)
{
    unsigned char* Sdata = (unsigned char*)Sdata_;
    unsigned char* MyID = (unsigned char*)MyID_;
    if (Sdata[NET] == MyID[1] && Sdata[DEST] == MyID[0] && Sdata[PWD] == MyID[2])
        return true;
    return false;
}

/* ---------------- API Python ---------------- */

PyDoc_STRVAR(spi_init_doc,
        "spiInit(void)\n\n"
        "Apre /dev/spidev0.1 (CE1) e la linea nIRQ (GPIO22) su /dev/gpiochip0.\n"
        "Non serve root: bastano i gruppi 'spi' e 'gpio'.\n"
        "Se SPI non è abilitato solleva PeB.error (vedi raspi-config).\n");

static PyObject* spi_init(PyObject* self)
{
    int mode = SPI_MODE_0;
    uint8_t bits = 8;
    uint32_t speed = PEB_SPI_SPEED_HZ;
    int fd;
    struct gpiohandle_request req;

    (void)self;

    /* Chiusura preventiva se richiamato più volte */
    if (spi_fd >= 0)  { close(spi_fd);  spi_fd  = -1; }
    if (gpio_fd >= 0) { close(gpio_fd); gpio_fd = -1; }

    /* ---- SPI: /dev/spidev0.1, mode 0, 8 bit, MSB first, 1.953125 MHz ---- */
    fd = open(PEB_SPI_DEVICE, O_RDWR | O_CLOEXEC);
    if (fd < 0) {
        PyErr_Format(PeBError,
                     "Impossibile aprire %s: %s.\n"
                     "SPI e' abilitato? (sudo raspi-config -> Interface Options -> SPI)",
                     PEB_SPI_DEVICE, strerror(errno));
        return NULL;
    }
    if (ioctl(fd, SPI_IOC_WR_MODE, &mode) < 0 ||
        ioctl(fd, SPI_IOC_WR_BITS_PER_WORD, &bits) < 0 ||
        ioctl(fd, SPI_IOC_WR_MAX_SPEED_HZ, &speed) < 0) {
        PyErr_Format(PeBError, "Impossibile configurare %s: %s",
                     PEB_SPI_DEVICE, strerror(errno));
        close(fd);
        return NULL;
    }
    spi_fd = fd;

    /* ---- GPIO: nIRQ in ingresso con pull-up su /dev/gpiochip0 linea 22 ---- */
    fd = open(PEB_GPIOCHIP, O_RDWR | O_CLOEXEC);
    if (fd < 0) {
        PyErr_Format(PeBError, "Impossibile aprire %s: %s",
                     PEB_GPIOCHIP, strerror(errno));
        return NULL;
    }
    memset(&req, 0, sizeof(req));
    req.lineoffsets[0] = RFM_IRQ;   /* GPIO 22, pin fisico 15 */
    req.flags = GPIOHANDLE_REQUEST_INPUT | GPIOHANDLE_REQUEST_BIAS_PULL_UP;
    req.lines = 1;
    strcpy(req.consumer_label, "PeB-nIRQ");
    if (ioctl(fd, GPIO_GET_LINEHANDLE_IOCTL, &req) < 0) {
        /* kernel senza supporto pull-up nel linehandle: riprova senza pull */
        req.flags = GPIOHANDLE_REQUEST_INPUT;
        if (ioctl(fd, GPIO_GET_LINEHANDLE_IOCTL, &req) < 0) {
            PyErr_Format(PeBError, "Impossibile richiedere la linea GPIO %d su %s: %s",
                         RFM_IRQ, PEB_GPIOCHIP, strerror(errno));
            close(fd);
            return NULL;
        }
    }
    close(fd);          /* il chip fd non serve più: usiamo il linehandle */
    gpio_fd = req.fd;

    Py_INCREF(Py_None);
    return Py_None;
}

PyDoc_STRVAR(rfm12b_initialize_doc,
        "rfmInit()\n\n"
        "Configura l'RFM12b: banda 433 MHz, 434,15 MHz, 4,8 kbps,\n"
        "ricevitore attivato, sync 0x2DD4, 90 kHz, 134 kHz.\n");

static PyObject* rfm12b_initialize(PyObject* self, PyObject *args)
{
    (void)self; (void)args;
    pthread_mutex_lock(&spi_mutex);
    rf12_xfer(0x80d7); /* el, ef, 433band, 15.5pf */
    rf12_xfer(0x82d9); /* er, ebb, !Et, Es, Ex, !eb, !ew, !dc — SANT 2016 */
    rf12_xfer(0xa67c); /* 434,15 MHz */
    rf12_xfer(0xc647); /* 4.8kbps */
    rf12_xfer(0x94a4); /* Vdi Fast, 134 kHz, 0db, -79dbm */
    rf12_xfer(0xc2ac); /* Al, !ml, Dig, Dqd4 */
    rf12_xfer(0xca81); /* reset FIFO */
    rf12_xfer(0xced4); /* SYNC=2DD4 */
    rf12_xfer(0xc483); /* Keep Offset, No Rstric, !st, !fi, Oe, En */
    rf12_xfer(0x9850); /* 90 kHz, power -0 dB */
    rf12_xfer(0xcc77); /* OB1,OB0,LPX,!ddy,DDIT,BW0 */
    rf12_xfer(0xe000); /* no wakeup */
    rf12_xfer(0xc800); /* !en */
    rf12_xfer(0xc0E0); /* 10 MHz, 2.2V low battery detector */
    rf12_xfer(0xca83); /* ENABLE FIFO */
    pthread_mutex_unlock(&spi_mutex);
    Py_INCREF(Py_None);
    return Py_None;
}

PyDoc_STRVAR(receive_data_doc,
        "rfmRX(Timeout, To, Net, Pwd)\n\n"
        "bool, per verificare se e' per me, Net Pwd.\n");

static PyObject* receive_data(PyObject* self, PyObject *args)
{
    bool timeout;
    unsigned int n = 16;
    unsigned char c1;
    signed short int d1, d2, d3, d4;
    unsigned char c2, From, Net, Pwd;
    unsigned char Sdata[16];
    unsigned char* resdata = (unsigned char*)malloc(n);
    unsigned char MyID[3];
    unsigned char MyTo, MyNet, MyPwd;
    unsigned char data_len = n - 1;
    unsigned int crcmask = 0x99;
    short crc = 0;
    unsigned int i, f;
    int rx_ok;

    if (!PyArg_ParseTuple(args, "bbbb", &timeout, &MyTo, &MyNet, &MyPwd))
    {
        free(resdata);
        return NULL;
    }

    MyID[0] = MyTo;  /* io   */
    MyID[1] = MyNet; /* rete */
    MyID[2] = MyPwd; /* pwd  */

    /* Il mutex copre tutta la lettura: il thread di ricezione non puo'
     * toccare il FIFO mentre rfmRX legge la risposta a un'interrogazione.
     * GIL rilasciato durante l'attesa: gli altri thread Python vivono. */
    pthread_mutex_lock(&spi_mutex);
    thread_myid[0] = MyTo;   /* il thread impara il nostro ID radio */
    thread_myid[1] = MyNet;
    thread_myid[2] = MyPwd;
    thread_myid_set = 1;
    Py_BEGIN_ALLOW_THREADS
    rx_ok = !rf12_rxdata((char*)resdata, n, timeout);
    Py_END_ALLOW_THREADS
    pthread_mutex_unlock(&spi_mutex);

    if (rx_ok)
    {
        for (i = 0; i < data_len; i++)
        {
            crc = calc_crc(crc, *(resdata + i), crcmask);
        }
        if ((crc == *(resdata + data_len)) || (timeout == true))
        {
            memcpy(Sdata, resdata, n);
            free(resdata);
            for (i = 0; i < data_len; i++) /* decripto la stringa */
            {
                if (i < 1 || i > 8)
                {
                    Sdata[i] = (unsigned char)(Sdata[i] - Sdata[RAND] / 2);
                }
            }

            if (CheckDest((char*)Sdata, (char*)MyID))
            {
                printf(" mio ");
                for (f = 0; f < n; f++)
                {
                    printf("-%x", Sdata[f]);
                }
                printf("\n");

                c1 = Sdata[C1];
                d1 = (signed short int)(((unsigned int)Sdata[D1] << 8) + Sdata[D1 + 1]);
                d2 = (signed short int)(((unsigned int)Sdata[D2] << 8) + Sdata[D2 + 1]);
                d3 = (signed short int)(((unsigned int)Sdata[D3] << 8) + Sdata[D3 + 1]);
                d4 = (signed short int)(((unsigned int)Sdata[D4] << 8) + Sdata[D4 + 1]);
                c2 = Sdata[C2];
                From = Sdata[TRAS];
                Net = Sdata[NET];
                Pwd = Sdata[PWD];

                return Py_BuildValue("Ciiiiiiii", c1, d1, d2, d3, d4, c2, From, Net, Pwd);
            }
            else
            {
                printf("non mio");
                for (f = 0; f < 16; f++)
                {
                    printf("-%x", Sdata[f]);
                }
                debugvalue = rf12_xfer(0x0000);
                printf("\n");

                Py_INCREF(Py_None);
                return Py_None;   /* (leak dell'originale corretto: resdata già liberato) */
            }
        }
        else
        {
            printf("sbaglio");
            debugvalue = rf12_xfer(0x0000);
            free(resdata);
            Py_INCREF(Py_None);
            return Py_None;
        }
    }
    else
    {
        debugvalue = rf12_xfer(0x0000);
        free(resdata);
        Py_INCREF(Py_None);
        return Py_None;
    }
}

PyDoc_STRVAR(transmit_data_doc,
        "rfmTX(String, To, From, Net, Pwd)\n\n"
        "Transmitt data ATTENZIONE HO INVERTITO FROM E TO PER PYTHON\n");

static PyObject* transmit_data(PyObject* self, PyObject *args)
{
    char crypt = 2;
    unsigned char c1;
    signed short int d1, d2, d3, d4;
    unsigned char c2, To, From, Net, Pwd;
    unsigned char Sdata[16];
    unsigned int data_len = 15;
    unsigned int crcmask = 0x99;
    short crc = 0;
    unsigned int i;
    int f = 0;

    if (!PyArg_ParseTuple(args, "Chhhhbbbbb", &c1, &d1, &d2, &d3, &d4, &c2, &To, &From, &Net, &Pwd))
    {
        return NULL;
    }

    /* Preparazione pacchetto (fuori dal lock) */
    Sdata[C1] = c1;
    Sdata[D1] = (unsigned char)(d1 >> 8);
    Sdata[2]  = (unsigned char)d1;
    Sdata[D2] = (unsigned char)(d2 >> 8);
    Sdata[4]  = (unsigned char)d2;
    Sdata[D3] = (unsigned char)(d3 >> 8);
    Sdata[6]  = (unsigned char)d3;
    Sdata[D4] = (unsigned char)(d4 >> 8);
    Sdata[8]  = (unsigned char)d4;
    Sdata[9]  = c2;
    Sdata[DEST] = To;
    Sdata[TRAS] = From;
    Sdata[NET]  = Net;
    Sdata[PWD]  = Pwd;

    if (crypt) {
        Sdata[RAND] = (rand() % DIV);   /* come l'originale: nessun srand() */
    } else {
        Sdata[RAND] = 0;
    }

    printf("Prima di criptare: ");
    for (f = 0; f < 16; f++) {
        printf("-%x", Sdata[f]);
    }
    printf("\n");

    /* Criptazione */
    for (i = 0; i < data_len; i++) {
        if (i < 1 || i > 8) {
            Sdata[i] = (unsigned char)(Sdata[i] + Sdata[RAND]);
        }
    }

    /* Calcolo CRC */
    for (i = 0; i < data_len; i++) {
        crc = calc_crc(crc, Sdata[i], crcmask);
    }
    Sdata[CRC] = (unsigned char)crc;

    /* Invio fisico, con lock sul bus SPI e GIL rilasciato durante le attese */
    pthread_mutex_lock(&spi_mutex);
    thread_myid[0] = From;   /* il thread impara il nostro ID radio */
    thread_myid[1] = Net;
    thread_myid[2] = Pwd;
    thread_myid_set = 1;
    Py_BEGIN_ALLOW_THREADS
    rf12_txdata((char*)Sdata, 16);
    Py_END_ALLOW_THREADS
    pthread_mutex_unlock(&spi_mutex);

    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* PeB_say(PyObject* self, PyObject* args)
{
    const char* msg;
    int sts = 0;
    if (!PyArg_ParseTuple(args, "s", &msg))
    {
        return NULL;
    }
    if (strcmp(msg, "This_is_an_error") == 0)
    {
        PyErr_SetString(PeBError, "This is a exception error");
        return NULL;
    }
    else
    {
        printf("Stampa in C: %s\n", msg);
        sts = 21;
    }

    return Py_BuildValue("i", sts);
}

static PyObject* Pyactivate_receiver(PyObject* self)
{
    (void)self;
    pthread_mutex_lock(&spi_mutex);
    rf12_xfer(0xca83);   /* Fifo8, Sync, ff, Dr */
    waitms(2);
    rf12_xfer(0x82d9);   /* er, ebb, !et, es, ex, !eb, !ew, dc */
    waitms(2);
    debugvalue = rf12_xfer(0x0000);
    if (debugvalue & 0x4000) {
        rfm12b_reinitialize();
    }
    pthread_mutex_unlock(&spi_mutex);
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* PyDeactivate_receiver(PyObject* self)
{
    (void)self;
    pthread_mutex_lock(&spi_mutex);
    rf12_xfer(0xca81);   /* Fifo8, Sync, !ff, Dr */
    pthread_mutex_unlock(&spi_mutex);
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* PyTest_interrupt(PyObject* self)
{
    int data;
    (void)self;
    data = !gpio_read();   /* True mentre nIRQ è LOW */
    return Py_BuildValue("i", data);
}

static PyObject* PyWrite(PyObject* self, PyObject *args)
{
    unsigned long int n1;
    int data;
    if (!PyArg_ParseTuple(args, "I", &n1))
    {
        return NULL;
    }
    pthread_mutex_lock(&spi_mutex);
    data = rf12_xfer((uint16_t)n1);
    pthread_mutex_unlock(&spi_mutex);
    return Py_BuildValue("i", data);
}

static PyMethodDef PeB_methods[] = {
    /* "Nome PY", funz C,                    argomenti, descrizione */
    {"spiInit",  (PyCFunction)spi_init,             METH_NOARGS,  spi_init_doc },
    {"rfmInit",  (PyCFunction)rfm12b_initialize,    METH_NOARGS,  rfm12b_initialize_doc },
    {"rfmTX",    (PyCFunction)transmit_data,        METH_VARARGS, transmit_data_doc },
    {"rfmRX",    (PyCFunction)receive_data,         METH_VARARGS, receive_data_doc },
    {"rfmStart", (PyCFunction)Py_rfmStart,          METH_NOARGS,  "Avvia il thread di ricezione C"},
    {"rfmCheck", (PyCFunction)Py_rfmCheck,          METH_NOARGS,  "Controlla se ci sono dati ricevuti dal thread"},
    {"say_hello",(PyCFunction)PeB_say,              METH_VARARGS, "Say hallo from c"},
    {"rfmEn",    (PyCFunction)Pyactivate_receiver,  METH_NOARGS,  "Active Receiver"},
    {"rfmDe",    (PyCFunction)PyDeactivate_receiver,METH_NOARGS,  "Deactive Receiver"},
    {"rfmTi",    (PyCFunction)PyTest_interrupt,     METH_NOARGS,  "Test Interrupt"},
    {"rfmWr",    (PyCFunction)PyWrite,              METH_VARARGS, "Scrive un comando a 16 bit e ritorna la risposta"},
    {"rfmStats", (PyCFunction)Py_rfmStats,          METH_NOARGS,  "Statistiche thread: (nIRQ, ok, CRC_err, abort, scartati)"},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef peb_module_def = {
    PyModuleDef_HEAD_INIT,
    "PeB",          /* Nome usato in Python: import PeB */
    NULL,
    -1,
    PeB_methods
};

PyMODINIT_FUNC PyInit_PeB(void)
{
    PyObject *m;
    m = PyModule_Create(&peb_module_def);
    if (m == NULL) return NULL;

    PeBError = PyErr_NewException("PeB.error", NULL, NULL);
    Py_XINCREF(PeBError);
    PyModule_AddObject(m, "error", PeBError);
    PyModule_AddStringConstant(m, "__version__", "3.1.3-spidev");

    return m;
}
