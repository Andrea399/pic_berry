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
import paho.mqtt.client as mqtt
from functools import reduce
try:
    import RPi.GPIO as GPIO
except:
    print("No root privileges.\nSkipping RPi.GPIO import")
try:
    from Pic_Berry_C import *
except:
    print("File di configurazione mancante")

GPIO.setmode(GPIO.BOARD)
GPIO.setup(15, GPIO.IN) # ingresso interrupt rfm12b

GPIOLock= threading.Lock()
logLock= threading.Lock()
EventLock= threading.Lock() 
PeB.spiInit()

numeri =0
  

# Define event callbacks

def on_connect(client, userdata, rc):
    if rc == 0:
         print("Connected successfully.")
    else:
         print(("Connection failed. rc= "+str(rc)))

def on_publish(client, userdata, mid):
    print(("Message "+str(mid)+" published."))

def on_subscribe(client, userdata, mid, granted_qos):
    print(("Subscribe with mid "+str(mid)+" received."))

def on_message(client, userdata, msg):
    print(("Message received on topic "+msg.topic+" with QoS "+str(msg.qos)+" and payload "+msg.payload))

mqttuser= "mqttuser"
mqttpassword = "serielmqtt"
mqttclient = mqtt.Client()

# Assign event callbacks
mqttclient.on_connect = on_connect
mqttclient.on_publish = on_publish
mqttclient.on_subscribe = on_subscribe
mqttclient.on_message = on_message

# Connect
mqttclient.username_pw_set(mqttuser, mqttpassword)
mqttclient.connect("osmc", 1883, keepalive=60, bind_address="")

# Start subscription
mqttclient.subscribe("device/term/light")

# Publish a message
mqttclient.publish("device/term", "Hello World Message!")

# Loop; exit on error
rc = 0
#while rc == 0:
rc = mqttclient.loop_start()
print(("rc: " + str(rc)))

#convert string to hex
def toHex(s):
    lst = []
    for ch in s:
        hv = hex(ord(ch)).replace('0x', '')
        if len(hv) == 1:
            hv = '0'+hv
        lst.append(hv)
    
    return reduce(lambda x,y:x+y, lst)
def leggiReq(bit):
    """  Qui leggo le richieste dai dispositivi
    """
    global numeri           
    print('Arrivato interrupt', numeri)
    numeri= numeri+1
    return


PeB.spiInit()


while True:      
    print("PASSATO QUI")
    
    a = input(" scegli cosa fare t,i,l,c, e, r :")            
    print(" E QUI")
    if (a== 't'):
        #GPIO.remove_event_detect(15) #attenzione a rimuovere solo se c'è
        #enEvent = False
        #sleep(1)
        strRep=PeB.rfmTi() 
        print(strRep, bin(strRep))
    elif (a== 'i'):
        #GPIO.remove_event_detect(15) #attenzione a rimuovere solo se c'è
        #enEvent = False
        #sleep(1)
        strRep=PeB.rfmWr(0x0000)
        print(strRep, bin(strRep))
    elif (a== 'l'):
        #GPIO.remove_event_detect(15) #attenzione a rimuovere solo se c'è
        #enEvent = False
        #sleep(1)
        strRep=PeB.rfmWr(0xB000)
        print(strRep, bin(strRep))
    elif (a == 'c'):
        b = eval(input(" dammi il comando in esadecimale 0x.... :")) 
        #GPIO.remove_event_detect(15) #attenzione a rimuovere solo se c'è
        #enEvent = False
        
        strRep=PeB.rfmWr(b)
        #sleep(1)                
        print(strRep, bin(strRep))
    elif (a == 'e'):
        GPIO.add_event_detect(15, GPIO.FALLING, callback=leggiReq, bouncetime=1)# 2016
    elif (a == 'r'):
        #GPIO.remove_event_detect(15)
        PeB.rfmInit()
    elif (a == 'x'):
        break
    else:
        
        #GPIO.remove_event_detect(15)
        enEvent = False
