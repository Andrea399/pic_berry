#!/usr/bin/env python
# -*- coding: cp1252 -*-
"""
   Legge la lucetta del contatore dei fotovoltaici e crea un database
   VERSION : 2.6 (RPi.GPIO v0.5.3 required)
      -cambiato setup
      -sistemato istantaneo
"""

import MySQLdb

import os 
import random, time
from datetime import datetime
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

def istantRX(device):
   pack = ["I",0,0,0,0," ",device]
   PeB.rfmTX(*(pack+MyID))
   strRep = checkRX(True)
   return strRep
def istantRX(device):
   pack = ["I",0,0,0,0," ",device]
   PeB.rfmTX(*(pack+MyID))
   strRep = checkRX(True)
   return strRep

db = MySQLdb.connect(host="localhost",user=dbUser,passwd=passMy, db="pic_berry")
cursore = db.cursor()
sql = "SELECT * FROM devices;" 
try:   
   cursore.execute(sql)
   devices = list(cursore.fetchall()) #attenzione è diventata una lista di tuple
   if (devices[0][0] == 'io'):
      print(type(devices))
      print(type(devices))
      print(type(devices))
      print(type(devices))
      print(type(devices[2]))
      MyID= list(devices[0][1:4]) #mi serve lista perchè tuple non le concateno
      
      print(MyID)
except:
   print("Error: unable to fecth data")
db.close()




    

#PeB.spiInit()
#PeB.rfmInit()
#rep = PeB.say_hello("Ciao Mondo !!!!")
#print rep
#
#MyID = [1,7,8]

#pack1 = ["S",356,7,8,8," ",2,1,7,8,]
pack1 = ["I",356,7,8,8," ",2,]
pack = pack1+MyID
print(pack)

initRadio()

print(istantRX(2))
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



