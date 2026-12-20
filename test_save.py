
from db import save_user, get_connection

# Temporary test user, not a real Messenger account
user_id = save_user(
    "TEST_USER_001",
    "JHP Database Test"
)

print("USER SAVED SUCCESSFULLY!")
print("Database user ID:", user_id)

with get_connection() as conn:
    user = conn.execute(
        "SELECT * FROM users WHERE messenger_user_id = %s",
        ("TEST_USER_001",)
    ).fetchone()

    print("Saved user:", user)
