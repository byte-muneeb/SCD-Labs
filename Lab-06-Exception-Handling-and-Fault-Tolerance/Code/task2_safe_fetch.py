import time
import requests
from requests.exceptions import Timeout, ConnectionError, HTTPError, JSONDecodeError


def safe_fetch(url, retries=3):
    for attempt in range(retries):
        try:
            response = requests.get(url, timeout=2)
            response.raise_for_status()
            return response.json()
        except Timeout:
            print("Error: Network timeout")
        except ConnectionError:
            print("Error: Connection error")
        except HTTPError:
            print("Error: HTTP status error")
        except JSONDecodeError:
            print("Error: Invalid JSON")
        print(f"Retry {attempt + 1}/{retries}")
        time.sleep(1)
    return {"status": "fallback", "data": None}


if __name__ == "__main__":
    result = safe_fetch("https://official-joke-api.appspot.com/jokes/random")
    print(result)
