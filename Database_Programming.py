
import os
import psycopg
from dotenv import load_dotenv

# Load database connection settings from .env
load_dotenv()

DATABASE_URL = os.getenv("SUPABASE_DB_URL")


def get_connection():
    """Connect Python to the Supabase PostgreSQL database."""

    if not DATABASE_URL:
        raise ValueError(
            "SUPABASE_DB_URL is missing. Check your .env file."
        )

    return psycopg.connect(
        DATABASE_URL,
        sslmode="require"
    )


# 1. Call a database function to calculate an order total
def calculate_order_total(order_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT public.calculate_order_total(%s);",
                (order_id,)
            )
            result = cur.fetchone()

    return result[0]


# 2. Call a database function to get restaurant average rating
def get_average_restaurant_rating(restaurant_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT public.get_average_restaurant_rating(%s);",
                (restaurant_id,)
            )
            result = cur.fetchone()

    return result[0]


# 3. Call a stored procedure to update order status
def update_order_status(order_id, new_status):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "CALL public.update_order_status(%s, %s);",
                (order_id, new_status)
            )

    print("Order status updated successfully.")


# 4. Call a stored procedure to assign a delivery driver
def assign_delivery_driver(order_id, driver_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "CALL public.assign_delivery_driver(%s, %s::uuid);",
                (order_id, driver_id)
            )

    print("Delivery driver assigned successfully.")


# 5. Display order status history
def show_order_history(order_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT old_status, new_status, changed_at
                FROM public.order_status_history
                WHERE order_id = %s
                ORDER BY changed_at DESC;
                """,
                (order_id,)
            )

            records = cur.fetchall()

    if not records:
        print("No status history found.")
        return

    print("\nOrder Status History:")

    for old_status, new_status, changed_at in records:
        print(
            f"{old_status} -> {new_status} | {changed_at}"
        )


# Main menu
def main():
    while True:
        print("\n===== Online Food Delivery Database =====")
        print("1. Calculate Order Total")
        print("2. Get Restaurant Average Rating")
        print("3. Update Order Status")
        print("4. Assign Delivery Driver")
        print("5. Show Order Status History")
        print("0. Exit")

        choice = input("Choose an option: ")

        try:
            if choice == "1":
                order_id = int(input("Enter Order ID: "))
                total = calculate_order_total(order_id)
                print("Order Total:", total)

            elif choice == "2":
                restaurant_id = int(
                    input("Enter Restaurant ID: ")
                )
                rating = get_average_restaurant_rating(
                    restaurant_id
                )
                print("Average Rating:", rating)

            elif choice == "3":
                order_id = int(input("Enter Order ID: "))
                status = input("Enter New Status: ")
                update_order_status(order_id, status)

            elif choice == "4":
                order_id = int(input("Enter Order ID: "))
                driver_id = input("Enter Driver Profile UUID: ")
                assign_delivery_driver(order_id, driver_id)

            elif choice == "5":
                order_id = int(input("Enter Order ID: "))
                show_order_history(order_id)

            elif choice == "0":
                print("Goodbye!")
                break

            else:
                print("Invalid choice. Try again.")

        except (ValueError, psycopg.Error) as error:
            print("Error:", error)


if __name__ == "__main__":
    main()

