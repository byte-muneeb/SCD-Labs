import threading

def show():
    for i in range(5):
        print("Hello from",threading.current_thread().name)

a= threading.Thread(target=show, name="A")
b= threading.Thread(target=show, name="B")

a.start()
b.start()