import socketserver
from threading import Thread
import time
import smtplib

class MyTCPHandler(socketserver.BaseRequestHandler):
    """
    The RequestHandler class for our server.

    It is instantiated once per connection to the server, and must
    override the handle() method to implement communication to the
    client.
    """

    def handle(self):
        global a
        # self.request is the TCP socket connected to the client
        self.data = self.request.recv(1024).strip()
        print("{} wrote:".format(self.client_address[0]))
        print(self.data)
        a=1
        # just send back the same data, but upper-cased
        self.request.sendall(self.data.upper())





def sendMail():
    sender = 'andrea399.pi@gmail.com'
    receivers = ['a.sant@serielsrl.it']

    message = """From: From Person <from@fromdomain.com>
    To: To Person <to@todomain.com>
    Subject: SMTP e-mail test

    This is a test e-mail message.
    """

    try:
       smtpObj = smtplib.SMTP('127.0.0.1') #localhost')
       smtpObj.sendmail(sender, receivers, message)         
       print("Successfully sent email")
    except SMTPException:
       print("Error: unable to send email")

def serverPHP():
    
    server.serve_forever()
    return

try:
    # PER SOCKET php
    HOST, PORT = "localhost", 9999
    server = socketserver.TCPServer((HOST, PORT), MyTCPHandler)

    if __name__ == "__main__":
        
        a=0
        threadPHP = Thread(target=serverPHP)
        threadPHP.start()
        #server.serve_forever()
        while True:
            print("Ci Sono")
            if a == 1:
                print("Arrivato a ")
                sendMail()
                a = 0
            time.sleep(3)
except KeyboardInterrupt:
      print("keyboard interrupt")
      #GPIO.cleanup()
      server.shutdown()
      #threadPHP.exit()      
      print("Chiuso Server")
            
