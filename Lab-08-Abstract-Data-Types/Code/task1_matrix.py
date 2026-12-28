class Matrix:
    def __init__(self, rows, columns, fill_value=0):
        self.rows = rows
        self.columns = columns
        self.data = []

        for i in range(rows):
            row_create = []
            for j in range(columns):
                row_create.append(fill_value)
            self.data.append(row_create)

    def get(self, rows, columns):
        if 0 <= rows < self.rows and 0 <= columns < self.columns:
            return f"Value: {self.data[rows][columns]}"
        else:
            return "Index Not found"

    def set(self, rows, columns, value):
        if 0 <= rows < self.rows and 0 <= columns < self.columns:
            self.data[rows][columns] = value
            return "Value Updated"
        else:
            return "Index Not found"

    def add(self, matb):
        if self.rows == matb.rows and self.columns == matb.columns:
            matc = Matrix(self.rows, self.columns)
            for i in range(self.rows):
                for j in range(self.columns):
                    matc.data[i][j] = self.data[i][j] + matb.data[i][j]
            return f"Addition Completed  {matc.data}"
        else:
            return "Not same Rows and Columns"

    def multiply(self, matb):
        if self.columns == matb.rows:
            matc = Matrix(self.rows, matb.columns)
            for i in range(self.rows):
                for j in range(matb.columns):
                    total = 0
                    for k in range(self.columns):
                        total += self.data[i][k] * matb.data[k][j]
                    matc.data[i][j] = total
            return f"Multiplication Completed  {matc.data}"
        else:
            return "Multiplication criteria Not satisfied"

    def transpose(self):
        new_data = []
        for j in range(self.columns):
            row_create = []
            for i in range(self.rows):
                row_create.append(self.data[i][j])
            new_data.append(row_create)

        self.data = new_data
        self.rows, self.columns = self.columns, self.rows
        return f"Transpose Completed  {self.data}"

    def display(self):
        for i in self.data:
            print(i)


if __name__ == "__main__":
    mat = Matrix(4, 4)
    print(mat.get(1, 1))

    print(mat.set(1, 1, 2))
    print(mat.get(1, 1))

    matb = Matrix(4, 4)
    print(mat.add(matb))

    print(matb.set(1, 1, 2))
    print(mat.get(1, 1))
    print(mat.multiply(matb))

    matd = Matrix(4, 3)
    matd.display()
    matd.transpose()
    matd.display()
