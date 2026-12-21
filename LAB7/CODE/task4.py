import multiprocessing

def num_print():
    for i in range(10):
        print(i+1)

def alph_print():
    var="ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for i in var:
        print(i)

if __name__ == "__main__":

    p1 = multiprocessing.Process(target=num_print)
    p2 = multiprocessing.Process(target=alph_print)
    p1.start()
    p2.start()

    p1.join()
    p2.join()