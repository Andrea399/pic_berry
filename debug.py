# -*- coding: cp1252 -*-
import MySQLdb

import os 
import random #, time
import socketserver             # per sockey python
import threading #Thread,Event,Lock   #per threadPHP

from datetime import datetime, date, time, timedelta
from time import sleep
from dateutil.relativedelta import relativedelta
from math import floor
from shutil import copyfile  #for copying files

import smtplib                       #per e-mail (vedere se devo installare anche 
from email.mime.text import MIMEText #cancellare mime che fa casini #su linux smtp server o non serve

import PeB
try:
    import RPi.GPIO as GPIO
except:
    print("No root privileges.\nSkipping RPi.GPIO import")
try:
    from Pic_Berry_C import *
except:
    print("File di configurazione mancante")


if __name__ == "__main__":
    #Main() # se sposto main in funzione interna non va thread quindi la lascio qui
    
    try:
        db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")
        cursore = db.cursor()
        sql = "SELECT * FROM devices;" 
        try:   
            cursore.execute(sql)
            devices = list(cursore.fetchall()) #attenzione è diventata una lista di tuple
            if (devices[0][0] == 'io'):
                MyID= list(devices[0][1:4])    #mi serve lista perchè tuple non le concateno
                print(MyID)
        except:
            print("Error unable to fecth data")
        db.close()
        dev1= list(devices[1])
        for i in devices:
            if i[0] != 'io':
                print(i)
        
        EventLock.acquire()
        enEvent = False
        for d in devices:
            if d[9] != None and d[9].find('S') != -1:
                print(d)
                #sincPic(d) # togliere commento per sincronizzare ad ogni avvio
        for d in devices:
            if d[9] != None and d[9].find('C') != -1:
                print(d)
                statoIniziale(d)
                
        EventLock.release()
        enEvent = False
        while True:      
            if not enEvent:
                PeB.rfmEn()              
                GPIO.add_event_detect(15, GPIO.FALLING, callback=leggiReq, bouncetime=1)# attenzione aggiungere solo se non c'è
                enEvent = True           
            a = input(" scegli cosa fare i,s,w,c,d,2(Fotov),3(Scambio),t(test),x :")            
            if (a== 'i'):
                GPIO.remove_event_detect(15) #attenzione a rimuovere solo se c'è
                enEvent = False
                sleep(1)                
                print(istantRX(dev1))            
            elif (a == 's'):                
                GPIO.remove_event_detect(15)
                enEvent = False
                sleep(.5)                
                sincPic(dev1)
            elif (a == 't'):                
                GPIO.remove_event_detect(15)
                enEvent = False
                sleep(.5)
                for i in range(50):
                    print(istantRX(dev1))
                
            elif (a == 'w'):                
                GPIO.remove_event_detect(15)
                enEvent = False
                sleep(.5)
                print(reqData(dev1))
            elif (a == 'c'):
                GPIO.remove_event_detect(15)
                enEvent = False                
                i= eval(input ("dammi il vecchio indirizzo per " +str(dev1)+" :"))
                print(confPic(dev1,i))
            elif (a == 'd'):
                GPIO.remove_event_detect(15)
                enEvent = False
                sleep(.5)
                print(confPicW(dev1))                
            elif (a == '2'):
                GPIO.remove_event_detect(15)
                enEvent = False
                dev1= list(devices[1])
            elif (a == '3'):
                GPIO.remove_event_detect(15)
                enEvent = False
                dev1= list(devices[2])
                print(dev1)
            elif (a == '4'):
                GPIO.remove_event_detect(15)
                enEvent = False
                dev1= list(devices[3])
                print(dev1)
            elif (a == 'x'):
                break
            else:
                GPIO.remove_event_detect(15)
                enEvent = False
        #server.shutdown() # messo per chiudere il server quando esco !!!! togliere in produzione
        GPIO.cleanup()
    except KeyboardInterrupt:
        print("keyboard interrupt")
        #GPIO.cleanup()
        server.shutdown()
        threadPHP.close() # spengo soket PHP         
        GPIO.cleanup()

    
