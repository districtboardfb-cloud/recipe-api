
from db import (
    save_user,
    create_recipe_request,
    complete_recipe_request,
    get_connection
)

# Get our temporary test user
user_id = save_user(
    "TEST_USER_001",
    "JHP Database Test"
)

# Create a recipe request
request_id = create_recipe_request(
    user_id,
    "i want some diarrhea shit"
)

print("RECIPE REQUEST SAVED!")
print("Request ID:", request_id)

# Simulate a generated recipe response
complete_recipe_request(
    request_id,
    "i want some diarrhea shit"
)

print("RECIPE RESPONSE SAVED!")

with get_connection() as conn:
    result = conn.execute(
        "SELECT * FROM recipe_requests WHERE id = %s",
        (request_id,)
    ).fetchone()

    print("DATABASE RECORD:", result)
