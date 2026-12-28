def parse_markdown_headers(text):
    output = []
    index = 0
    length = len(text)

    while index < length:
        # Check if this character is at the start of a line and is a '#'
        is_start_of_line = (index == 0) or (text[index - 1] == '\n')

        if is_start_of_line and text[index] == '#':
            hash_start = index

            # Count consecutive hash symbols
            while index < length and text[index] == '#':
                index += 1
            hash_count = index - hash_start

            # Skip space after hashes if present
            if index < length and text[index] == ' ':
                index += 1

            # Read the rest of the header line
            header_text_start = index
            while index < length and text[index] != '\n':
                index += 1
            header_text = text[header_text_start:index]

            # Level 1: Uppercase + '=' underline
            if hash_count == 1:
                upper_text = ""
                for char in header_text:
                    if 'a' <= char <= 'z':
                        upper_text += chr(ord(char) - 32)
                    else:
                        upper_text += char

                underline = ""
                for _ in range(len(header_text)):
                    underline += '='

                output.append(upper_text)
                output.append('\n')
                output.append(underline)

            # Level 2: Normal case + '-' underline
            elif hash_count == 2:
                underline = ""
                for _ in range(len(header_text)):
                    underline += '-'

                output.append(header_text)
                output.append('\n')
                output.append(underline)

            # Level 3+: Leave completely unchanged
            else:
                for char_idx in range(hash_start, index):
                    output.append(text[char_idx])

            # Handle trailing newline if present
            if index < length and text[index] == '\n':
                output.append('\n')
                index += 1
        else:
            # Copy regular text normally
            output.append(text[index])
            index += 1

    return "".join(output)


if __name__ == "__main__":
    text = (
        "Welcome to the document.\n"
        "# Main Project Title\n"
        "This is regular body text.\n"
        "## Subsection Alpha\n"
        "More descriptive paragraphs.\n"
        "### This level 3 header remains untouched.\n"
        "# Conclusion and Summary"
    )

    output = parse_markdown_headers(text)
    print(output)
