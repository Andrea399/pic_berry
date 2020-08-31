#!/usr/bin/env python
# -*- coding: cp1252 -*-
"""
   Conversione Archivi per pic_berry
   convertotabelle da photoberry a Pic_berry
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
passMy = "myseriel7"
#passMy = ""
db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")
cursore = db.cursor()
dbOld = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db='fotov')
curOld = dbOld.cursor()

def updateold():
   db = MySQLdb.connect(host="localhost", user="root", passwd= passMy, db="pic_berry")
   cursore = db.cursor()
   MySql= "SELECT MAX(giorno) FROM fotov_gg;"
   cursore.execute(MySql)
   risp = cursore.fetchone()
   
   if risp[0] == None:
      MySql= "SELECT MIN(giorno) FROM fotov;"
      cursore.execute(MySql)
      risp = cursore.fetchone()
      giornoReg = risp[0]
   else:
      giornoReg = risp[0]+ relativedelta(days=1)
   
   oggi = datetime.now()

   while (giornoReg < oggi.date()):
      MySql= "SELECT SUM(watt) FROM fotov WHERE giorno='%s';" %(giornoReg)
      cursore.execute(MySql)
      risp = cursore.fetchone()
      watt = risp[0]
      if watt == None:
         watt=0
      MySql= "SELECT MAX( max )FROM fotov WHERE max=(SELECT MAX( max )FROM fotov WHERE giorno = '%s');" % (giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      massimo = risp[0]     
      if massimo == None:
         massimo =0
      

      MySql= "SELECT ora, MAX( watt )FROM fotov WHERE watt=(SELECT MAX( watt )FROM fotov WHERE giorno = '%s');" % (giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      ora_massimo5 = risp[0]
      massimo5 = risp[1]
      if massimo5 == None:
         massimo5 =0
      if ora_massimo5 == None:
         ora_massimo5 ='00:00:00'
         
    
      MySql= "SELECT MIN( ora )FROM fotov WHERE giorno = '%s'" % (giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      inizio = risp[0]
      if inizio == None:
         inizio ='00:00:00'
      MySql= "SELECT MAX( ora )FROM fotov WHERE giorno = '%s'" % (giornoReg) 
      cursore.execute(MySql)
      risp = cursore.fetchone()
      fine = risp[0]
      if fine == None:
         fine ='00:00:00'    
      #MySql= "INSERT INTO fotov_gg(giorno, watt, max, max5_time, max5, inizio, fine ) values ('%s', %d, %d, '%s', %d, '%s', '%s')" % (giornoReg, watt, massimo, ora_massimo5, massimo5, inizio, fine)
      MySql= "INSERT INTO fotov_gg(giorno, watt, max, max5_time, max5,inizio, fine ) values ('%s', %d, %d, '%s', %d, '%s', '%s')" % (giornoReg, watt, massimo,  ora_massimo5, massimo5, inizio, fine)
      print(MySql)
      cursore.execute(MySql)
      giornoReg = giornoReg+ relativedelta(days=1)
   db.commit()
   db.close()
   return







def convert():
   sqlR= "SELECT * from potenza;"
   curOld.execute(sqlR)
   rowOld =curOld.fetchone()
   while rowOld !=None:
      print (rowOld)
      
      sql = "insert into fotov (giorno, ora, watt, maxi) values ('%s','%s', %d, %d );" % (rowOld[1], rowOld[2],rowOld[3],rowOld[4])
      cursore.execute(sql)
      rowOld =curOld.fetchone()
   return

def convert_mm():
   sqlR= "SELECT * from mensile;"
   curOld.execute(sqlR)
   rowOld =curOld.fetchone()
   while rowOld != None:
      print (rowOld)
      giorno = datetime(rowOld[0],(rowOld[1]),1,0,0)+ relativedelta( months=1 ) - relativedelta(days=1)
      print(giorno)
      sql = "insert into fotov_mm(giorno,watt,totale) values ('%s',%d, %d );" % (giorno.strftime('%Y-%m-%d'),rowOld[2],rowOld[7]*1000)
      cursore.execute(sql)
      rowOld =curOld.fetchone()
   return

convert()    #converte da potenza a fotov 
convert_mm()  # converte il mensile a mm
#updateold()   #update dei campi da fotov a gg forse devo fare l'altro update

db.commit()

db.close()
dbOld.close()
