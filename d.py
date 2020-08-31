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
MyID = []  # definire global dove la voglio usare !!!


def initRadio():
   PeB.spiInit()
   PeB.rfmInit()
   return
def checkRX(timeout):
   global MyID
   strRep=PeB.rfmRX(timeout,*MyID)
   return strRep

def istantRX(device):  #device solo numero device
   pack = ["I",0,0,0,0,0,device]
   PeB.rfmTX(*(pack+MyID))
   strRep = checkRX(True)
   return strRep

def confPic(device,deviceOld): # device tutti i numeri ID e conf, device old solo indirizzo vecchio 
   
   pack = ["C"] + device +[0,deviceOld]   
   PeB.rfmTX(*(pack+MyID))
   strRep = checkRX(True)
   return strRep

def sinkPic(device): # ritorna la differenza di ora 
   data = datetime.now()
   giorno = int(data.strftime("%j"))
   ora = data.hour
   minuti = data.minute
   secondi = data.second   
   pack = ["S", giorno, ora, minuti,secondi,0,device] 
   print(pack)
   PeB.rfmTX(*(pack+MyID))
   strRep = checkRX(True)
   return strRep
def ReqPic(device): # richiesta watt
   pack = ["R", 0, 0, 0, 0, 0,device]
   for i in range(10):
       PeB.rfmTX(*(pack+MyID))
       strRep = checkRX(True)
       if strRep != None:
          break
   return strRep
def ReqPic1(device): # richiesta watt successivi
   pack = ["A", 0, 0, 0, 0, 0,device]
   for i in range(10):
       PeB.rfmTX(*(pack+MyID))
       strRep = checkRX(True)
       if strRep != None:
          break
   return strRep
def ReqPicS(device): # stop invio 1 solo richiesta watt successivi
   pack = ["O", 0, 0, 0, 0, 0,device]
   #for i in range(5):
   PeB.rfmTX(*(pack+MyID))
       #strRep = checkRX(True) 
       #if strRep != None:
       #   break
   return

def DebugPic(device): # richiesta watt successivi
   pack = ["D", 0, 0, 0, 0, 0,device]
   for i in range(10):
       PeB.rfmTX(*(pack+MyID))
       strRep = checkRX(True)
       if strRep != None:
          break
   return strRep
   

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



db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")
cursore = db.cursor()
sql = "SELECT * FROM devices;" 
try:   
   cursore.execute(sql)
   devices = list(cursore.fetchall()) #attenzione è diventata una lista di tuple
   if (devices[0][0] == 'io'):
      MyID= list(devices[0][1:4]) #mi serve lista perchè tuple non le concateno
      
      print(MyID)
except:
   print("Error: unable to fecth data")
db.close()

initRadio()

print(DebugPic(2))
'''
dev1= list(devices[1][1:5])
#confPic(dev1,2)

#print sinkPic(2)
db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")
cursore = db.cursor()
watt = ReqPic(devices[1][1])
if watt != None:
   data= datetime.now()
   giorno = datetime(data.year, 1, 1,watt[2]/60,watt[2]%60) + timedelta(watt[1] - 1)  # vedere cosa succede fine anno , meglio fare un controllo prima di inserire
   if giorno > data:
      giorno = giorno.replace(year= giorno.year -1) #tolgo 1 anno (sono all'inizio dell'anno !!!)
   
   if watt[0] == 'r': # vedere valore di c2 per inserire in database !!!!!!
      for i in range(0,watt[5]):                                                                 
         sql = "insert into %s(giorno, ora, watt) values ('%s','%s', %d )" % (devices[1][0],giorno.strftime('%Y-%m-%d'),giorno.strftime('%H:%M:%S'), watt[3+i])
         cursore.execute(sql)
         giorno = giorno + timedelta(minutes =+5)
      count= 0  # contatore per avere massimo 10 ERRORI prima di uscire
      while True:
         watt = ReqPic1(devices[1][1])
         if watt != None :              # fa la short evaluetion Python????????????????
            if watt[0]== 'a':    
               for i in range(0,watt[5]):                                                                                                             
                  sql = "insert into %s(giorno, ora, watt) values ('%s','%s', %d )" % (devices[1][0],giorno.strftime('%Y-%m-%d'),giorno.strftime('%H:%M:%S'), watt[1+i])
                  cursore.execute(sql)
                  giorno = giorno + timedelta(minutes =+5)
                  count = 0
            elif watt[0] == 'o':               
               count = 11
         count = count + 1    
         if count >=10:
            break
   db.commit()
   if watt[0] =='o':
      if watt[5] > 0:  # e solo watt del giorno, confrontare con campo già inserito e se sup aggiornare
         sql = "SELECT MAX(id_pot), giorno,max, max_time FROM %s;" %(devices[1][0])
         cursore.execute(sql)
         potRec = list(cursore.fetchone())
         print potRec
         print watt
         if watt[3] > potRec[2]:  # non mi interesso del giorno ?                      
            sql = "update %s SET max= %d WHERE id_pot= %d" % (devices[1][0],watt[3],potRec[0])
         cursore.execute(sql)
      ReqPicS(devices[1][1])
   db.commit() 
db.close()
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

'''

