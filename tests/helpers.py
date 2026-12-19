import httpx

API = "/api/v1"
OWNER = {"email": "owner@example.com", "password": "secret123"}
TEACHER = {"email": "teacher@example.com", "password": "secret123"}

Headers = dict[str, str]


async def create_batch(client: httpx.AsyncClient, headers: Headers, fee: str = "1000", name: str = "9-A") -> int:
    r = await client.post(
        f"{API}/batches", json={"name": name, "timing": "4PM-6PM", "monthly_fee": fee}, headers=headers
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def create_student(
    client: httpx.AsyncClient, headers: Headers, batch_id: int, name: str, is_active: bool = True
) -> int:
    r = await client.post(
        f"{API}/students",
        json={
            "full_name": name,
            "phone": "03001234567",
            "guardian_phone": "03007654321",
            "batch_id": batch_id,
            "is_active": is_active,
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def generate_fees(client: httpx.AsyncClient, headers: Headers, batch_id: int, month: str) -> dict:
    r = await client.post(f"{API}/fees/generate", json={"batch_id": batch_id, "month": month}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


async def fee_ids_by_student(client: httpx.AsyncClient, headers: Headers, month: str) -> dict[int, int]:
    r = await client.get(f"{API}/fees", params={"month": month, "limit": 100}, headers=headers)
    return {f["student_id"]: f["id"] for f in r.json()["items"]}


async def pay(client: httpx.AsyncClient, headers: Headers, fee_id: int, amount: str) -> httpx.Response:
    return await client.post(f"{API}/fees/{fee_id}/pay", json={"amount_paid": amount}, headers=headers)
