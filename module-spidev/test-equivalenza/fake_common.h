/*
 * fake_common.h — infrastruttura condivisa dai due "trasporti finti"
 * usati dal test di equivalenza (test/drive.py):
 *
 *  - fake_bcm2835.c  : sostituisce la libreria bcm2835 per il modulo ORIGINALE
 *  - fakeshim.c      : intercetta open()/ioctl() via LD_PRELOAD per il modulo NUOVO
 *
 * Entrambi:
 *  - leggono le risposte SPI da PEB_RESP (una word esadecimale per riga,
 *    consumate in ordine; default 0x0000)
 *  - scrivono il log dei comandi in PEB_LOG (una riga "CMD xxxx" per trasfer)
 *  - leggono lo stato del pin nIRQ da PEB_PIN:
 *      "high"          -> sempre HIGH
 *      "low"           -> sempre LOW
 *      "HL", "HHHL"..  -> pattern ciclico consumato una lettera per lettura
 *
 * Cosi' i due moduli, pilotati con lo stesso script, devono produrre
 * log dei comandi, stdout e valori di ritorno identici.
 */
#ifndef FAKE_COMMON_H
#define FAKE_COMMON_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static FILE *g_resp = NULL;
static FILE *g_log = NULL;
static char g_pin_pattern[64] = "high";
static int g_pin_pos = 0;
static int g_resp_opened = 0;
static int g_log_opened = 0;

static void fc_init(void)
{
    const char *resp_path = getenv("PEB_RESP");
    const char *log_path = getenv("PEB_LOG");
    const char *pin = getenv("PEB_PIN");

    if (!g_resp_opened) {
        if (resp_path) g_resp = fopen(resp_path, "r");
        g_resp_opened = 1;
    }
    if (!g_log_opened) {
        if (log_path) g_log = fopen(log_path, "a");
        g_log_opened = 1;
    }
    if (pin) {
        strncpy(g_pin_pattern, pin, sizeof(g_pin_pattern) - 1);
        g_pin_pattern[sizeof(g_pin_pattern) - 1] = '\0';
    }
}

/* Prossima risposta a 16 bit dallo script (0x0000 se esaurito/assente) */
static uint16_t fc_next_response(void)
{
    unsigned int v;
    char line[64];
    fc_init();
    if (!g_resp) return 0;
    if (!fgets(line, sizeof(line), g_resp)) return 0;
    if (line[0] == '\0' || line[0] == '\n') return 0;
    v = (unsigned int)strtoul(line, NULL, 16);
    return (uint16_t)(v & 0xFFFF);
}

/* Log di un comando a 16 bit */
static void fc_log_cmd(uint16_t cmd)
{
    fc_init();
    if (!g_log) return;
    fprintf(g_log, "CMD %04x\n", cmd);
    fflush(g_log);
}

/* Lettura del pin nIRQ secondo PEB_PIN. Dopo l'esaurimento del pattern
 * l'ultimo carattere viene ripetuto per sempre ("sticky"): cosi' una
 * fase puo' far terminare il flusso di eventi su H (radio silenziosa). */
static int fc_pin_level(void)
{
    char c;
    int level;
    size_t len;
    fc_init();
    if (strcmp(g_pin_pattern, "high") == 0) return 1;
    if (strcmp(g_pin_pattern, "low") == 0) return 0;
    len = strlen(g_pin_pattern);
    if (len == 0) return 1;
    if ((size_t)g_pin_pos >= len)
        c = g_pin_pattern[len - 1];
    else
        c = g_pin_pattern[g_pin_pos];
    g_pin_pos++;
    level = (c == 'L' || c == 'l') ? 0 : 1;
    return level;
}

#endif /* FAKE_COMMON_H */
