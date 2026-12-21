
import unittest


class TestShoppingCart(unittest.TestCase):

    # =================================
    # 1. Initial Cart Tests
    # =================================

    def test_initial_cart_total(self):
        cart = ShoppingCart()
        self.assertEqual(cart.get_total(), 0)

    def test_initial_item_count(self):
        cart = ShoppingCart()
        self.assertEqual(cart.get_item_count(), 0)

    # =================================
    # 2. Add Item Tests
    # =================================

    def test_add_single_item(self):
        cart = ShoppingCart()
        cart.add_item("Laptop", 50000, 1)

        self.assertEqual(cart.get_total(), 50000)
        self.assertEqual(cart.get_item_count(), 1)

    def test_add_multiple_items(self):
        cart = ShoppingCart()
        cart.add_item("Laptop", 50000, 1)
        cart.add_item("Mouse", 1000, 2)

        self.assertEqual(cart.get_total(), 52000)
        self.assertEqual(cart.get_item_count(), 3)

    def test_add_item_with_multiple_quantity(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 3)

        self.assertEqual(cart.get_total(), 1500)
        self.assertEqual(cart.get_item_count(), 3)

    def test_add_item_decimal_price(self):
        cart = ShoppingCart()
        cart.add_item("Pen", 25.5, 2)

        self.assertAlmostEqual(cart.get_total(), 51.0)

    def test_add_same_product_again(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 2)
        cart.add_item("Book", 500, 3)

        self.assertEqual(cart.get_total(), 2500)
        self.assertEqual(cart.get_item_count(), 5)

    # =================================
    # 3. Remove Item Tests
    # =================================

    def test_remove_existing_item(self):
        cart = ShoppingCart()
        cart.add_item("Laptop", 50000, 1)
        cart.remove_item("Laptop")

        self.assertEqual(cart.get_total(), 0)
        self.assertEqual(cart.get_item_count(), 0)

    def test_remove_one_item_from_multiple_items(self):
        cart = ShoppingCart()
        cart.add_item("Laptop", 50000, 1)
        cart.add_item("Mouse", 1000, 2)

        cart.remove_item("Laptop")

        self.assertEqual(cart.get_total(), 2000)
        self.assertEqual(cart.get_item_count(), 2)

    def test_remove_nonexistent_item(self):
        cart = ShoppingCart()

        with self.assertRaises(ValueError):
            cart.remove_item("Mobile")

    def test_balance_unchanged_after_invalid_removal(self):
        cart = ShoppingCart()
        cart.add_item("Laptop", 50000, 1)

        with self.assertRaises(ValueError):
            cart.remove_item("Mobile")

        self.assertEqual(cart.get_total(), 50000)
        self.assertEqual(cart.get_item_count(), 1)

    # =================================
    # 4. Get Total Tests
    # =================================

    def test_get_total_with_multiple_products(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 2)
        cart.add_item("Pen", 50, 4)
        cart.add_item("Bag", 2000, 1)

        self.assertEqual(cart.get_total(), 3200)

    def test_get_total_after_removing_item(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 2)
        cart.add_item("Pen", 50, 4)

        cart.remove_item("Book")

        self.assertEqual(cart.get_total(), 200)

    # =================================
    # 5. Get Item Count Tests
    # =================================

    def test_item_count_multiple_products(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 2)
        cart.add_item("Pen", 50, 3)

        self.assertEqual(cart.get_item_count(), 5)

    def test_item_count_after_removing_item(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 2)
        cart.add_item("Pen", 50, 3)

        cart.remove_item("Book")

        self.assertEqual(cart.get_item_count(), 3)

    # =================================
    # 6. Discount Tests
    # =================================

    def test_apply_10_percent_discount(self):
        cart = ShoppingCart()
        cart.add_item("Laptop", 1000, 1)

        cart.apply_discount(10)

        self.assertAlmostEqual(cart.get_total(), 900)

    def test_apply_50_percent_discount(self):
        cart = ShoppingCart()
        cart.add_item("Book", 1000, 2)

        cart.apply_discount(50)

        self.assertAlmostEqual(cart.get_total(), 1000)

    def test_apply_100_percent_discount(self):
        cart = ShoppingCart()
        cart.add_item("Book", 1000, 1)

        cart.apply_discount(100)

        self.assertEqual(cart.get_total(), 0)

    def test_apply_zero_percent_discount(self):
        cart = ShoppingCart()
        cart.add_item("Book", 1000, 1)

        cart.apply_discount(0)

        self.assertEqual(cart.get_total(), 1000)

    def test_apply_invalid_negative_discount(self):
        cart = ShoppingCart()
        cart.add_item("Book", 1000, 1)

        with self.assertRaises(ValueError):
            cart.apply_discount(-10)

    def test_apply_invalid_discount_above_100(self):
        cart = ShoppingCart()
        cart.add_item("Book", 1000, 1)

        with self.assertRaises(ValueError):
            cart.apply_discount(150)

    # =================================
    # 7. Invalid Product Tests
    # =================================

    def test_add_item_zero_price(self):
        cart = ShoppingCart()

        with self.assertRaises(ValueError):
            cart.add_item("Book", 0, 1)

    def test_add_item_negative_price(self):
        cart = ShoppingCart()

        with self.assertRaises(ValueError):
            cart.add_item("Book", -500, 1)

    def test_add_item_zero_quantity(self):
        cart = ShoppingCart()

        with self.assertRaises(ValueError):
            cart.add_item("Book", 500, 0)

    def test_add_item_negative_quantity(self):
        cart = ShoppingCart()

        with self.assertRaises(ValueError):
            cart.add_item("Book", 500, -2)

    # =================================
    # 8. Invalid Input Tests
    # =================================

    def test_add_item_invalid_price(self):
        cart = ShoppingCart()

        with self.assertRaises(TypeError):
            cart.add_item("Book", "500", 1)

    def test_add_item_invalid_quantity(self):
        cart = ShoppingCart()

        with self.assertRaises(TypeError):
            cart.add_item("Book", 500, "2")

    def test_apply_discount_string_input(self):
        cart = ShoppingCart()
        cart.add_item("Book", 500, 1)

        with self.assertRaises(TypeError):
            cart.apply_discount("10")


if __name__ == "__main__":
    
    class ShoppingCart():
        item ={}
        def __init__(self,item):
            self.item={}

        def add_item(self,name,price,quantity):
            self.item.append(name,price,quantity)
            
    
    unittest.main()
