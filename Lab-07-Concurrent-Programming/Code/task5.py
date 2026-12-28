import threading
import multiprocessing
import time

def task():
    count = 0
    for i in range(1, 5000000):
        count += i

start_time = time.time()

t1 = threading.Thread(target=task)
t2 = threading.Thread(target=task)

t1.start()
t2.start()

t1.join()
t2.join()

thread_time = time.time() - start_time

print("Time taken by 2 Threads:", thread_time, "seconds")


if __name__ == "__main__":

    start_time = time.time()

    p1 = multiprocessing.Process(target=task)
    p2 = multiprocessing.Process(target=task)

    p1.start()
    p2.start()

    p1.join()
    p2.join()

    process_time = time.time() - start_time

    print("Time taken by 2 Processes:", process_time, "seconds")
