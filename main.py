
import asyncio

from commands import process_message


print("=" * 75)
print("                         Recipe-API v3.0")
print("=" * 75)


async def send_message(message):
    print(f"\nBot (me): {message}\n")


async def main():

    print("\nMulti-user local test mode")
    print("Type EXIT to stop.\n")

    while True:

        user_name = input("Enter sender name: ").strip()

        if user_name.upper() == "EXIT":
            break

        if not user_name:
            print("Please enter a sender name.")
            continue

        user_id = input("Enter sender ID: ").strip()

        if not user_id:
            print("Please enter a sender ID.")
            continue

        message = input(f"\n{user_name}: ")

        if message.upper() == "EXIT":
            break

        await process_message(
            message=message,
            user_id=user_id,
            user_name=user_name,
            send_message=send_message
        )

        print("-" * 75)


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nRecipe-API stopped.")
