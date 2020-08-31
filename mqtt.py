import paho.mqtt.client as mqtt
from time import sleep
# The callback for when the client receives a CONNACK response from the server.
def on_connect(client, userdata, flags, rc):
    print(("Connected with result code "+str(rc)))

    # Subscribing in on_connect() means that if we lose the connection and
    # reconnect then subscriptions will be renewed.
    #client.subscribe("$SYS/#")
    #client.subscribe("#")
    mqttclient.subscribe("pic_berry/fotov")
    mqttclient.subscribe("pic_berry/scambio")
    mqttclient.subscribe("pic_berry/presa1")
# The callback for when a PUBLISH message is received from the server.
def on_message(client, userdata, msg):
    print((msg.topic+" "+str(msg.payload)))

mqttclient = mqtt.Client()    
mqttclient.username_pw_set("mqttuser", "serielmqtt")


mqttclient.on_connect = on_connect
mqttclient.on_message = on_message

#client.connect_async("192.168.1.107", 1883, 60)
mqttclient.connect("192.168.1.107", 1883, 60)

# Blocking call that processes network traffic, dispatches callbacks and
# handles reconnecting.
# Other loop*() functions are available that give a threaded interface and a
# manual interface.
mqttclient.loop_start()

while True:
    print("non ho ricevuto ancora niente")
    a = mqttclient.publish("pic_berry/presa1/on/set", payload= "true", qos=0, retain=False)
    
    sleep (5)
    a = mqttclient.publish("pic_berry/presa1/on/set", payload= "false", qos=0, retain=False)
   
    
