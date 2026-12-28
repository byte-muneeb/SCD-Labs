# ----------- TASK 2 -----------
from functools import reduce

marks = [45, 78, 62, 30, 91, 55, 48, 70, 83, 39]
print("Marks:", marks)

curved = list(map(lambda x: round(x * 1.05, 2), marks))
print("Curved:", curved)

passing = list(filter(lambda x: x >= 50, curved))
print("Passing:", passing)

total = reduce(lambda a, b: a + b, passing)
average = total / len(passing)
print("Average:", round(average, 2))
