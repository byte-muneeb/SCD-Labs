class UndoRedoManager:
    def __init__(self):
        self.document = ""
        self.undo_stack = []
        self.redo_stack = []

    # Write text
    def write(self, text):
        self.document += text
        self.undo_stack.append(("write", text))
        # Clear redo history after a new action
        self.redo_stack.clear()

    # Delete last n characters
    def delete(self, n_chars):
        if n_chars <= 0 or n_chars > len(self.document):
            print("Invalid number of characters")
            return
        deleted_text = self.document[-n_chars:]
        self.document = self.document[:-n_chars]
        self.undo_stack.append(("delete", deleted_text))
        self.redo_stack.clear()

    # Undo last action
    def undo(self):
        if not self.undo_stack:
            print("Nothing to undo")
            return
        action, text = self.undo_stack.pop()
        if action == "write":
            self.document = self.document[:-len(text)]
        elif action == "delete":
            self.document += text
        self.redo_stack.append((action, text))

    # Redo last undone action
    def redo(self):
        if not self.redo_stack:
            print("Nothing to redo")
            return
        action, text = self.redo_stack.pop()
        if action == "write":
            self.document += text
        elif action == "delete":
            self.document = self.document[:-len(text)]
        self.undo_stack.append((action, text))

    # Display document
    def display(self):
        print("Document:", self.document)


if __name__ == "__main__":
    # Main Program
    editor = UndoRedoManager()
    editor.write("Hello")
    editor.write(" World")
    editor.display()
    editor.undo()
    editor.display()
    editor.redo()
    editor.display()
    editor.delete(6)
    editor.display()
    editor.undo()
    editor.display()
