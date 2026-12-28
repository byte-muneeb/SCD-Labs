# ----------- TASK 1 -----------
def process_list(func, data):
    result = []
    for x in data:
        result.append(func(x))
    return result


def square(x):
    return x * x


def cube(x):
    return x * x * x


def double(x):
    return x * 2


def square_root(x):
    return x ** 0.5


def increment(x):
    return x + 1


def decrement(x):
    return x - 1


def negate(x):
    return -x


def absolute(x):
    return abs(x)


if __name__ == "__main__":
    numbers = [1, 2, 3, 4, 5]
    print(process_list(square, numbers))
    print(process_list(cube, numbers))
    print(process_list(double, numbers))
    print(process_list(square_root, numbers))
    print(process_list(increment, numbers))
    print(process_list(decrement, numbers))
    print(process_list(negate, numbers))
    print(process_list(absolute, numbers))
