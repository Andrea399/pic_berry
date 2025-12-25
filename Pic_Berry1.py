#!/usr/bin/env python
# -*- coding: cp1252 -*-
"""
struttura risposte:
0     1  2    3   4  5
c1 , d1, d2, d3, d4, c2

6f = o
52 72 R r
41 61 A a   
"""

import MySQLdb

import os 
import random #, time
import socketserver             # per sockey python
from threading import Thread    #per threadPHP

from datetime import datetime, date, time, timedelta

from dateutil.relativedelta import relativedelta
from math import floor
from shutil import copyfile  #for copying files

import PeB
try:
    import RPi.GPIO as GPIO
except:
    print("No root privileges.\nSkipping RPi.GPIO import")

HOME = "/home/pi"
passMy = "mckacu01"
Fistant ="/var/www/istant.txt"
MyID = []  # inizializzato cosi non da errore su tread definire global dove la voglio usare !!!

class MyTCPHandler(socketserver.BaseRequestHandler):
    """
    The RequestHandler class for our server.

    It is instantiated once per connection to the server, and must
    override the handle() method to implement communication to the
    client.
    """

    def handle(self):
        # self.request is the TCP socket connected to the client
        self.data = self.request.recv(1024).strip()
        print("{} wrote:".format(self.client_address[0]))
        print(self.data)
        # just send back the same data, but upper-cased
        self.request.sendall(self.data.upper())

def serverPHP():
    #try:
    #    server.serve_forever()
    #except KeyboardInterrupt:
    #    server.shutdown()    
    return
'''
def WaitCall():
    #global MyID
    #print MyID
    while True:
        strRep=PeB.rfmRX(False,*MyID)
    #strRep=PeB.rfmRX(False,*MyID)
        print strRep 
    #try:
    #    server.serve_forever()
    #except KeyboardInterrupt:
    #    server.shutdown()    
    return
'''



def initRadio():
    PeB.spiInit()
    PeB.rfmInit()
    return
def checkRX(timeout):
    global MyID
    strRep=PeB.rfmRX(timeout,*MyID)
    return strRep

def istantRX(device):  #device solo numero device
    pack = ["I",0,0,0,0,0,device[1]]
    PeB.rfmTX(*(pack+MyID))
    strRep = checkRX(True)
    return strRep

def confPic(device,deviceOld): # device tutti i numeri ID e conf, device old solo indirizzo vecchio 
   
    pack = ["C"] + device[1:5] +[0,deviceOld]   
    PeB.rfmTX(*(pack+MyID))
    strRep = checkRX(True)
    return strRep

def sincPic(device): # ritorna la differenza di ora 
    data = datetime.now()
    giorno = int(data.strftime("%j"))
    ora = data.hour
    minuti = data.minute
    secondi = data.second   
    pack = ["S", giorno, ora, minuti,secondi,0,device[1]] 
    print(pack)
    PeB.rfmTX(*(pack+MyID))
    strRep = checkRX(True)
    return strRep
def ReqPic(device): # richiesta watt
    pack = ["R", 0, 0, 0, 0, 0,device[1]]
    for i in range(10):
        PeB.rfmTX(*(pack+MyID))
        strRep = checkRX(True)
        if strRep != None:
            break
    return strRep
def ReqPic1(device): # richiesta watt successivi
    pack = ["A", 0, 0, 0, 0, 0,device[1]]
    for i in range(10):
        PeB.rfmTX(*(pack+MyID))
        strRep = checkRX(True)
        if strRep != None:
           break
    return strRep
def ReqPicS(device): # stop invio 1 solo richiesta watt successivi
    pack = ["O", 0, 0, 0, 0, 0,device[1]]
    #for i in range(5):
    PeB.rfmTX(*(pack+MyID))
        #strRep = checkRX(True) 
        #if strRep != None:
        #   break
    return 
def reqData(dev):
    esito = False 
    db = MySQLdb.connect(host="localhost",user=dbUser,passwd=passMy, db="pic_berry")
    cursore = db.cursor()
    watt = ReqPic(dev)
    wacount = 0
    if watt != None:
        data= datetime.now()
        giorno = datetime(data.year, 1, 1,watt[2]/60,watt[2]%60) + timedelta(watt[1] - 1)  # vedere cosa succede fine anno , meglio fare un controllo prima di inserire
        if giorno > data:
            giorno = giorno.replace(year= giorno.year -1) #tolgo 1 anno (sono all'inizio dell'anno !!!)
      
        if watt[0] == 'r': # vedere valore di c2 per inserire in database !!!!!!
            for i in range(0,wacount+watt[5]):                                                                 
                sql = "insert into %s(giorno, ora, watt) values ('%s','%s', %d )" % (dev[0],giorno.strftime('%Y-%m-%d'),giorno.strftime('%H:%M:%S'), watt[3+i])
                cursore.execute(sql)
                giorno = giorno + timedelta(minutes =+5)
            wacount = wacount+watt[5]
            count= 0  # contatore per avere massimo 10 ERRORI prima di uscire
            while True:
                watt = ReqPic1(dev)
                if watt != None :              # fa la short evaluetion Python????????????????
                    if (watt[0]== 'a' and watt[5]>wacount):    
                        for i in range(0,watt[5]-wacount):                                                                                                             
                            sql = "insert into %s(giorno, ora, watt) values ('%s','%s', %d )" % (dev[0],giorno.strftime('%Y-%m-%d'),giorno.strftime('%H:%M:%S'), watt[1+i])
                            cursore.execute(sql)
                            giorno = giorno + timedelta(minutes =+5)
                        wacount = watt[5]  #incremento per controllare che non sia lo stesso invio
                        count = 0
                    elif watt[0] == 'o':               
                        count = 11         
                count = count + 1
                if count >=10:
                    break
        db.commit()
        if watt[0] =='o':
            if watt[5] > 0:  # e solo watt del giorno, confrontare con campo già inserito e se sup aggiornare
                sql = "SELECT MAX(id_pot), giorno,max, max_time FROM %s;" %(dev[0])
                cursore.execute(sql)
                potRec = list(cursore.fetchone())         
                if watt[3] > potRec[2]:  # non mi interesso del giorno ?                      
                    sql = "update %s SET max= %d WHERE id_pot= %d" % (dev[0],watt[3],potRec[0])
                    cursore.execute(sql)
            ReqPicS(dev)
        db.commit() 
    db.close()
    return esito

   









   

'''   
   data = datetime.now()
   giorno = int(data.strftime("%j"))
   ora = data.hour
   minuti = fotovoltaico(7)AMEMRDRIV.mnt                        da buttare !!!
   secondi = data.second   
   pack = ["R", giorno, ora, minuti,secondi," ",device] 
   print pack
   PeB.rfmTX(*(pack+MyID))
   strRep = checkRX(True)
   return strRep
'''
if __name__ == "__main__":
    try:
        '''# PER SOCKET php
        HOST, PORT = "localhost", 9999
        server = SocketServer.TCPServer((HOST, PORT), MyTCPHandler)
        
        threadPHP = Thread(target=serverPHP)
        threadPHP.start()        
        '''
        db = MySQLdb.connect(host="localhost",user=dbUser,passwd=passMy, db="pic_berry")
        cursore = db.cursor()
        sql = "SELECT * FROM devices;" 
        try:   
            cursore.execute(sql)
            devices = list(cursore.fetchall()) #attenzione è diventata una lista di tuple
            if (devices[0][0] == 'io'):
                MyID= list(devices[0][1:4]) #mi serve lista perchè tuple non le concateno
                print(MyID)
        except:
            print("Error unable to fecth data")
        db.close()
        initRadio()

        #print istantRX(2)
        #dev1= list(devices[1][1:5])
        dev1= list(devices[1])

        #threadWaitCall = Thread(target=WaitCall)
        #threadWaitCall.start()

        #confPic(dev1,2)

        #print sincPic(2)
        #print reqData(dev1)
      
        
        print(sincPic(dev1))
        while True:
           st = checkRX(True)
           if st != None:
                pack = ["B", 0, 0, 0, 0, 0,dev1[1]] #sistemare non mettere dev1[1] ma chi ha inviato richiesta
                for i in range(5):                   #invio una scarica senza attendere risposte 
                    PeB.rfmTX(*(pack+MyID)) 
                


                
        while True:
            #strRep = checkRX(True)
            #print strRep
            #a = 'D'
            a = input(" scegli cosa fare i,s,w,c,x :")            
            if (a== 'i'):
                print(istantRX(dev1))
            elif (a == 's'):
                print(sincPic(dev1))
            elif (a == 'w'):
                print(reqData(dev1))
            elif (a == 'x'):
                break

    except KeyboardInterrupt:
        print("keyboard interrupt")
        #GPIO.cleanup()
        threadPHP.close() # spengo soket PHP         

        #PeB.spiInit()
        #PeB.rfmInit()
        #rep = PeB.say_hello("Ciao Mondo !!!!")
        #print rep
        #
        #MyID = [1,7,8]


        #pack1 = ["S",356,7,8,8," ",2,1,7,8,]
        #pack1 = ["I",356,7,8,8," ",2,]
        #pack = pack1+MyID
        #print pack




        #string= strarray[0]+chr(56)+chr(57)+chr(57)+chr(58)
        #string= strarray[0]+chr(56)+chr(57)+chr(57)+chr(58)
        #PeB.rfmTX("S",356,7,8,8," ",1,2,7,8)
        #PeB.rfmTX(*(pack1+MyID))
        #print checkRadio(True)
        # strRep=PeB.rfmRX(1,*MyID)
        #print type(strRep)
        #print strRep[0]
        #print strRep
        #print "lista %s" % strRep
        #for i in range(len(strarray)):
        #print strarray[i]



