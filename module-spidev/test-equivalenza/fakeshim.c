/*
 * fakeshim.c — LD_PRELOAD per il build di TEST del modulo NUOVO
 * (PeBmodule_spidev.c). Intercetta open()/ioctl() e simula:
 *   - /dev/spidev0.1  : SPI_IOC_MESSAGE(1) con transfer a 2 byte
 *   - /dev/gpiochip0  : GPIO_GET_LINEHANDLE_IOCTL + letture valore linea
 * Stesso log/stessi script di fake_bcm2835.c (fake_common.h), cosi'
 * l'output dei due moduli e' confrontabile riga per riga.
 *
 * Serve solo per il test di equivalenza: sul Pi il modulo usa i veri device.
 *
 * Build: gcc -shared -fPIC -o fakeshim.so fakeshim.c -ldl
 * Uso:   LD_PRELOAD=./fakeshim.so PEB_PIN=... PEB_RESP=... PEB_LOG=... python3 ...
 */
#define _GNU_SOURCE
#include "fake_common.h"
#include <dlfcn.h>
#include <stdarg.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <linux/spi/spidev.h>
#include <linux/gpio.h>

#define MAX_FDS 64
#define KIND_NONE 0
#define KIND_SPI 1
#define KIND_CHIP 2
#define KIND_LINE 3
static int fd_kind[MAX_FDS];

static int (*real_open)(const char *, int, ...);
static int (*real_close)(int);
static int (*real_ioctl)(int, unsigned long, ...);

static void init_real(void)
{
    if (!real_open)   real_open   = dlsym(RTLD_NEXT, "open");
    if (!real_close)  real_close  = dlsym(RTLD_NEXT, "close");
    if (!real_ioctl)  real_ioctl  = dlsym(RTLD_NEXT, "ioctl");
}

int open(const char *path, int flags, ...)
{
    int fd;
    mode_t mode = 0;
    va_list ap;
    va_start(ap, flags);
    mode = (mode_t)va_arg(ap, int);
    va_end(ap);
    init_real();
    /* I device simulati non esistono nella sandbox: restituiamo un fd finto */
    if (strcmp(path, "/dev/spidev0.1") == 0) {
        fd = real_open("/dev/null", O_RDWR);
        if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_SPI;
        return fd;
    }
    if (strcmp(path, "/dev/gpiochip0") == 0) {
        fd = real_open("/dev/null", O_RDWR);
        if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_CHIP;
        return fd;
    }
    fd = real_open(path, flags, mode);
    if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_NONE;
    return fd;
}

/* pyconfig.h definisce _FILE_OFFSET_BITS=64: le estensioni Python
 * chiamano open64() al posto di open() — intercettiamo anche questa. */
int open64(const char *path, int flags, ...)
{
    int fd;
    mode_t mode = 0;
    va_list ap;
    va_start(ap, flags);
    mode = (mode_t)va_arg(ap, int);
    va_end(ap);
    init_real();
    if (strcmp(path, "/dev/spidev0.1") == 0) {
        fd = real_open("/dev/null", O_RDWR);
        if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_SPI;
        return fd;
    }
    if (strcmp(path, "/dev/gpiochip0") == 0) {
        fd = real_open("/dev/null", O_RDWR);
        if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_CHIP;
        return fd;
    }
    fd = real_open(path, flags, mode);
    if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_NONE;
    return fd;
}

int close(int fd)
{
    init_real();
    if (fd >= 0 && fd < MAX_FDS) fd_kind[fd] = KIND_NONE;
    return real_close(fd);
}

static void fake_spi_message(int fd, unsigned long req, void *argp)
{
    struct spi_ioc_transfer *tr = (struct spi_ioc_transfer *)argp;
    uint8_t tx[2] = {0, 0}, rx[2] = {0, 0};
    uint16_t cmd, resp;

    (void)fd; (void)req;
    if (!tr || tr->len != 2) return;
    if (tr->tx_buf) memcpy(tx, (const void *)(uintptr_t)tr->tx_buf, 2);
    cmd = (uint16_t)((tx[0] << 8) | tx[1]);
    fc_log_cmd(cmd);
    resp = fc_next_response();
    rx[0] = (uint8_t)(resp >> 8);
    rx[1] = (uint8_t)(resp & 0xFF);
    if (tr->rx_buf) memcpy((void *)(uintptr_t)tr->rx_buf, rx, 2);
}

int ioctl(int fd, unsigned long req, ...)
{
    void *argp;
    va_list ap;
    va_start(ap, req);
    argp = va_arg(ap, void *);
    va_end(ap);
    init_real();

    if (fd >= 0 && fd < MAX_FDS) {
        if (fd_kind[fd] == KIND_SPI) {
            if (req == SPI_IOC_MESSAGE(1)) {
                fake_spi_message(fd, req, argp);
                return 2;
            }
            /* SPI_IOC_WR_MODE / BITS_PER_WORD / MAX_SPEED_HZ: ok finto */
            return 0;
        }
        if (fd_kind[fd] == KIND_CHIP && req == GPIO_GET_LINEHANDLE_IOCTL) {
            struct gpiohandle_request *reqst = (struct gpiohandle_request *)argp;
            int lfd = real_open("/dev/null", O_RDWR);
            if (lfd >= 0 && lfd < MAX_FDS) fd_kind[lfd] = KIND_LINE;
            reqst->fd = lfd;
            return 0;
        }
        if (fd_kind[fd] == KIND_LINE && req == GPIOHANDLE_GET_LINE_VALUES_IOCTL) {
            struct gpiohandle_data *data = (struct gpiohandle_data *)argp;
            memset(data, 0, sizeof(*data));
            data->values[0] = (uint8_t)fc_pin_level();
            return 0;
        }
    }
    return real_ioctl(fd, req, argp);
}
