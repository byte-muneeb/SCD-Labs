import threading, time

def high():
    for i in range(5):
        time.sleep(0.1)
        print("High priority")

def low():
    for i in range(5):
        time.sleep(0.3)
        print("Low priority")

t1= threading.Thread(target=high)
t2= threading.Thread(target=low)

t1.start()
t2.start()