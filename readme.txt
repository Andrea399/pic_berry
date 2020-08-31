release 2.0.0
uso mosqitto
    

ss.py server dentro thread

Per copiare SD: https://programmaticponderings.wordpress.com/2013/02/12/duplicating-your-raspberry-pis-sdhc-card/
gparted per vedere nome assegnato: /dev/mmcblk0
dd if=/dev/mmcblk0 of=~/sdhc-peb.bin        // crea immagine
dd if=~/sdhc-peb.bin of=/dev/mmcblk0	  //copia immagine su SD

Salve a tutti, questo thread riguarda il Pic & Berry. 
Il Pic & Berry è un sistema Open-Source per controllare l'impianto fotovoltaioco ON GRID e/o il consumo di energia elettrica mediante un Raspberry Pi che comunica con dei moduli Pic (Microchip) via radio a 433Mhz. 
Il software e la documentazione sono scaricabili dal link http://www.serielsrl.it/downloads . 
La parte che si occupa di comunicare con i Pic PER salvare i dati di produzione ed di consumo è scritta in Pyhon, mentre la parte per visualizzare i dati è scritta in HTML e PHP; i dati vengono prelevati direttamente dal contatore UFFICIALE (ENEL o altro gestore) mediante un sensore ottico. 
Per i dettagli del funzionamento vi rimando alla pagina WEB dedicata http://www.serielsrl.it/progetti/pic-berry 
, fermo restando che SONO A DISPOSIZIONE PER tutte le info e le modifiche CHE PENSATE SIA GIUSTO APPORTARE E CHE, PER FARE IN MODO CHE POSSANO ESSERE CONDIVISE DA TUTTI, verranno discusse in questo thread. 
Un saluto, 
Andrea

