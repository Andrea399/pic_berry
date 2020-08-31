#!/usr/bin/env python
"""
   Backups every week Potenza,Giornaliero (run at tuesday 23:00)
   CARTELLA: PhotoBerry/backup
   if "lastBackupDate" file exists:
      read date
      backup from then on
   else: 
      first run
   write "lastBackupDate"
   tar
   send via email
      
      
      
/* -n -t -w per condizioni*/

"""

from os import chdir
import subprocess
from datetime import date,timedelta

ip = "localhost"
username = "pi"
passwd = "raspberry"
mail = "axelbernardinis@gmail.com"

chdir("/home/pi/PhotoBerry/backup")
try:
   fp = open("lastBackupDate","r")
   dateString = fp.readline()
   fp.close()
   startingDate = date(int(dateString[0:4]),int(dateString[5:7]),int(dateString[8:10])) + timedelta(days=1) # prendo il giorno successivo perchè il giorno "lastbackupdate" l'ho già backed up
   endingDate = date.today()
   condition = "DATE(giorno) BETWEEN '"+startingDate.isoformat()+"' AND '"+endingDate.isoformat()+"'"
   subprocess.call('''mysqldump --single-transaction -h '''+ip+''' -u '''+username+''' -p'''+passwd+''' -n -t -w"'''+condition+'''" fotov giornaliero > giornalieroBackup.sql''',shell=True)
   print("finito giornaliero")
   subprocess.call('''mysqldump --single-transaction -h '''+ip+''' -u '''+username+''' -p'''+passwd+''' -n -t -w"'''+condition+'''" fotov potenza > potenzaBackup.sql''',shell=True)
   print("finito potenza")
   
except IOError:
   print("First run")
   subprocess.call("mysqldump --single-transaction -h "+ip+" -u "+username+" -p"+passwd+" fotov giornaliero > giornalieroBackup.sql",shell=True)
   print("finito giornaliero")
   subprocess.call("mysqldump --single-transaction -h "+ip+" -u "+username+" -p"+passwd+" fotov potenza > potenzaBackup.sql",shell=True)
   print("finito potenza")

fp = open("lastBackupDate","w")
fp.write(date.today().isoformat())
fp.close()
subprocess.call("tar -zc giornalieroBackup.sql potenzaBackup.sql -f backupPhotoBerry_"+date.today().isoformat()+".tar.gz",shell=True)
subprocess.call("rm giornalieroBackup.sql potenzaBackup.sql",shell=True)
subprocess.call("mpack -s 'Fotovoltaico Backup tarball' backupPhotoBerry_"+date.today().isoformat()+".tar.gz "+mail, shell=True)
