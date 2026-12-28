import threading

def reader():
    print("Reader Thread Started")
    with open("data.txt", "r") as file:
        for i, line in enumerate(file, start=1):
            print(f"Reader - Line {i}: {line.strip()}")

def writer():
    print("Writer Thread Started")
    with open("data.txt", "w") as file:
        for i in range(1, 6):
            file.write(f"This is line {i}\n")
            print(f"Written line {i}")
    print("Writer - File created and written successfully")

def logger():
    print("Logger Thread Started")
    for i in range(1, 6):
        print(f"Logger - Line {i}")

t1 = threading.Thread(target=reader, name="Reader")
t2 = threading.Thread(target=writer, name="Writer")
t3 = threading.Thread(target=logger, name="Logger")

t2.start()

t3.start()
t2.join()
t1.start()
