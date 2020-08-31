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

try:
   import RPi.GPIO as GPIO
except:
   print("No root privileges.\nSkipping RPi.GPIO import")
try:
    from Pic_Berry_C import *
except:
    print("File di configurazione mancante")

db = MySQLdb.connect(host="localhost",user="root",passwd=passMy)
cursore = db.cursor()
cursore.execute('CREATE DATABASE IF NOT EXISTS pic_berry')
cursore.execute('USE pic_berry')


sql = "INSERT INTO devices(device,adr,net,pwd,config,config1,config2) values ('dev1', %d, %d, %d, %d, %d, %d)" % (4, net, pwd, 2,0,0) #2 è fotov, 2 è cripta messaggi
cursore.execute(sql)            

db.commit()
db.close()
print("Configurazione archivi terminata")
