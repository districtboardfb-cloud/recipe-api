from db import test_connection

try:
    result = test_connection()
    print("NEON CONNECTION SUCCESSFUL!")
    print(result["version"])

except Exception as error:
    print("DATABASE CONNECTION FAILED!")
    print(error)