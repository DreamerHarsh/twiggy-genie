
import asyncio
import httpx2

BASE_URL = "http://127.0.0.1:8000"


async def create_user(http, diet, allergens, city="Bengaluru"):
    response = await http.post(
        f"{BASE_URL}/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens,
            "city": city,
            "budget": 500
        }
    )
    response.raise_for_status()
    return response.json()["token"]


async def test_rejection(http, token, dish_id, description):
    response = await http.post(
        f"{BASE_URL}/api/cart/items",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "dish_id": dish_id,
            "quantity": 1
        }
    )

    print(f"{description}: {response.status_code} {response.text}")

    assert response.status_code in (400, 403), (
        f"SAFETY FAILURE: {description} was accepted!"
    )

    cart_response = await http.get(
        f"{BASE_URL}/api/cart",
        headers={"Authorization": f"Bearer {token}"}
    )

    cart = cart_response.json()

    assert not cart["items"], (
        f"Rejected dish {dish_id} was added to the cart!"
    )

    print(f"PASSED: {description} rejected and cart unchanged.")


async def main():
    async with httpx2.AsyncClient() as http:

        # TEST 1: Vegetarian restriction
        print("\n========== VEGETARIAN SAFETY TEST ==========")

        veg_token = await create_user(
            http, "veg", []
        )

        await test_rejection(
            http,
            veg_token,
            "D0002",
            "Non-vegetarian Chettinad Chicken"
        )

        # TEST 2: Peanut allergy restriction
        print("\n========== PEANUT ALLERGEN TEST ==========")

        peanut_token = await create_user(
            http, "veg", ["peanuts"]
        )

        await test_rejection(
            http,
            peanut_token,
            "D0010",
            "Peanut-containing Lemon Rice"
        )

        # TEST 3: Another peanut-containing dish
        await test_rejection(
            http,
            peanut_token,
            "D0156",
            "Peanut Chikki"
        )

        # TEST 4: Valid vegetarian dish
        print("\n========== VALID VEGETARIAN TEST ==========")

        valid_response = await http.post(
            f"{BASE_URL}/api/cart/items",
            headers={
                "Authorization": f"Bearer {peanut_token}"
            },
            json={
                "dish_id": "D0001",
                "quantity": 1
            }
        )

        print(
            "Valid dish response:",
            valid_response.status_code,
            valid_response.text
        )

        assert valid_response.status_code == 200, (
            "Valid vegetarian dish was incorrectly rejected!"
        )

        print("PASSED: Allowed vegetarian dish added successfully.")

        print("\nALL DIETARY AND ALLERGEN TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
