#!/usr/bin/env python
# -*- coding: cp1252 -*-
"""
   Salvataggio Archivi per pic_berry
   converto tabelle da photoberry a Pic_berry
   potenza -> fotov
   fotov_gg meglio se lo ricalcolo con dati ineressanti per me.
   mensile -> fotov_mm
   
"""
import MySQLdb
import os 
import random, time
from datetime import datetime
from dateutil.relativedelta import relativedelta
from math import floor
from shutil import copyfile  #for copying files
'''
try:
   import RPi.GPIO as GPIO
except:
   print "No root privileges.\nSkipping RPi.GPIO import"
'''
HOME = "/home/pi"
passMy = "mckacu01"
passMy = ""
db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")
cursore = db.cursor()

def update(dev):
   dev_gg = dev+"_gg"
   
   db = MySQLdb.connect(host="localhost", user="root", passwd= passMy, db="pic_berry")
   cursore = db.cursor()
   MySql= "SELECT MAX(giorno) FROM %s;" %(dev_gg)
   cursore.execute(MySql)
   risp = cursore.fetchone()
   if risp[0] == None:
      MySql= "SELECT MIN(giorno) FROM %s;" % (dev)
      cursore.execute(MySql)
      risp = cursore.fetchone()
      giornoReg = risp[0]
   else:
      giornoReg = risp[0]+ relativedelta(days=1)

   oggi = datetime.now()

   while (giornoReg < oggi.date()):
      MySql= "SELECT SUM(watt) FROM %s WHERE giorno='%s';" %(dev,giornoReg)
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp[0] == None:
         watt= 0
      else:
         watt = risp[0]     
      MySql= "SELECT maxi FROM %s WHERE maxi =(SELECT MAX( maxi )FROM %s WHERE giorno = '%s') AND giorno = '%s';" % (dev,dev, giornoReg,giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp == None:
         massimo = 0
      else:
         massimo = risp[0]
      MySql= "SELECT ora, watt FROM %s WHERE watt=(SELECT MAX( watt )FROM %s WHERE giorno = '%s') AND giorno = '%s';" % (dev, dev, giornoReg,giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp == None:   ## perche senza [0] ??
         ora_massimo5 ='00:00:00'
         watt5M = 0
      else:
         ora_massimo5 = risp[0]
         watt5M = risp[1]
      MySql= "SELECT MIN( ora )FROM %s WHERE giorno = '%s'" % (dev,giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp[0] == None:
         inizio ='00:00:00'
      else:
         inizio = risp[0]        
      MySql= "SELECT MAX( ora )FROM %s WHERE giorno = '%s'" % (dev,giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp[0] == None:
         fine ='00:00:00'
      else:
         fine = risp[0]          
      MySql= "INSERT INTO %s (giorno, watt, maxi, max5, max5_time, inizio, fine ) values ('%s', %d, %d, %d, '%s', '%s', '%s')" %(dev_gg, giornoReg, watt, massimo, watt5M, ora_massimo5, inizio, fine)
      print(MySql)
      cursore.execute(MySql)
      giornoReg = giornoReg+ relativedelta(days=1)   

   db.commit()
   db.close()
   return

def update_m(dev):
   #dev = "fotov"  #rimuovere questa riga !!!!!!!!!!!!!
   dev_gg = dev+"_gg"
   dev_mm = dev+"_mm"
   db = MySQLdb.connect(host="localhost", user="root", passwd= passMy, db="pic_berry")
   cursore = db.cursor()
   MySql = "SELECT giorno FROM %s WHERE id_mm =(SELECT MAX(id_mm) FROM %s);" %(dev_mm,dev_mm)

   cursore.execute(MySql)
   risp = cursore.fetchone()   
   if risp == None: #[0] tolto da risp
      MySql= "SELECT giorno FROM %s WHERE id_gio = (SELECT MIN(id_gio) FROM %s);" %(dev_gg,dev_gg)
      cursore.execute(MySql)
      risp = cursore.fetchone()
      giornoReg = risp[0]
      giornoReg = giornoReg.replace(day =1)
   else:
      giornoReg = risp[0]+ relativedelta(days=1)
   oggi = datetime.now()
   giornoLast = giornoReg + relativedelta(months=1)
   #print giornoReg, giornoLast
   while (giornoLast < oggi.date()):
      MySql= "SELECT SUM(watt) FROM %s WHERE giorno>='%s' and giorno < '%s';" %(dev_gg,giornoReg,giornoLast)
      cursore.execute(MySql)
      risp = cursore.fetchone() #sono qui !!!
      watt = risp[0]
      if watt == None:
         watt=0
      MySql= "SELECT giorno, watt FROM %s WHERE watt=(SELECT MAX( watt )FROM %s WHERE giorno>='%s' AND giorno < '%s') AND (giorno>='%s' AND giorno < '%s');" % (dev_gg,dev_gg,giornoReg,giornoLast,giornoReg,giornoLast) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp == None:
         max_gg = 0;
         max_gg_D= datetime(giornoReg.year,giornoReg.month,giornoReg.day);
      else:
         max_gg_D = risp[0]
         max_gg =risp[1]
      MySql= "SELECT max5, giorno FROM %s WHERE max5=(SELECT MAX( max5 )FROM %s WHERE giorno>='%s' and giorno < '%s') AND (giorno>='%s' AND giorno < '%s');" % (dev_gg,dev_gg,giornoReg,giornoLast,giornoReg,giornoLast) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp == None:
         max5 = 0;
         max5_D= datetime(giornoReg.year,giornoReg.month,giornoReg.day);
      else:
         max5 = risp[0]
         max5_D =risp[1]
      MySql= "SELECT maxi, giorno FROM %s WHERE maxi=(SELECT MAX( maxi )FROM %s WHERE giorno>='%s' and giorno < '%s') AND (giorno>='%s' AND giorno < '%s') ;" % (dev_gg,dev_gg,giornoReg,giornoLast,giornoReg,giornoLast) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      if risp == None:
         massimo = 0;
         max_D= datetime(giornoReg.year,giornoReg.month,giornoReg.day);
      else:
         massimo = risp[0]
         max_D =risp[1]
      MySql = "SELECT totale FROM %s WHERE id_mm =(SELECT MAX(id_mm) FROM %s);" %(dev_mm,dev_mm)
      cursore.execute(MySql)
      risp = cursore.fetchone()   
      if risp == None:
         totPrec = 0
      else:
         totPrec = risp[0]
      tot = totPrec + watt 
      

      dayToReg = str(giornoLast - relativedelta(days=1))
      MySql= "INSERT INTO %s (giorno, watt, prod_max_data, prod_max, watt_max_data, watt_max, watt_max5_data, watt_max5, totale ) values ('%s', %d, '%s', %d, '%s', %d, '%s', %d, %d)" %(dev_mm, dayToReg, watt, max_gg_D, max_gg, max_D, massimo, max5_D, max5, tot)
      print(MySql)
      cursore.execute(MySql)
      giornoLast = giornoLast + relativedelta(months=1)
      giornoReg = giornoReg+ relativedelta(months=1)   

   db.commit()
   db.close()
   return

update("fotov") #gia fatto  (fare questo il giorno che ho tutti i dati fino al giorno corrente)
update_m("fotov")
