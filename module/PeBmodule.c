 /* PeBmodule.c
 *
 *  Created on: 27/dic/2014
 *      Author: Andrea Sant
 *      
 *usare: python setup.py build
 *       python setup.py install
 *       
 *   python setup.py sdist   questo crea un file con dentro i sorgenti (trovo in dist)
 *
 *   python setup.py bdist_wininst
 *   python setup.py bdist_rpm
 *  python setup.py bdist_dumb  usare questo per inviare solo necessario (trovo in dist)
 *
 *  per installarlo usare:
 *  
 * sudo tar zxvf PeB-1.0.linux-armv6l.tar.gz -C /
 *      
 */

#include <Python.h>
#include "rfm12b.h"
#include <stdio.h>
#include <stdlib.h>
#include <bcm2835.h>
#include <unistd.h>
#include <string.h>
#include <stdint.h>
#include <sys/time.h>

#include <pthread.h>

// Variabili per la sincronizzazione
pthread_t rf12_thread;
pthread_mutex_t spi_mutex = PTHREAD_MUTEX_INITIALIZER;
unsigned char shared_rx_buffer[16]; // Buffer per i dati ricevuti
int new_data_flag = 0;              // 1 se c'è un nuovo pacchetto

//char MyID[4];
/*unsigned char rfm12_str[16]= "               ";

unsigned char c1;
signed int d1; // -32768 - 327687 range
signed int d2;
signed int d3;
signed int d4;
signed char c2;
*/
FILE *fp;
void* rfm12_interrupt_thread(void* arg) {
    unsigned char resdata[16];
    short crc;
    unsigned int crcmask = 0x99; // Lo stesso che usi in receive_data

    while(1) {
        if (bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == LOW) {

            pthread_mutex_lock(&spi_mutex);

            // 1. Reset interrupt hardware
            rf12_xfer(0x0000);

            // 2. Lettura dei 16 byte (Logica interna di rf12_rxdata)
            for (int i = 0; i < 16; i++) {
                resdata[i] = (unsigned char)rf12_xfer(0xB000);
            }

            // 3. Calcolo CRC (Esattamente come facevi in receive_data)
            crc = 0;
            for(int i = 0; i < 15; i++) { // data_len è 15, l'ultimo è il CRC
                crc = calc_crc(crc, resdata[i], crcmask);
            }

            // 4. Controllo integrità
            if (crc == resdata[15]) {
                // 5. DECRIPTAZIONE (La tua formula specifica)
                unsigned char rand_val = resdata[14]; // Sdata[RAND]

                for(int i = 0; i < 15; i++) {
                    if (i < 1 || i > 8) {
                        resdata[i] = (unsigned char)(resdata[i] - (rand_val / 2));
                    }
                }

                // 6. Copia nel buffer condiviso per Python
                memcpy(shared_rx_buffer, resdata, 16);
                new_data_flag = 1;
            } else {
                // Se il CRC fallisce, ignoriamo il pacchetto (spazzatura radio)
                // printf("Ricevuto pacchetto ma CRC fallito\n");
            }

            // 7. Reset FIFO (Sempre necessario per l'RFM12B)
            rf12_xfer(0xCA81);
            rf12_xfer(0xCA83);

            pthread_mutex_unlock(&spi_mutex);

            // Attesa che il pin torni alto
            while(bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == LOW) {
                usleep(100);
            }
        }
        usleep(5000);
    }
    return NULL;
}

/*
void* rfm12_interrupt_thread(void* arg) {
    while(1) {
        if (bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == LOW) {

            pthread_mutex_lock(&spi_mutex);

            // 1. Reset interrupt hardware
            rf12_xfer(0x0000);

            // 2. Lettura dei 16 byte
            unsigned char temp[16];
            for (int i = 0; i < 16; i++) {
                temp[i] = (unsigned char)(rf12_xfer(0xB000) & 0xFF);
            }

            // 3. Calcolo CRC per verificare l'integrità (opzionale ma consigliato)
            short crc = 0;
            unsigned int crcmask = 0x99;
            for(int i = 0; i < 15; i++) {
                crc = calc_crc(crc, temp[i], crcmask);
            }

            // Procediamo solo se il CRC coincide (il byte 15 è il CRC inviato)
            if (crc == temp[15]) {

                // 4. DECRIPTAZIONE con la tua formula: Sdata[i] - Sdata[RAND]/2
                unsigned char rand_val = temp[14]; // RAND è in posizione 14

                for (int i = 0; i < 15; i++) {
                    if (i < 1 || i > 8) {
                        // Usiamo la tua formula esatta
                        temp[i] = (unsigned char)(temp[i] - (rand_val / 2));
                    }
                }

                // 5. Copia nel buffer per Python
                memcpy(shared_rx_buffer, temp, 16);
                new_data_flag = 1;
            }

            // 6. Reset FIFO (fondamentale per non avere dati "slittati")
            rf12_xfer(0xCA81);
            rf12_xfer(0xCA83);

            pthread_mutex_unlock(&spi_mutex);

            // Attesa risalita pin nIRQ
            while(bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == LOW) {
                usleep(100);
            }
        }
        usleep(5000);
    }
    return NULL;
}
*/

/*

void* rfm12_interrupt_thread(void* arg) {
    while(1) {
        // Aspetta che il pin nIRQ (GPIO 22 / Pin 15) vada LOW
        if (bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == LOW) {

            pthread_mutex_lock(&spi_mutex);

            // 1. Leggi il registro di stato per resettare l'interrupt
            unsigned int status = rf12_xfer(0x0000);


            // 2. Lettura dei 16 byte nel buffer temporaneo
            unsigned char temp_buffer[16];
            for (int i = 0; i < 16; i++) {
                temp_buffer[i] = (unsigned char)(rf12_xfer(0xB000) & 0xFF);
            }

            // 3. DECRIPTAZIONE
            // Recuperiamo il valore RAND (che nel tuo protocollo è in Sdata[RAND])
            // Assicurati che l'indice RAND (es. 14) sia definito correttamente
            unsigned char rand_val = temp_buffer[RAND];

            for (int i = 0; i < 16; i++) {
                // Decriptiamo solo i byte che erano stati criptati in TX
                // (logica: se i < 1 o i > 8)
                if (i < 1 || i > 8) {
                    temp_buffer[i] = (unsigned char)(temp_buffer[i] - rand_val);
                }
            }

            // 4. Copia i dati decriptati nel buffer condiviso per Python
            memcpy(shared_rx_buffer, temp_buffer, 16);
            new_data_flag = 1;


            // 5. Resetta il FIFO
            rf12_xfer(0xCA81);
            rf12_xfer(0xCA83);

            pthread_mutex_unlock(&spi_mutex);

            // Attendi che il pin torni alto (fine interrupt hardware)
            while(bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == LOW) {
                usleep(100);
            }
        }
        usleep(5000); // 5ms di pausa per non sovraccaricare la CPU
    }
    return NULL;
}// Avvia il thread (chiamalo una volta dopo rfm12b_initialize)
*/
static PyObject* Py_rfmStart(PyObject* self, PyObject* args) {
    if (pthread_create(&rf12_thread, NULL, rfm12_interrupt_thread, NULL)) {
        return Py_BuildValue("i", -1);
    }
    return Py_BuildValue("i", 0);
}

// Python chiama questa funzione nel loop principale per vedere se ci sono dati
static PyObject* Py_rfmCheck(PyObject* self, PyObject* args) {
    PyObject* result = Py_None;

    pthread_mutex_lock(&spi_mutex);
    if (new_data_flag) {
        result = Py_BuildValue("y#", shared_rx_buffer, 16);
        new_data_flag = 0; // Consumato
    } else {
        Py_INCREF(Py_None);
    }
    pthread_mutex_unlock(&spi_mutex);

    return result;
}

unsigned int debugvalue; //  0x0000 read from RFM12


/*
   * low level function sending spi-command (a word) to rfm12b,\n
   * used almost from all other functions
   */
uint16_t rf12_xfer(uint16_t cmd)
{
    char buffer[2];
    uint16_t reply;
    buffer[0] = cmd >> 8;
    buffer[1] = cmd;
    bcm2835_spi_transfern(buffer,2);
    reply = buffer[0] << 8;
    reply |= buffer[1];
    return reply;
}

void rfm12b_reinitialize(void)
{
    printf ("reinit...");
    waitms(500);
    
    rf12_xfer(0x80d7); //B2.2 el , ef , 433band, 15.5pf (x1-x4 Crystal Load Capacitance [pF])   // utile per sbloccare Configuration Setting Command
    rf12_xfer(0x82d9); //B2.3 er , ebb , !Et , Es , Ex , !eb , !ew , !dc SANT 2016 // Power Management Command
    rf12_xfer(0xa67c); //B2.4 434,15 MHz (*2) (F=1660) // per sbloccare trasmissione !!!!
    rf12_xfer(0xc647); //B2.5 4.8kbps   // datarate   //utile per sbloccare
    rf12_xfer(0x94a4); //B2.6 Vdi Fast , 134 kHz Bandbreite, 0db AbschwÃ€chung , -79dbm Schwellwert // questa serve quando si pianta, inviando da qui in su lo sblocco  
    rf12_xfer(0xc2ac); //B2.7 Al , !ml , Dig , Dqd4
    rf12_xfer(0xca81); //B2.8 Fifo8 , Sync , !ff , !Dr //Init FIFO 
    //Synchron pattern Command:
    rf12_xfer(0xced4); // SYNC=2DD4Ã¯ÂŒ.
    rf12_xfer(0xc483); //B2.10 Keep Offset , No Rstric , !st , !fi , Oe , En
    rf12_xfer(0x9850); //B2.11 90 kHz , power - 0 dB
    //PLL Setting Command:
    rf12_xfer(0xcc77); // OB1,OB0,LPX,!ddy,DDIT,BW0
    rf12_xfer(0xe000); //B2.13 no wakeup
    rf12_xfer(0xc800); //B2.14 !en
    rf12_xfer(0xc0E0); //B2.15 10 MHz , 2.2V Schwellwert Low Battery Detector
    rf12_xfer(0xca83); //B2.8 Fifo8 , Sync , !ff , !Dr //Enable FIFO
    waitms(500);   
}


/**
   * enables FIFO fill of rfm12b after synchron pattern reception,\n
   * receiver activated either since initialization or previous transmission event
   */
void activate_receiver(void)
{   // SANT AGGIUNGRE CONTROLLO (per pic, qui è gia in altra funzione)
    //rf12_xfer(0xca81); //B2.8 Fifo8 , Sync , !ff , Dr
    pthread_mutex_lock(&spi_mutex);
    rf12_xfer(0xca83); //B2.8 Fifo8 , Sync , ff , Dr
    waitms(2);
    rf12_xfer(0x82d9); //B2.3 er, ebb, !et, es, ex, !eb, !ew, dc apr2016
    waitms(2);
    debugvalue = rf12_xfer(0x0000);
    if (debugvalue & 0x4000) {
        rfm12b_reinitialize();
    }
    pthread_mutex_unlock(&spi_mutex); // AGGIUNGI QUESTO
    Py_INCREF(Py_None);
    return;
}

/**
   * disables FIFO fill of rfm12b, receiver keeps active
   */
void Deactivate_receiver( void)
{
    //rf12_xfer(0x8209); //B2.3 !er , !ebb , !Et , !Es , Ex , !eb , !ew , dc
    rf12_xfer(0xca81); //B2.8 Fifo8 , Sync , !ff , Dr
    return;
}

/**	 calcolate CRC
   * \param crc
   * \param dato current data byte to be added to crc\n
   * \param mask crc mask\n
   * \return recalculated crc\n
   */
unsigned int calc_crc(unsigned int crc, unsigned int dato, unsigned int mask)
{
    unsigned char i;
    for(i = 0; i < 15; i++)
        {
            // XOR Dato  1 !=0
            if((crc ^ dato) & 1)
                {
                    crc = (unsigned int)((crc >> 1) ^ mask);
                }
            else
                {
                    crc >>= 1;
                }
            dato >>= 1;
        }
    return (crc);
}
/**
   * \param Timeout value, timeout is reached
   * \return value of time variable ended up as nIRQ got low or zero if timeout reached (nIRQ always high)
   *
   * Waiting for nIRQ getting low, needed for transmission control\n
   * nIRQ is getting low if rfm12b is ready for next byte to transmit
   */
unsigned int wait_rfm12( unsigned int Timeout)
{
    unsigned int T;
    T = 0;
    do
	{
		T += 1;
		waitus (100);
	}
    while (((unsigned int) bcm2835_gpio_lev(RPI_V2_GPIO_P1_15) == 1)&& (T < Timeout));//RPI_V2_GPIO_P1_15 -> GPIO22!!!
    // waitus(200);  // apr 2016
    if (T < Timeout) return T;
    else return 0;
}

/**
   * create delay in microseconds
   */
void waitus (unsigned int delaytime)
{
    usleep(delaytime);
}
void waitms (unsigned int delaytime)
{
    usleep(delaytime*1000);
}
/**
   * \param data data structure to be transmitted\n
   * \param number number of bytes to be transmitted (16)\n
   * \return 1 if success, 0 if transmission failed
   *
   * activating transmitter of rfm12b, sending preamble 3 times\n
   * sending sync word, sending data bytes, sending preamble 3 times\n
   * deactivate transmitter, reactivate receiver\n
   */
unsigned int rf12_txdata(char *data, unsigned char number)
{
    unsigned int i=0;
    
    //unsigned char *tmp;
    //tmp=data;
    
    //rf12_xfer(0x8238); // !er,!ebb,et,es,  ex,!eb,!ew,!dc
    rf12_xfer(0x8279); // !er,ebb,et,es,  ex,!eb,!ew,!dc    SANT 2016 per velocizzare lo switch
    
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    debugvalue = rf12_xfer(0x0000); //read status to get nIRQ high
    // debugRf(debugvalue, 2 );
    if (wait_rfm12(TIMEOUT) == 0) return 0;

    rf12_xfer(0xB8AA); // Preamble AA
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); // Preamble AA
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); // Preamble AA
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB82D); // SyncWord Teil 1
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8D4); // SyncWord Teil 2
    for (i=0; i<number; i++)
        {
            if (wait_rfm12(TIMEOUT) == 0) return 0;
            rf12_xfer(0xB800|*(data++));
            debugvalue = rf12_xfer (0x0000);
	    
        }

    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); // Preamble AA
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); // Preamble AA
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    rf12_xfer(0xB8AA); // Preamble AA
    if (wait_rfm12(TIMEOUT) == 0) return 0;
    //rf12_xfer(0x8208); //  !er,!ebb,!et,!es,  ex,!eb,!ew,!dc
    //disable transmitter, reactivate receiver:
    //rf12_xfer(0x82d9); //B2.3 er , ebb , !Et , Es , Ex , !eb , !ew , dc
    rf12_xfer(0x82d9); //B2.3 er , ebb , !Et , Es , Ex , !eb , !ew , !dc SANT 2016  riabilito ricezione
    // printf("\t\t\tTransmission  ended \n");

    return 1;
}

/**
   * \param number number data bytes to receive
   * \param timeout if true, polling nIRQ for some time to see,\n
   * if there is data to receive within time --> used for acknowledge\n
   * if false, waiting for data forever (waiting while nIRQ is high)
   * \return 0 if data received (one byte reception enough for successful acknowledge), 1 if timeout remains true
   *
   * receiving data bytes
   */
unsigned int rf12_rxdata( char* data, unsigned int number, bool timeout)
{
    unsigned char i;
    unsigned int T;
    
    // activate_receiver(); //  SANT Attivo da Python
    for (i=0; i<number; i++)
	{		
		rf12_xfer(0x0000);			
		if (timeout==true)
		{
			T=0;
			do
			{
				T++;
				//waitus (100);

			}
			while (bcm2835_gpio_lev(RFM_IRQ) && (T<TIMEOUT_ACK));
			printf("timeout= %d",T);
			if (T<TIMEOUT_ACK)
			{
				rf12_xfer(0x0000);				
				*data= rf12_xfer(0xB000); //(char)
				data++;
				timeout=false;
			}
			if (timeout == true)
			{
			    /*
			    rf12_xfer(0x0000);
			    rf12_xfer(0xB000);
			    rf12_xfer(0x0000);
			    rf12_xfer(0xB000);
			    rf12_xfer(0x0000);
			    rf12_xfer(0xB000);
			    rf12_xfer(0x0000);
			    rf12_xfer(0xB000);
			    */
			    Deactivate_receiver();    //  SANT disAttivo da Python
			    printf ("TEMPO SCADUTO %d\n",T);
			    return 1;
			}
		}
		else
		{
			// printf("before nIRQ \n");
			T=0; // ho messo anche qui uscita dopo timeout per evitare piantamenti !!!!!
			while(bcm2835_gpio_lev(RFM_IRQ) && (T<TIMEOUT_ACK))T++;
			rf12_xfer(0x0000);			
			*data= rf12_xfer(0xB000); //(char)
			data++;
		}

	}
Deactivate_receiver();    //  SANT disAttivo da Python
return 0;
}



/**
   * \check if the Sdata is for me\n
   * \param Sdata data received\n
   * \return true for me, false not for me
   */
bool CheckDest( char* Sdata, char* MyID)
{
    if (Sdata[NET]== MyID[1] && Sdata[DEST]== MyID[0] && Sdata[PWD]== MyID[2])
        {return true;}
    else{
    return false;}
}

void debugRf(unsigned int status, unsigned int dove)
{
    
    // printf("stato: 0x%x %d\n",status,dove);
    
}


PyDoc_STRVAR(spi_init_doc,
		"spiInit(void)\n\n"
		"Init bus SPI\n"
		"Void, Void \n");
/**
   * Initialization of RPi's SPI-Bus, bcm2835-library used,\n
   * GPIO 7 (Pin 26) used for Chip Enable and GPIO-Pin 22 (Pin 15!) for nIRQ
   */
//void spi_init()
static PyObject* spi_init (PyObject* self)
{
    if (!bcm2835_init())
        exit (1);
    bcm2835_spi_begin();
    bcm2835_spi_setBitOrder(BCM2835_SPI_BIT_ORDER_MSBFIRST);
    bcm2835_spi_setDataMode(BCM2835_SPI_MODE0);
    bcm2835_spi_setClockDivider(BCM2835_SPI_CLOCK_DIVIDER_128);   // 2MHz
    bcm2835_spi_chipSelect(RFM_CE);  // SPI_CS1
    bcm2835_spi_setChipSelectPolarity(RFM_CE, LOW);

    //Set IRQ pin details
    bcm2835_gpio_fsel(RFM_IRQ, BCM2835_GPIO_FSEL_INPT);
    bcm2835_gpio_set_pud(RFM_IRQ, BCM2835_GPIO_PUD_UP);

    Py_INCREF(Py_None);
    return Py_None;

}

PyDoc_STRVAR(rfm12b_initialize_doc,
		"rfmInit(bus, device)\n\n"
		"Connects the object to the specified SPI device.\n"
		"open(X,Y) will open /dev/spidev-X.Y\n");
/**
   * 433MHz-band, 434.15 MHz, 4.8kbps, receiver activated,\n
   * Synchronization activation, 90kHz output frequency, 134 kHz receiver bandwidth
   */
static PyObject* rfm12b_initialize (PyObject* self, PyObject *args)
{
    //rf12_xfer(0x80d7); SANT 2016 commentato perche doppio vedi sotto
    
    // vedere come fare a sbloccare modulo quando si pianta:
    // devo inviare 0x80d7, a67c,c647,94a4 di solito trovo il bit 8 (RSSI) alto dallo status register 0x0000 

    // 1. Acquisizione del Lock per proteggere il bus SPI
    pthread_mutex_lock(&spi_mutex);
    rf12_xfer(0x80d7); //80d8 B2.2 el , ef , 433band, 15.5pf (x1-x4 Crystal Load Capacitance [pF])   // utile per sbloccare Configuration Setting Command
    //rf12_xfer(0x82d9); //B2.3 er , ebb , !Et , Es , Ex , !eb , !ew , dc
    rf12_xfer(0x82d9); //B2.3 er , ebb , !Et , Es , Ex , !eb , !ew , !dc SANT 2016 // Power Management Command
    rf12_xfer(0xa67c); //B2.4 434,15 MHz (*2) (F=1660) // per sbloccare trasmissione !!!!
    rf12_xfer(0xc647); //B2.5 4.8kbps   // datarate   //utile per sbloccare
    rf12_xfer(0x94a4); //B2.6 Vdi Fast , 134 kHz Bandbreite, 0db AbschwÃ€chung , -79dbm Schwellwert // questa serve quando si pianta, inviando da qui in su lo sblocco  
    rf12_xfer(0xc2ac); //B2.7 Al , !ml , Dig , Dqd4
    rf12_xfer(0xca81); //B2.8 Fifo8 , Sync , !ff , !Dr //reset FIFO
    
    //Synchron pattern Command:
    rf12_xfer(0xced4); // SYNC=2DD4Ã¯ÂŒ.
    rf12_xfer(0xc483); //B2.10 Keep Offset , No Rstric , !st , !fi , Oe , En
    rf12_xfer(0x9850); //B2.11 90 kHz , power - 0 dB
    //PLL Setting Command:
    rf12_xfer(0xcc77); // OB1,OB0,LPX,!ddy,DDIT,BW0
    rf12_xfer(0xe000); //B2.13 no wakeup
    rf12_xfer(0xc800); //B2.14 !en
    rf12_xfer(0xc0E0); //B2.15 10 MHz , 2.2V Schwellwert Low Battery Detector
    rf12_xfer(0xca83);  // ENABLE FIFO
    // 2. Rilascio del Lock
    pthread_mutex_unlock(&spi_mutex);
    Py_INCREF(Py_None);
    return Py_None;

}

PyDoc_STRVAR(receive_data_doc,
		"rfmRX(Timeout, To,Net,Pwd)\n\n"
		"bool, per verificare se è per me, Net Pwd.\n"
		"return \n");

/**
   * \param timeout forwarded to rf12_rxdata\n
   * \param n number of bytes to be received\n
   * \return address to first received byte if successful, NULL if not
   *
   * if timeout is true, reception of only one byte containing the back transmitted\n
   * destination id from receiver is enough for verifying sucessful data transmission\n
   * getting data through rf12_rxdata,\n
   * doing crc-check, copying data to global variable res_buffer
   */


static PyObject*  receive_data(PyObject* self, PyObject *args)
{
	bool timeout;
	unsigned int n=16;

	unsigned char c1;
	signed short int d1; // -32768 - 32767 range
	signed short int d2;
	signed short int d3;
	signed short int d4;
	unsigned char c2;
	unsigned char From;
	// unsigned char To;
	unsigned char Net;
	unsigned char Pwd;
	char Sdata[n];
	// unsigned char* resdata;
	char* resdata = (char *) malloc(sizeof(char)*n);
	char MyID[3];
	//datapacket* toSend;

	char MyTo;
	char MyNet;
	char MyPwd;
/*

	unsigned char* msg;
	msg = (unsigned char*) malloc(sizeof(unsigned char)*10);

*/



	//if (!PyArg_ParseTuple(args, "bhhh", &timeout,&MyTo, &MyNet,&MyPwd))
	if (!PyArg_ParseTuple(args, "bbbb", &timeout,&MyTo, &MyNet,&MyPwd))
	
	{
		return NULL; // return error if not found
	}



    unsigned char data_len = n-1;  //Led senza crc
    unsigned int crcmask = 0x99;  //CRC Maske 1001 1001
    short crc = 0;                //CRC Init
    unsigned int i;               //Init



    unsigned int f;
    MyID[0]= MyTo; //IO
	MyID[1]= MyNet; // rete
	MyID[2]= MyPwd; //pwd


    if (! rf12_rxdata (resdata,n,timeout))
    {
    	for(i = 0; i < data_len; i++)
		{
			//CRC calcolo
			crc = calc_crc(crc, *(resdata+i), crcmask);
		}
		if ((crc==*(resdata+data_len)) || (timeout==true)) //if timeout-mode --> no matter what data received --> error on receiver-device --> transmitting package repeatingly must be initiated
		{
			memcpy(Sdata, resdata, sizeof( char)*n);
			free(resdata);
			for(i = 0; i < data_len; i++) //decripto stringa
			{
				if (i < 1 || i > 8)
				{
					Sdata[i]= Sdata[i]-Sdata[RAND]/2;
				}
			}

			if(CheckDest(Sdata,MyID)) //if timeout-mode --> no matter what data received --> error on receiver-device --> transmitting package repeatingly must be initiated
			{

				printf(" mio ");
				for (f=0; f<n; f++)
				{
					printf("-%x", Sdata[f]);

				}
				printf("\n");

				c1=Sdata[C1];
				d1=((Sdata[D1] << 8)+Sdata[D1+1]);
				d2=((Sdata[D2] << 8)+Sdata[D2+1]);
				d3=((Sdata[D3] << 8)+Sdata[D3+1]);
				d4=((Sdata[D4] << 8)+Sdata[D4+1]);
				c2=Sdata[C2];
				From=Sdata[TRAS];
				Net=Sdata[NET];
				Pwd=Sdata[PWD];
				//To = Sdata[DEST]; // tolto perchè inutile

				return Py_BuildValue("Ciiiiiiii",c1, d1,d2,d3,d4,c2,From,Net,Pwd);

			}
			else
			{
				printf("non mio");
				for (f=0; f<16; f++)
				{
					printf("-%x", Sdata[f]);
				}
                debugvalue = rf12_xfer(0x0000); // aggiunto perche c'era sotto !!! vedere cosa serve
               
		printf("\n");
							                
				Py_INCREF(Py_None);
				return Py_None;

				// return NULL;
			}
		}
		else
		{
			printf("sbaglio");
			debugvalue = rf12_xfer(0x0000);			
			free(resdata);
			Py_INCREF(Py_None);
			return Py_None;
			//return NULL;
		}
	}
	else
	{
		debugvalue = rf12_xfer(0x0000);		
		free(resdata);
		Py_INCREF(Py_None);
		return Py_None;
		//return NULL;
	}

}

PyDoc_STRVAR(transmit_data_doc,
	"rfmTX(String,To,From,Net,Pwd,)\n\n"
	"Transmitt data ATTENZIONE HO INVERTITO FROM E TO PER PYTHON \n"
	"\n");
static PyObject* transmit_data(PyObject* self, PyObject *args)
{
    char crypt = 2;
    unsigned char c1;
    signed short int d1, d2, d3, d4;
    unsigned char c2, To, From, Net, Pwd;
    char Sdata[16];
    unsigned int data_len = 15; // Len of string -crc
    unsigned int crcmask = 0x99;
    short crc = 0;
    unsigned int i;
    int f = 0;

    // Oggetto da restituire a Python
    PyObject* py_result = NULL;

    // 1. Parsing degli argomenti (FUORI dal lock)
    if (!PyArg_ParseTuple(args, "Chhhhbbbbb", &c1, &d1, &d2, &d3, &d4, &c2, &To, &From, &Net, &Pwd))
    {
        return NULL; // Se il parsing fallisce, usciamo subito (il lock non è ancora preso)
    }

    // 2. ACQUISIZIONE LOCK: Da qui in poi usiamo "goto cleanup" per uscire
    pthread_mutex_lock(&spi_mutex);

    // Preparazione pacchetto (Sdata)
    Sdata[C1] = c1;
    Sdata[D1] = d1 >> 8;
    Sdata[2]  = d1;
    Sdata[D2] = d2 >> 8;
    Sdata[4]  = d2;
    Sdata[D3] = d3 >> 8;
    Sdata[6]  = d3;
    Sdata[D4] = d4 >> 8;
    Sdata[8]  = d4;
    Sdata[9]  = c2;
    Sdata[DEST] = To;
    Sdata[TRAS] = From;
    Sdata[NET]  = Net;
    Sdata[PWD]  = Pwd;

    if (crypt) {
        Sdata[RAND] = (rand() % DIV);
    } else {
        Sdata[RAND] = 0;
    }

    // Debug opzionale (puoi rimuoverlo se rallenta)
    printf("Prima di criptare: ");
    for (f = 0; f < 16; f++) {
        printf("-%x", (unsigned char)Sdata[f]);
    }
    printf("\n");

    // Criptazione
    for(i = 0; i < data_len; i++) {
       if (i < 1 || i > 8) {
          Sdata[i] = Sdata[i] + Sdata[RAND];
       }
    }

    // Calcolo CRC
    for(i = 0; i < data_len; i++) {
        crc = calc_crc(crc, Sdata[i], crcmask);
    }
    Sdata[CRC] = (unsigned char) crc;

    // 3. INVIO FISICO: rf12_txdata usa internamente bcm2835_spi_transfer
    // Grazie al mutex, il thread di ricezione aspetterà che finiamo qui.
    rf12_txdata(Sdata, 16);

    // Prepariamo il ritorno di successo per Python
    Py_INCREF(Py_None);
    py_result = Py_None;

   // 4. RILASCIO LOCK: Fondamentale per non bloccare il sistema
    pthread_mutex_unlock(&spi_mutex);

    return py_result;
}





/*
static PyObject* transmit_data(PyObject* self, PyObject *args)
//static PyObject* transmit_data(unsigned short tn, datapacket* toSend)
{	char crypt =2;
	unsigned char c1;
	signed short int d1, d2, d3, d4; // -32768 - 327687 range
	unsigned char c2, To, From, Net, Pwd;
	char Sdata[16];
    unsigned int data_len= 15; //Len of string -crc
    unsigned int crcmask = 0x99; //Polynom  CRC Polynom 1001 1001

	if (!PyArg_ParseTuple(args, "Chhhhbbbbb", &c1,&d1,&d2,&d3,&d4,&c2,&To, &From, &Net, &Pwd ))
	//if (!PyArg_ParseTuple(args, "hhhhhhhhh", &d1,&d2,&d3,&d4,&c2,&To, &From, &Net, &Pwd ))
	{
		return NULL;
	}

    Sdata[C1] = c1 ;
    Sdata[D1] = d1 >> 8;
	Sdata[2] = d1;
	Sdata[D2] = d2>>8;
	Sdata[4] = d2;
	Sdata[D3] = d3>>8;
	Sdata[6] = d3;
	Sdata[D4] = d4>>8;
	Sdata[8] = d4;
	Sdata[9] = c2;
	Sdata[DEST] = To;
    Sdata[TRAS] = From;
    Sdata[NET] = Net;
    Sdata[PWD] = Pwd;

    if (crypt)
    {
    	Sdata[RAND] =(rand()% DIV);
    }
    else
    {
    	Sdata[RAND] =0;
    }

  	short crc = 0; //Initi CRC
  	unsigned int i;
  	//debug(Sdata);
  	//for(i = 0; i < data_len; i++)
		//CRIPTO
	//{   if (daten[i] == 32)
	//		daten[i]=32+rand()%DIV; //CRC bilden
	//}
  	int f =0;
	
	
	
	
	
  	printf(" prima di criptare  ");
  	for (f=0; f<16; f++)
  	{
  		printf("-%x", Sdata[f]);
	}
  	printf("\n");



  	for(i = 0; i < data_len; i++)
	//CRIPTO
	{
  		if (i < 1 || i > 8)
		{
  			Sdata[i]=Sdata[i]+Sdata[RAND]; //cripto stringa

		}
	}

    for(i = 0; i < data_len; i++)  //CRC
        {
            crc = calc_crc(crc, Sdata[i], crcmask); //CRC
        }
    Sdata[CRC] = (unsigned char) crc;

    // debug(Sdata);


    rf12_txdata (Sdata, 16);
    //rf12_xfer(0x0000);
    // free(Sdata);
    Py_INCREF(Py_None);
    return Py_None;
}
*/





static PyObject *PeBError;

static PyObject* PeB_say(PyObject* self, PyObject *args)
	{
	const char* msg;
	int sts = 0;
	if (!PyArg_ParseTuple(args, "s", &msg))
	{
		return NULL; // return error if not foud
	}
	if(strcmp(msg,"This_is_an_error") == 0)
	{
		PyErr_SetString(PeBError,"This is a exception error");
		return NULL;
	}
	else
	{
		printf("Stampa in C: %s\n", msg);
		sts = 21; // return 0 se ok
	}

	return Py_BuildValue ("i", sts); // ritorna oggeto come stringa !!
}

static PyObject* Pyactivate_receiver( PyObject* self)
{
    pthread_mutex_lock(&spi_mutex);
    //rf12_xfer(0xca81); //B2.8 Fifo8 , Sync , !ff , Dr
    rf12_xfer(0xca83); //B2.8 Fifo8 , Sync , ff , Dr
    waitms(2); //2025
    rf12_xfer(0x82d9); //B2.3 er, ebb, !et, es, ex, !eb, !ew, dc  // deve essere d9 !!! 
    waitms(2); // 2025
    debugvalue = rf12_xfer(0x0000);
    if (debugvalue & 0x4000) {
        rfm12b_reinitialize();
    }
    pthread_mutex_unlock(&spi_mutex); // AGGIUNGI QUESTO
    Py_INCREF(Py_None);
    return Py_None;
}

/**
   * disables FIFO fill of rfm12b, receiver keeps active
   */
static PyObject* PyDeactivate_receiver( PyObject* self)
{
    pthread_mutex_lock(&spi_mutex);
    //rf12_xfer(0x8209); //B2.3 !er , !ebb , !Et , !Es , Ex , !eb , !ew , dc
    rf12_xfer(0xca81); //B2.8 Fifo8 , Sync , !ff , Dr
    pthread_mutex_unlock(&spi_mutex);
    Py_INCREF(Py_None);
    return Py_None;
}

static PyObject* PyTest_interrupt( PyObject* self)
{
    int data;
    //data=rf12_xfer(0x0000);
    data= ! bcm2835_gpio_lev(RPI_V2_GPIO_P1_15);
    return Py_BuildValue("i",data);
    
}



static PyObject* PyWrite( PyObject* self, PyObject *args)
{
    unsigned long int n1;
    if (!PyArg_ParseTuple(args, "I", &n1))
	//if (!PyArg_ParseTuple(args, "hhhhhhhhh", &d1,&d2,&d3,&d4,&c2,&To, &From, &Net, &Pwd ))
	{
		return NULL;
	}
    int data;
    // 1. Acquisizione del Lock per proteggere l'accesso al bus SPI
    pthread_mutex_lock(&spi_mutex);

    //data=rf12_xfer(0x0000);
    data=rf12_xfer(n1);
    // 3. Rilascio del Lock
    pthread_mutex_unlock(&spi_mutex);

    return Py_BuildValue("i",data);
    
}



static PyMethodDef PeB_methods[] ={
   // "Nome PY", funz C,       pres. argomenti , 		descrizione
	{"spiInit",(PyCFunction)spi_init,METH_NOARGS, spi_init_doc },
	{"rfmInit",(PyCFunction)rfm12b_initialize,METH_NOARGS, rfm12b_initialize_doc },
	{"rfmTX",(PyCFunction)transmit_data, METH_VARARGS, transmit_data_doc },
	{"rfmRX",(PyCFunction)receive_data, METH_VARARGS, receive_data_doc },
	{"rfmStart",(PyCFunction)Py_rfmStart, METH_NOARGS, "Avvia il thread di ricezione C"},
    {"rfmCheck",(PyCFunction)Py_rfmCheck, METH_NOARGS, "Controlla se ci sono dati ricevuti dal thread"},
	{"say_hello",(PyCFunction)PeB_say, METH_VARARGS, "Say hallo from c"},
	{"rfmEn",(PyCFunction)Pyactivate_receiver, METH_NOARGS, "Active Receiver"},
	{"rfmDe",(PyCFunction)PyDeactivate_receiver, METH_NOARGS, "Deactive Receiver"},
	{"rfmTi",(PyCFunction)PyTest_interrupt, METH_NOARGS, "Test Interrupt"},
	{"rfmWr",(PyCFunction)PyWrite, METH_VARARGS, "Test Interrupt"},
	{NULL,NULL, 0, NULL}
};

// Struttura di definizione del modulo
static struct PyModuleDef peb_module_def = {
    PyModuleDef_HEAD_INIT,
    "PeB",              // Nome che userai in Python: import PeB
    NULL,
    -1,
    PeB_methods         // Riferimento alla tabella sopra
};

// Funzione di inizializzazione per Python 3
PyMODINIT_FUNC PyInit_PeB(void) {
    PyObject *m;
    m = PyModule_Create(&peb_module_def); // Usa il nome corretto della struttura
    if (m == NULL) return NULL;

    // Crea l'oggetto per gestire gli errori
    PeBError = PyErr_NewException("PeB.error", NULL, NULL);
    Py_XINCREF(PeBError);
    PyModule_AddObject(m, "error", PeBError);

    return m;
}

/*
PyMODINIT_FUNC
initPeB(void)
{
	PyObject *m;
	m = Py_InitModule("PeB", PeB_methods);
	if (m == NULL) return;
	PeBError = PyErr_NewException("PeB.error", NULL, NULL);
	Py_INCREF(PeBError);
	PyModule_AddObject(m,"error", PeBError);
}
*/