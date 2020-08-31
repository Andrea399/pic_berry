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
db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")

cursore = db.cursor()
    
sql = "SELECT * FROM devices;" 
try:
   # Execute the SQL command
   cursore.execute(sql)
   # Fetch all the rows in a list of lists.
   devices = cursore.fetchall()
   if (devices[0][0] == 'io'):
      MyID= devices[0][1:4]
   #devices = cursore.fetchall()   
   #for row in devices:
   #   device = row[0]
            
   print(MyID)
   #print device
   print(devices)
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
except:
   print("Error: unable to fecth data")

# disconnect from server
db.close()
