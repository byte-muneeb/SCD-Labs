
import unittest


class TestStringUtilities(unittest.TestCase):

    # =================================
    # 1. Reverse String Tests
    # =================================

    def test_reverse_normal_string(self):
        self.assertEqual(reverse_string("hello"), "olleh")

    def test_reverse_single_character(self):
        self.assertEqual(reverse_string("A"), "A")

    def test_reverse_empty_string(self):
        self.assertEqual(reverse_string(""), "")

    def test_reverse_with_spaces(self):
        self.assertEqual(reverse_string("hello world"), "dlrow olleh")

    def test_reverse_with_numbers(self):
        self.assertEqual(reverse_string("abc123"), "321cba")

    def test_reverse_uppercase(self):
        self.assertEqual(reverse_string("PYTHON"), "NOHTYP")

    def test_reverse_palindrome(self):
        self.assertEqual(reverse_string("madam"), "madam")


    # =================================
    # 2. Palindrome Tests
    # =================================

    def test_palindrome_normal_word(self):
        self.assertTrue(is_palindrome("madam"))

    def test_palindrome_racecar(self):
        self.assertTrue(is_palindrome("racecar"))

    def test_non_palindrome_word(self):
        self.assertFalse(is_palindrome("hello"))

    def test_palindrome_single_character(self):
        self.assertTrue(is_palindrome("a"))

    def test_palindrome_empty_string(self):
        self.assertTrue(is_palindrome(""))

    def test_palindrome_with_spaces(self):
        self.assertFalse(is_palindrome("hello world"))

    def test_palindrome_uppercase(self):
        self.assertTrue(is_palindrome("MADAM"))

    def test_palindrome_mixed_case(self):
        self.assertTrue(is_palindrome("Madam"))

    def test_palindrome_numbers(self):
        self.assertTrue(is_palindrome("12321"))


    # =================================
    # 3. Count Vowels Tests
    # =================================

    def test_count_vowels_normal_word(self):
        self.assertEqual(count_vowels("hello"), 2)

    def test_count_vowels_all_vowels(self):
        self.assertEqual(count_vowels("aeiou"), 5)

    def test_count_vowels_uppercase(self):
        self.assertEqual(count_vowels("AEIOU"), 5)

    def test_count_vowels_mixed_case(self):
        self.assertEqual(count_vowels("ApPlE"), 2)

    def test_count_vowels_no_vowels(self):
        self.assertEqual(count_vowels("rhythm"), 0)

    def test_count_vowels_empty_string(self):
        self.assertEqual(count_vowels(""), 0)

    def test_count_vowels_with_spaces(self):
        self.assertEqual(count_vowels("hello world"), 3)

    def test_count_vowels_with_numbers(self):
        self.assertEqual(count_vowels("abc123"), 1)

    def test_count_vowels_repeated_vowels(self):
        self.assertEqual(count_vowels("aeiouaeiou"), 10)


    # =================================
    # 4. Invalid Input Tests
    # =================================

    def test_reverse_string_numeric_input(self):
        with self.assertRaises(TypeError):
            reverse_string(123)

    def test_palindrome_numeric_input(self):
        with self.assertRaises(TypeError):
            is_palindrome(123)

    def test_count_vowels_numeric_input(self):
        with self.assertRaises(TypeError):
            count_vowels(123)

    def test_reverse_string_none_input(self):
        with self.assertRaises(TypeError):
            reverse_string(None)

    def test_palindrome_none_input(self):
        with self.assertRaises(TypeError):
            is_palindrome(None)

    def test_count_vowels_none_input(self):
        with self.assertRaises(TypeError):
            count_vowels(None)


if __name__ == "__main__":
    def reverse_string(s):
        return s[::-1]
        
    def is_palindrome(s):
        if not isinstance(s,str):
            raise TypeError("Not string")
        s=s.lower()
        if reverse_string(s)==s:
            return True
        else:
            return False

    def count_vowels(s):
        vowels="aeiou"
        count = 0
        for i in s:
            if i.lower() in vowels:
                count+=1
        return count

    unittest.main()