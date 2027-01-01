/*
 * fake_bcm2835.c — sostituisce la libreria bcm2835 nel build di TEST del
 * modulo ORIGINALE (repo/module/PeBmodule.c). Registra ogni comando SPI a
 * 16 bit nel log e risponde dallo script PEB_RESP; il pin nIRQ segue PEB_PIN.
 * Serve solo per il test di equivalenza: sul Pi si usa la vera libbcm2835.
 */
#include "fake_common.h"
#include "bcm2835.h"

int bcm2835_init(void)  { return 1; }
int bcm2835_close(void) { return 0; }
int bcm2835_spi_begin(void) { return 1; }
void bcm2835_spi_end(void) {}
void bcm2835_spi_setBitOrder(uint8_t order) { (void)order; }
void bcm2835_spi_setDataMode(uint8_t mode) { (void)mode; }
void bcm2835_spi_setClockDivider(uint16_t divider) { (void)divider; }
void bcm2835_spi_chipSelect(uint8_t cs) { (void)cs; }
void bcm2835_spi_setChipSelectPolarity(uint8_t cs, uint8_t active) { (void)cs; (void)active; }
void bcm2835_gpio_fsel(uint8_t pin, uint8_t mode) { (void)pin; (void)mode; }
void bcm2835_gpio_set_pud(uint8_t pin, uint8_t pud) { (void)pin; (void)pud; }

uint8_t bcm2835_gpio_lev(uint8_t pin)
{
    (void)pin;
    return (uint8_t)fc_pin_level();
}

/* Full duplex: buf in ingresso contiene il comando (2 byte), in uscita la risposta */
void bcm2835_spi_transfernb(char* tbuf, char* rbuf, uint32_t len)
{
    (void)tbuf;
    (void)rbuf;
    (void)len;
}

void bcm2835_spi_transfern(char* buf, uint32_t len)
{
    uint16_t cmd, resp;
    if (len != 2 || !buf) return;
    cmd = (uint16_t)(((uint8_t)buf[0] << 8) | (uint8_t)buf[1]);
    fc_log_cmd(cmd);
    resp = fc_next_response();
    buf[0] = (char)(resp >> 8);
    buf[1] = (char)(resp & 0xFF);
}
