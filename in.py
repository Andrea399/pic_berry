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

db = MySQLdb.connect(host="localhost",user=dbUser,passwd=passMy)
cursore = db.cursor()

cursore.execute('USE pic_berry')


cursore.execute(sql)
sql = '''CREATE TABLE IF NOT EXISTS `scambio_gg` (
  `id_gio` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `giorno` date DEFAULT NULL,
  `watt` int(7) DEFAULT NULL,
  `max5` int(7) DEFAULT NULL,
  `max5_time` time DEFAULT NULL,  
  `maxi` int(7) DEFAULT NULL,  
  `inizio` time DEFAULT NULL,
  `fine` time DEFAULT NULL,
  PRIMARY KEY (`id_gio`)
)'''

cursore.execute(sql)
sql = '''CREATE TABLE IF NOT EXISTS `scambio_mm` (
  `id_mm` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `giorno` date DEFAULT NULL,
  `watt` int(7) DEFAULT NULL,
  `prod_max_data` date DEFAULT NULL,
  `prod_max` int(7) DEFAULT NULL,  
  `watt_max5_data` date DEFAULT NULL,
  `watt_max5` int(7) DEFAULT NULL,
  `watt_max_data` date DEFAULT NULL,
  `watt_max` int(7) DEFAULT NULL,
  `totale` bigint(20) unsigned DEFAULT NULL,
  PRIMARY KEY (`id_mm`)
)'''
cursore.execute(sql)
sql = '''CREATE TABLE IF NOT EXISTS `scambio_ii` (
  `id_ist` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `giorno` date DEFAULT NULL,
  `ora` time DEFAULT NULL,
  `watt` int(7) DEFAULT NULL,
  `watt_max` int(7) DEFAULT NULL,
  `wattProd` int(6) DEFAULT NULL,
  `wattCons` int(6) DEFAULT NULL,
  PRIMARY KEY (`id_ist`)
)'''

cursore.execute(sql)
db.commit()
db.close()
print("Configurazione archivi terminata")
