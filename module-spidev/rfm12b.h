 /** @file rfm12b.h
 *   
 * @author Peter Emmerling 
 * 
 * @date 31.01.2013 
 * 
 * @version 0.7 
 * basic defines, data structures,and function prototypes
 * used from both, transmitter and receiver
 * 
 */

#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
#include <stdint.h>
#include <Python.h>

#ifndef _STDBOOL_H
#define _STDBOOL_H
#define bool _Bool //Bool als Datentyp hinzufügen
#define true 1
#define false 0
#define __bool_true_false_are_defined 1

#endif

#define TIMEOUT 1000 //Timeout for transmitting data
#define TIMEOUT_ACK 9000000//900000 // era 500000 28/08/15Timeout for waiting for acknowledge
#define Master 0
#define Slave 1

#define C1      0
#define D1      1
#define D2      3
#define D3      5
#define D4      7
#define C2      9
#define DEST    10  // a (per) RICEVITORE (Risponde al suo ID ed a id = 0 (TUTTI nella RETE)
#define TRAS    11  // da trasmettitore 0 155
#define NET     12  // rete 0 155
#define PWD     13  // password da 0 a 155
#define RAND    14  // Random da 0 a 99  (32767 max/313)
#define CRC     15  // crc

#define DIV     100  // divisore per random
typedef enum { MASTER, SLAVE } geraetetyp;

struct struct_packet
{
	char data[10];
    char tras;
    char net;
    char pwd;
    char dest;
    char rand;
    char crc;
};

typedef struct struct_packet datapacket;

#define MaxTeilnehmer 3 //maximale Teilnehmeranzahl (höchstens 9)

#define RFM_IRQ 22			//IRQ GPIO pin. entspricht RPI_V2_GPIO_P1_15
#define RFM_CE BCM2835_SPI_CS1  //SPI chip select


#define GERAETID '1' //ID des Gerätes (eindeutig)
#define GERAETETYP Master //definiert ob Master oder Slave
#define dataToSend "XxXxXxXxXxXxXQEC"

//! Initialize device list, not used yet!
void init_device_list (void);
//! Initialize rfm12b module for 434,15 MHz modulation frequenzy and 4,8k baud rate
void rfm12b_reinitialize (void);
//! Calculate custom crc
unsigned int calc_crc (unsigned int, unsigned int, unsigned int);
//! Convert from char to int
int char_to_int (char);
//! Convert from int to char
char int_to_char (int);
//! Low level function for communication with the rfm12b via SPI of the RPi
uint16_t rf12_xfer (uint16_t);
//! Transmitting 16 data bytes with preamble and synchronisation word
unsigned int rf12_txdata(char*, unsigned char );
//! Receiving 16 data bytes with or without timeout functionality
unsigned int rf12_rxdata(char*, unsigned int, bool ); //Rohdaten empfangen
//! Function managing data receiption
		//unsigned char* receive_data(bool, unsigned int); //Rohdaten aufbereiten
//! Function managing data transmission
		//void transmit_data (unsigned short, datapacket*);
//! Initialize SPI of the Raspberry Pi using bcm2835-library
		//void spi_init (void);
//! Wait microseconds using the usleep-function
void waitus (unsigned int);
void waitms (unsigned int);
//! Wait for nIRQ getting LOW or timeout
unsigned int wait_rfm12(unsigned int);
//! Control FIFO (receiver) of rfm12b
void activate_receiver( void);
//! Control FIFO (receiver) of rfm12b
void Deactivate_receiver( void);
bool CheckDest( char*,char* );
void ExtPack(void); // estrai da stringa
void BuildPack(void); // costruisci stringa
void debug( char * );
void ExtPack(void); // estrai da stringa
void BuildPack(void); // costruisci stringa
void debugRf(unsigned int, unsigned int); //per debug
