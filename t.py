#!/usr/bin/env python
# -*- coding: cp1252 -*-
import MySQLdb
import os 
import random, time
import PeB
from datetime import datetime
from dateutil.relativedelta import relativedelta
from math import floor
from shutil import copyfile  #for copying files
   
try:
   import RPi.GPIO as GPIO
except:
   print("No root privileges.\nSkipping RPi.GPIO import")

HOME = "/home/pi"
passMy = "mckacu01"
'''db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")

cursore = db.cursor()
    
sql = "SELECT * FROM devices;" 
try:
   # Execute the SQL command
   cursore.execute(sql)
   # Fetch all the rows in a list of lists.
   devices = cursore.fetchall()
   for row in devices:
      device = row[0]
      if (device == 'io'):
         MyID = row[1:4]         
   print MyID
'''
#day_of_year = datetime.now().timetuple().tm_yday
#print day_of_year
#time.strftime(fmt, d.timetuple())


ora= datetime.now()
tt = d.timetuple()
giorno = date.strftime(ora.date,"%j") # questo è ok
date = ora.date()
time = ora.time()
day = ora.day()

print(giorno)

giorno = time.strftime("%j")
print(type(giorno))
print(giorno)
print(ora)
print(date)
print(time)
'''
       ID = row[1]
       net = row[2]
       pwd = row[3]
       print device
       print row
    print type(device)
    print type(row)
    print type(devices)
    print devices[[1],[2]] 
    print MyID
    print "%s, %d, %d, %d,)" ( device, ID, net, pwd) 
         if (rec[0] == 'io'):
          MyID = rec[1:4]
          

          print rec[0]
          print rec[1]
          print rec[2]
          print MyID
          
   record = cursore.fetchone()
       if (record[0] == 'io'):
       MyID[0] = record[1]
       MyID[1] = record[2]
       MyID[2] = record[3]
    print record'''
    #print MyID
    # Now print fetched result
    #print "MyID1=%d,lname=%d,age=%d," % (MyID[0],MyID[1],MyID[2])
'''
except:
   print "Error: unable to fecth data"

# disconnect from server
db.close()
'''
