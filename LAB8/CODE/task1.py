import unittest

class Testmethods(unittest.TestCase):

    # =================================
    # 1. Fahrenheit to Celsius Tests
    # =================================

    def test_freezing_point(self):
        self.assertAlmostEqual(to_celsius(32), 0)

    def test_boiling_point(self):
        self.assertAlmostEqual(to_celsius(212), 100)

    def test_room_temperature(self):
        self.assertAlmostEqual(to_celsius(68), 20)

    def test_body_temperature(self):
        self.assertAlmostEqual(to_celsius(98.6), 37)

    def test_negative_temperature(self):
        self.assertAlmostEqual(to_celsius(-40), -40)

    def test_zero_fahrenheit(self):
        self.assertAlmostEqual(to_celsius(0), -17.7777777778)

    def test_decimal_fahrenheit(self):
        self.assertAlmostEqual(to_celsius(50.5), 10.2777777778)

    def test_very_high_fahrenheit(self):
        self.assertAlmostEqual(to_celsius(1000), 537.7777777778)

    def test_very_low_fahrenheit(self):
        self.assertAlmostEqual(to_celsius(-100), -73.3333333333)


    # =================================
    # 2. Celsius to Fahrenheit Tests
    # =================================

    def test_freezing_point_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(0), 32)

    def test_boiling_point_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(100), 212)

    def test_room_temperature_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(20), 68)

    def test_body_temperature_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(37), 98.6)

    def test_negative_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(-40), -40)

    def test_decimal_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(10.5), 50.9)

    def test_very_high_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(1000), 1832)

    def test_very_low_celsius(self):
        self.assertAlmostEqual(to_fahrenheit(-100), -148)


    # =================================
    # 3. Invalid Input Tests
    # =================================

    def test_celsius_string_input(self):
        with self.assertRaises(TypeError):
            to_celsius("abc")

    def test_celsius_numeric_string(self):
        with self.assertRaises(TypeError):
            to_celsius("100")

    def test_celsius_none_input(self):
        with self.assertRaises(TypeError):
            to_celsius(None)

    def test_fahrenheit_string_input(self):
        with self.assertRaises(TypeError):
            to_fahrenheit("abc")

    def test_fahrenheit_numeric_string(self):
        with self.assertRaises(TypeError):
            to_fahrenheit("100")

    def test_fahrenheit_none_input(self):
        with self.assertRaises(TypeError):
            to_fahrenheit(None)


    # =================================
    # 4. Infinity and NaN Tests
    # =================================

    def test_celsius_positive_infinity(self):
        with self.assertRaises(ValueError):
            to_celsius(float("inf"))

    def test_celsius_negative_infinity(self):
        with self.assertRaises(ValueError):
            to_celsius(float("-inf"))

    def test_celsius_nan(self):
        with self.assertRaises(ValueError):
            to_celsius(float("nan"))

    def test_fahrenheit_positive_infinity(self):
        with self.assertRaises(ValueError):
            to_fahrenheit(float("inf"))

    def test_fahrenheit_negative_infinity(self):
        with self.assertRaises(ValueError):
            to_fahrenheit(float("-inf"))

    def test_fahrenheit_nan(self):
        with self.assertRaises(ValueError):
            to_fahrenheit(float("nan"))


    # =================================
    # 5. Round Trip Tests
    # =================================

    def test_celsius_round_trip(self):
        original = 25
        result = to_celsius(to_fahrenheit(original))
        self.assertAlmostEqual(result, original)

    def test_fahrenheit_round_trip(self):
        original = 98.6
        result = to_fahrenheit(to_celsius(original))
        self.assertAlmostEqual(result, original)


if __name__ == "__main__":

    def to_celsius(fahrenheit):
        if fahrenheit!=fahrenheit:
            raise ValueError("NO Value")
        elif fahrenheit==float("-inf"):
            raise ValueError("Negative infinity")
        elif fahrenheit==float("inf"):
            raise ValueError("positive infinity")

        return (fahrenheit - 32)*5/9

    def to_fahrenheit(celsius):
        if celsius!=celsius:
            raise ValueError("NO Value")
        elif celsius==float("-inf"):
            raise ValueError("Negative infinity")
        elif celsius==float("inf"):
            raise ValueError("positive infinity")

        return (celsius * 9/5) +32
    
    unittest.main()
