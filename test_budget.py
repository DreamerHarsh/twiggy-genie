
import asyncio
import httpx2

BASE_URL = "http://127.0.0.1:8000"
DISH_ID = "D1382"


async def create_user(http, budget, city="Mumbai"):
    response = await http.post(
        f"{BASE_URL}/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": city,
            "budget": budget
        }
    )
    response.raise_for_status()
    return response.json()["token"]


async def main():
    async with httpx2.AsyncClient() as http:

        # TEST 1: Personal budget enforcement
        print("\n========== PERSONAL BUDGET TEST ==========")

        token1 = await create_user(http, 500)

        response = await http.post(
            f"{BASE_URL}/api/cart/items",
            headers={"Authorization": f"Bearer {token1}"},
            json={
                "dish_id": DISH_ID,
                "quantity": 1
            }
        )

        print("Response:", response.status_code, response.text)

        assert response.status_code == 400, (
            "Personal budget validation failed!"
        )

        print("PASSED: ₹706 dish rejected for ₹500 budget.")

        # TEST 2: Absolute ₹2,000 maximum
        print("\n========== MAXIMUM ORDER LIMIT TEST ==========")

        token2 = await create_user(http, 5000)

        headers = {"Authorization": f"Bearer {token2}"}

        response = await http.post(
            f"{BASE_URL}/api/cart/items",
            headers=headers,
            json={
                "dish_id": DISH_ID,
                "quantity": 3
            }
        )

        print("Add to cart:", response.status_code, response.text)

        assert response.status_code == 200, (
            "Could not add test items within personal budget."
        )

        assert response.json()["total"] == 2118, (
            "Unexpected cart total!"
        )

        print("PASSED: Cart contains ₹2,118 within personal budget.")

        # Attempt order preview
        response = await http.post(
            f"{BASE_URL}/api/orders/preview",
            headers=headers,
            json={}
        )

        print("Preview response:", response.status_code, response.text)

        assert response.status_code == 400, (
            "SECURITY FAILURE: Order above ₹2,000 was allowed!"
        )

        print("PASSED: ₹2,118 order preview rejected.")

        # Verify cart remains unchanged
        response = await http.get(
            f"{BASE_URL}/api/cart",
            headers=headers
        )

        cart = response.json()

        assert cart["total"] == 2118, (
            "Cart changed after rejected preview!"
        )

        print("PASSED: Cart preserved after rejected preview.")

        print("\nALL BUDGET TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    asyncio.run(main())
