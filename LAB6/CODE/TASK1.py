class OperationNotFound(Exception):
    pass

class InvalidInput(Exception):
    pass
 

def safe_input(val):
    
    for attempt in range(3):
        try:
            value=val
            number=int(value)

            if number<0:
                raise InvalidInput("Negative Number not allowed.")
            
            return number
        
        except ValueError:
            print("Error: Enter Integer.")

        except InvalidInput as e:
            print("Error:",e)
      
        print("Attempts Reamaining",2-attempt)

        raise InvalidInput("Maximum attempts reached.")
    
def calculator(x,y,operation):
    try:
        if operation == "+":
            result=x+y

        elif operation == "-":
            result=x-y

        elif operation == "*":
            result=x*y

        elif operation == "/":
            if y == 0:
                raise ZeroDivisionError("Cannot divide by zero.")
            result = x / y

        elif operation == "//":
            if y == 0:
                raise ZeroDivisionError("Cannot divide by zero")
            result =x // y

        elif operation == "%":
            if y ==0:
                raise ZeroDivisionError("Cannot perform Modulus by zero")
            result=x%y

        elif operation =="**":
            result=x**y
        
        elif operation =="sqrt":
            if x < 0:
                raise ValueError("Cannot square root negative number")
            result=x**0.5

        elif operation =="square":
            result=x**2
        
        elif operation =="cube":
            result=x**3

        else:
            raise OperationNotFound("Please Select Correct Operation")
        
        print("Result:", result)
            
    except ZeroDivisionError as e:
        print("Error:", e)

    except ValueError as e:
        print("Error:", e)

    except OperationNotFound as e:
        print("Error:", e)
    
    finally:
        print("Calculation Completed")


try:

    number1=safe_input(input("Enter 1st integer:"))
    number2=safe_input(input("Enter 2nd integer:"))

    operation=input("Enter an operation from these +,-,/,*,%,//,**,sqrt,square,cube:")

    calculator(number1,number2,operation)

except InvalidInput as e:
    print("Error",e)