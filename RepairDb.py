# -*- coding: cp1252 -*-

from Pic_Berry_C import *
inizio = eval(input("Da dove inizio: "))
inizio = eval(input("fino a : "))
db = MySQLdb.connect(host="localhost",user="root",passwd=passMy, db="pic_berry")
cursore = db.cursor()


if watt != None:
    data= datetime.now()
    if watt[0] == 'r' and watt[5]< 3: # vedere valore di c2 per inserire in database !!!!!!
        try:
            giorno = datetime(data.year, 1, 1,watt[2]/60,watt[2]%60) + timedelta(watt[1] - 1)  # vedere cosa succede fine anno , meglio fare un controllo prima di inserire
            print(giorno)
        except ValueError:
            trace("ricevuto data errata",str(dev[0]))               
            db.close()
            return esito        
        if giorno > data:
            giorno = giorno.replace(year= giorno.year -1) #tolgo 1 anno (sono all'inizio dell'anno !!!)
        for i in range(0,wacount+watt[5]):                                                                 
            sql = "insert into %s(giorno, ora, watt) values ('%s','%s', %d );" % (dev[0],giorno.strftime('%Y-%m-%d'),giorno.strftime('%H:%M:%S'), watt[3+i])
            cursore.execute(sql)
            giorno = giorno + timedelta(minutes =+5)
        wacount = wacount+watt[5]
        count= 0  # contatore per avere massimo 10 ERRORI prima di uscire
        while True:
            watt = ReqPic1(dev,wacount)
            if watt != None :              # fa la short evaluetion Python si !!
                if (watt[0]== 'a' and wacount<watt[5]<(wacount+5)):    
                    for i in range(0,watt[5]-wacount):
                        sql = "insert into %s(giorno, ora, watt) values ('%s','%s', %d );" % (dev[0],giorno.strftime('%Y-%m-%d'),giorno.strftime('%H:%M:%S'), watt[1+i])
                        #print sql
                        cursore.execute(sql)
                        giorno = giorno + timedelta(minutes =+5)                            
                    wacount = watt[5]  #incremento per controllare che non sia lo stesso invio
                       
                    count = 0
                elif watt[0] == 'o':               
                    count = 11         
            count = count + 1
            if count >=10:
                break
        if count == 10: # ha sbagliato dieci volte consecutive, cancello entries fatte
                sql = "SELECT MAX(id_pot) FROM %s;" % (dev[0])
                cursore.execute(sql)
                lastEntry = cursore.fetchone()
                toDel = lastEntry[0]-wacount
                #print toDel
                sql = "DELETE FROM %s WHERE id_pot > %d;" % (dev[0], toDel)
                cursore.execute(sql)
            
    db.commit()
    if watt != None and watt[0] =='o':
        if watt[5] > 0:  # e solo watt del giorno, confrontare con campo già inserito e se sup aggiornare
            sql = "SELECT id_pot, maxi FROM %s WHERE id_pot = (SELECT MAX(id_pot) FROM %s);" % (dev[0],dev[0]) 
            #sql = "SELECT MAX(id_pot), giorno, maxi FROM %s;" % (dev[0])
            cursore.execute(sql)
            potRec = list(cursore.fetchone())
            if watt[3] > potRec[1]:  # non mi interesso del giorno ?                      
                sql = "update %s SET maxi= %d WHERE id_pot= %d ;" % (dev[0],watt[3],potRec[0])
                cursore.execute(sql)
        ReqPicS(dev)
        
        esito = True 
    db.commit() 
db.close()
return esito
