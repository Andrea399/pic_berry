#!/bin/bash
# install-2026.sh — Pic & Berry su Raspberry Pi OS Trixie 32-bit (immagine dic 2026)
#
# Da eseguire dalla cartella del progetto (dove c'e' Pic_Berry.py):
#     bash install-2026.sh
#
# Cosa fa:
#   1. installa le dipendenze via apt (nessuna compilazione di librerie)
#   2. abilita il SPI (serve /dev/spidev0.1 per l'RFM12b su CE1)
#   3. mette l'utente nei gruppi spi+gpio (il modulo nuovo NON richiede root)
#   4. crea il virtualenv e compila il modulo PeB (spidev)
#   5. installa il servizio systemd peb.service (sostituisce PeB.sh dell'era jessie)
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="${SUDO_USER:-$(id -un)}"
VENV="$PROJECT_DIR/peb-venv"
SERVICE_SRC="$PROJECT_DIR/peb.service"
SERVICE_DST="/etc/systemd/system/peb.service"

step() { echo; echo "==> $*"; }

if [ ! -f "$PROJECT_DIR/Pic_Berry.py" ]; then
    echo "ERRORE: Pic_Berry.py non trovato in $PROJECT_DIR"
    echo "Esegui lo script dalla cartella del progetto."
    exit 1
fi

if [ ! -f "$PROJECT_DIR/module-spidev/PeBmodule_spidev.c" ]; then
    echo "ERRORE: manca la cartella del nuovo modulo."
    echo "  Atteso: $PROJECT_DIR/module-spidev/PeBmodule_spidev.c"
    echo
    echo "  Contenuto attuale di $PROJECT_DIR:"
    ls -la "$PROJECT_DIR"
    echo
    echo "La cartella module-spidev/ (con PeBmodule_spidev.c, rfm12b.h, setup.py,"
    echo "pyproject.toml) deve stare accanto a install-2026.sh e a Pic_Berry.py."
    echo "Se hai i file scaricati singolarmente, crea la cartella e spostali dentro:"
    echo "  mkdir -p module-spidev && mv PeBmodule_spidev.c rfm12b.h setup.py pyproject.toml module-spidev/"
    exit 1
fi

step "Controllo piattaforma"
ARCH="$(uname -m)"
case "$ARCH" in
    armv6l|armv7l) echo "architettura: $ARCH (ok)" ;;
    *) echo "ATTENZIONE: architettura $ARCH (attesa armv6l per il Pi 1 B+)" ;;
esac
if ! grep -q "trixie" /etc/os-release 2>/dev/null; then
    echo "ATTENZIONE: la release non risulta 'trixie' — script verificato su Trixie (dic 2026)"
fi

step "Pacchetti apt (tutte le dipendenze sono in Trixie)"
sudo apt update
sudo apt install -y \
    python3-venv python3-dev gcc \
    python3-mysqldb python3-paho-mqtt python3-dateutil python3-gpiozero \
    mariadb-server mosquitto

step "Abilito il SPI (raspi-config: serve /dev/spidev0.1)"
sudo raspi-config nonint do_spi 0

step "Gruppi spi e gpio per l'utente '$RUN_USER' (niente piu' root)"
sudo usermod -aG spi,gpio "$RUN_USER"

step "Creo il virtualenv $VENV (con i pacchetti apt visibili)"
python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install --upgrade pip

step "Compilo e installo il modulo PeB (spidev) nel virtualenv"
# --force-reinstall: se il modulo e' gia' presente viene ricompilato e
# aggiornato (lo script e' idempotente e si puo' rilanciare a ogni update)
"$VENV/bin/pip" install --force-reinstall --no-deps "$PROJECT_DIR/module-spidev"

step "Verifica import del modulo"
"$VENV/bin/python" - <<'EOF'
import PeB
print("import PeB ok — versione:", getattr(PeB, "__version__", "?"))
EOF

step "Installo il servizio systemd"
sed -e "s|__USER__|$RUN_USER|g" -e "s|__PROJECT_DIR__|$PROJECT_DIR|g" \
    "$SERVICE_SRC" | sudo tee "$SERVICE_DST" > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable peb.service

echo
echo "=============================================================="
echo "Installazione completata."
echo
echo "PROSSIMI PASSI:"
echo "  1) Se vieni da una SD vecchia, rimuovi l'avvio storico:"
echo "       sudo systemctl disable PeB.sh 2>/dev/null; sudo rm -f /etc/init.d/PeB.sh"
echo "     (l'utente 'pi' non esiste piu': crea il tuo utente col Imager)"
echo
echo "  2) Prima volta del database (config in Pic_Berry_C.py):"
echo "       sudo $VENV/bin/python $PROJECT_DIR/install.py"
echo
echo "  3) Test hardware dell'RFM12b (consigliato al primo avvio):"
echo "       $VENV/bin/python $PROJECT_DIR/test_peb.py"
echo "     (i gruppi spi/gpio valgono dal prossimo login: se il test"
echo "      fallisce sui permessi, riloggati o riavvia)"
echo
echo "  4) Avvia il servizio:"
echo "       sudo systemctl start peb"
echo "     Log in tempo reale:"
echo "       journalctl -u peb -f"
echo "=============================================================="
