class SparseMatrix:
    def __init__(self, rows, columns):
        self.rows = rows
        self.columns = columns
        self.data = []  # COO: [row, column, value]

    def set(self, row, column, value):
        for item in self.data:
            if item[0] == row and item[1] == column:
                if value == 0:
                    self.data.remove(item)
                else:
                    item[2] = value
                return
        if value != 0:
            self.data.append([row, column, value])

    def get(self, row, column):
        for item in self.data:
            if item[0] == row and item[1] == column:
                return item[2]
        return 0

    def transpose(self):
        result = SparseMatrix(self.columns, self.rows)
        for r, c, v in self.data:
            result.set(c, r, v)
        return result

    def add(self, other):
        result = SparseMatrix(self.rows, self.columns)
        for r, c, v in self.data:
            result.set(r, c, v)
        for r, c, v in other.data:
            result.set(r, c, result.get(r, c) + v)
        return result

    def to_dense(self):
        result = [[0 for j in range(self.columns)] for i in range(self.rows)]
        for r, c, v in self.data:
            result[r][c] = v
        return result

    def non_zero_count(self):
        return len(self.data)

    # Convert COO to CSR
    def to_csr(self):
        values = []
        col_index = []
        row_ptr = [0]
        for i in range(self.rows):
            for r, c, v in self.data:
                if r == i:
                    values.append(v)
                    col_index.append(c)
            row_ptr.append(len(values))
        return values, col_index, row_ptr


if __name__ == "__main__":
    # Example
    A = SparseMatrix(3, 3)
    A.set(0, 0, 5)
    A.set(1, 1, 8)
    A.set(2, 2, 9)

    print("Dense Matrix:")
    print(A.to_dense())
    print("Get Value:", A.get(1, 1))
    print("Transpose:")
    print(A.transpose().to_dense())
    print("Non-zero Elements:", A.non_zero_count())
    print("CSR Format:")
    print(A.to_csr())
