
import unittest


class TestBankAccount(unittest.TestCase):

    # =================================
    # 1. Initial Balance Tests
    # =================================

    def test_initial_balance(self):
        account = BankAccount()
        self.assertEqual(account.get_balance(), 0)

    # =================================
    # 2. Deposit Tests
    # =================================

    def test_deposit_positive_amount(self):
        account = BankAccount()
        account.deposit(100)
        self.assertEqual(account.get_balance(), 100)

    def test_deposit_multiple_amounts(self):
        account = BankAccount()
        account.deposit(100)
        account.deposit(200)
        self.assertEqual(account.get_balance(), 300)

    def test_deposit_decimal_amount(self):
        account = BankAccount()
        account.deposit(50.5)
        self.assertAlmostEqual(account.get_balance(), 50.5)

    def test_deposit_zero(self):
        account = BankAccount()
        with self.assertRaises(ValueError):
            account.deposit(0)

    def test_deposit_negative_amount(self):
        account = BankAccount()
        with self.assertRaises(ValueError):
            account.deposit(-100)

    def test_deposit_invalid_transaction_balance(self):
        account = BankAccount()
        account.deposit(100)

        with self.assertRaises(ValueError):
            account.deposit(-50)

        self.assertEqual(account.get_balance(), 100)

    # =================================
    # 3. Withdrawal Tests
    # =================================

    def test_withdraw_positive_amount(self):
        account = BankAccount()
        account.deposit(500)
        account.withdraw(200)
        self.assertEqual(account.get_balance(), 300)

    def test_withdraw_entire_balance(self):
        account = BankAccount()
        account.deposit(500)
        account.withdraw(500)
        self.assertEqual(account.get_balance(), 0)

    def test_withdraw_decimal_amount(self):
        account = BankAccount()
        account.deposit(100)
        account.withdraw(25.5)
        self.assertAlmostEqual(account.get_balance(), 74.5)

    def test_withdraw_zero(self):
        account = BankAccount()
        account.deposit(100)

        with self.assertRaises(ValueError):
            account.withdraw(0)

    def test_withdraw_negative_amount(self):
        account = BankAccount()
        account.deposit(100)

        with self.assertRaises(ValueError):
            account.withdraw(-50)

    # =================================
    # 4. Insufficient Balance Tests
    # =================================

    def test_withdraw_more_than_balance(self):
        account = BankAccount()
        account.deposit(100)

        with self.assertRaises(ValueError):
            account.withdraw(200)

    def test_withdraw_from_empty_account(self):
        account = BankAccount()

        with self.assertRaises(ValueError):
            account.withdraw(50)

    def test_balance_unchanged_after_failed_withdrawal(self):
        account = BankAccount()
        account.deposit(500)

        with self.assertRaises(ValueError):
            account.withdraw(600)

        self.assertEqual(account.get_balance(), 500)

    # =================================
    # 5. Balance Tests
    # =================================

    def test_balance_after_deposit_and_withdrawal(self):
        account = BankAccount()
        account.deposit(1000)
        account.withdraw(300)
        self.assertEqual(account.get_balance(), 700)

    def test_balance_after_multiple_transactions(self):
        account = BankAccount()
        account.deposit(1000)
        account.withdraw(200)
        account.deposit(500)
        account.withdraw(300)

        self.assertEqual(account.get_balance(), 1000)

    # =================================
    # 6. Invalid Input Tests
    # =================================

    def test_deposit_string_input(self):
        account = BankAccount()

        with self.assertRaises(TypeError):
            account.deposit("100")

    def test_withdraw_string_input(self):
        account = BankAccount()
        account.deposit(200)

        with self.assertRaises(TypeError):
            account.withdraw("50")

    def test_deposit_none_input(self):
        account = BankAccount()

        with self.assertRaises(TypeError):
            account.deposit(None)

    def test_withdraw_none_input(self):
        account = BankAccount()
        account.deposit(200)

        with self.assertRaises(TypeError):
            account.withdraw(None)


if __name__ == "__main__":
    
    class BankAccount:

        def __init__(self):
            self.balance=0
        
        def deposit(self,amount):
            if amount <=0:
                raise ValueError("Negative Amount")
            self.balance+=amount
            return self.balance
        
        def withdraw(self,amount):
            if amount <=0:
                raise ValueError("Negative Amount")
            elif amount >self.balance:
                raise ValueError("Exceeded Bank Balance")
            self.balance-=amount
            return self.balance
        
        def get_balance(self):
            return self.balance
            
        
    
    unittest.main()
