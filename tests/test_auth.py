import httpx

from tests.helpers import API, OWNER, TEACHER, create_batch, create_student


async def test_first_user_becomes_owner_and_later_anonymous_register_is_forbidden(client: httpx.AsyncClient):
    first = await client.post(f"{API}/auth/register", json=OWNER)
    assert first.status_code == 201
    assert first.json()["role"] == "OWNER"
    assert "hashed_password" not in first.json()

    anonymous = await client.post(f"{API}/auth/register", json=TEACHER)  # no token
    assert anonymous.status_code == 403


async def test_owner_can_register_teacher_and_duplicate_email_is_rejected(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    created = await client.post(f"{API}/auth/register", json=TEACHER, headers=owner_headers)
    assert created.status_code == 201
    assert created.json()["role"] == "TEACHER"

    duplicate = await client.post(
        f"{API}/auth/register",
        json={**TEACHER, "email": TEACHER["email"].upper()},  # emails are case-insensitive
        headers=owner_headers,
    )
    assert duplicate.status_code == 409


async def test_login_returns_tokens_and_rejects_bad_credentials(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    ok = await client.post(f"{API}/auth/login", json=OWNER)
    assert ok.status_code == 200
    assert {"access_token", "refresh_token", "token_type"} <= ok.json().keys()

    wrong_password = await client.post(f"{API}/auth/login", json={**OWNER, "password": "wrong-pass-1"})
    unknown_email = await client.post(f"{API}/auth/login", json={**OWNER, "email": "nobody@example.com"})
    assert wrong_password.status_code == unknown_email.status_code == 401
    # Same message for both, so attackers cannot discover which emails exist.
    assert wrong_password.json() == unknown_email.json()


async def test_refresh_flow_and_token_types_are_not_interchangeable(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    tokens = (await client.post(f"{API}/auth/login", json=OWNER)).json()

    refreshed = await client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    new_headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    assert (await client.get(f"{API}/students", headers=new_headers)).status_code == 200

    # An access token must not work as a refresh token ...
    as_refresh = await client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert as_refresh.status_code == 401
    # ... and a refresh token must not work as an access token.
    as_access = await client.get(
        f"{API}/students", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert as_access.status_code == 401


async def test_teacher_role_can_view_students_but_nothing_else(
    client: httpx.AsyncClient, owner_headers: dict[str, str], teacher_headers: dict[str, str]
):
    batch_id = await create_batch(client, owner_headers)
    await create_student(client, owner_headers, batch_id, "Ahmed")

    assert (await client.get(f"{API}/students", headers=teacher_headers)).status_code == 200

    forbidden = [
        await client.post(
            f"{API}/students",
            json={"full_name": "X", "phone": "03001234567", "guardian_phone": "03001234567", "batch_id": batch_id},
            headers=teacher_headers,
        ),
        await client.delete(f"{API}/students/1", headers=teacher_headers),
        await client.get(f"{API}/batches", headers=teacher_headers),
        await client.post(
            f"{API}/fees/generate", json={"batch_id": batch_id, "month": "2026-03"}, headers=teacher_headers
        ),
        await client.get(f"{API}/dashboard/summary", headers=teacher_headers),
    ]
    assert [r.status_code for r in forbidden] == [403] * 5
