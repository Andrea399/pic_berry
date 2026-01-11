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
import SocketServer             # per sockey python
import threading # import Thread    #per threadPHP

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
    print "No root privileges.\nSkipping RPi.GPIO import"
try:
    from Pic_Berry_C import *
except:
    print "File di configurazione mancante"

if __name__ == "__main__":

    db = MySQLdb.connect(host="localhost",user=dbUser,passwd=passMy, db="pic_berry")
        cursore = db.cursor()
        sql = "SELECT * FROM devices;" 
        try:   
            cursore.execute(sql)
            devices = list(cursore.fetchall()) #attenzione è diventata una lista di tuple
            if (devices[0][0] == 'io'):
                MyID= list(devices[0][1:4]) #mi serve lista perchè tuple non le concateno
                print MyID
        except:
            print "Error unable to fecth data"
        db.close()
        initRadio()

        #print istantRX(2)
        #dev1= list(devices[1][1:5])
        dev1= list(devices[1])
        
        #threadWaitCall = Thread(target=WaitCall)
        #threadWaitCall.start()

        #confPic(dev1,2)
            
        #print sincPic(2)
        #print reqData(dev1)
        for i in devices:
            if i[0] != 'io':
                print i

    
