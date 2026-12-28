# ----------- TASK 3 -----------
def flatten_list(nested):
    result = []
    for item in nested:
        if isinstance(item, list):
            result = result + flatten_list(item)
        else:
            result.append(item)
    return result


if __name__ == "__main__":
    print(flatten_list([1, [2, [3, 4], 5]]))
