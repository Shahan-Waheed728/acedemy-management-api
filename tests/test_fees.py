import asyncio
from decimal import Decimal

import httpx

from app.core.time import today
from tests.helpers import (
    API,
    create_batch,
    create_student,
    fee_ids_by_student,
    generate_fees,
    pay,
)

MONTH = "2026-03"


async def _single_fee(client: httpx.AsyncClient, headers: dict[str, str], total: str = "1000") -> int:
    batch_id = await create_batch(client, headers, fee=total)
    student_id = await create_student(client, headers, batch_id, "Ahmed")
    await generate_fees(client, headers, batch_id, MONTH)
    return (await fee_ids_by_student(client, headers, MONTH))[student_id]


async def test_generate_skips_inactive_students_and_is_idempotent(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    batch_id = await create_batch(client, owner_headers, fee="1500")
    await create_student(client, owner_headers, batch_id, "Ahmed")
    await create_student(client, owner_headers, batch_id, "Sara")
    await create_student(client, owner_headers, batch_id, "Bilal", is_active=False)

    first = await generate_fees(client, owner_headers, batch_id, MONTH)
    assert (first["created"], first["skipped"]) == (2, 0)  # inactive student is not billed

    second = await generate_fees(client, owner_headers, batch_id, MONTH)
    assert (second["created"], second["skipped"]) == (0, 2)  # nothing duplicated

    fees = (await client.get(f"{API}/fees", params={"month": MONTH}, headers=owner_headers)).json()
    assert fees["total"] == 2
    assert {f["total_amount"] for f in fees["items"]} == {"1500.00"}  # batch.monthly_fee
    assert {f["due_date"] for f in fees["items"]} == {"2026-03-10"}  # default due day


async def test_partial_then_full_payment_updates_status_and_balance(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    fee_id = await _single_fee(client, owner_headers)

    partial = (await pay(client, owner_headers, fee_id, "400")).json()
    assert (partial["status"], partial["paid_amount"], partial["balance"]) == ("PARTIAL", "400.00", "600.00")

    full = (await pay(client, owner_headers, fee_id, "600")).json()
    assert (full["status"], full["paid_amount"], full["balance"]) == ("PAID", "1000.00", "0.00")


async def test_overpayment_and_invalid_amounts_are_rejected_without_changing_the_fee(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    fee_id = await _single_fee(client, owner_headers)
    await pay(client, owner_headers, fee_id, "400")

    over = await pay(client, owner_headers, fee_id, "700")
    assert over.status_code == 400
    assert "600.00" in over.json()["detail"]  # tells the cashier the remaining balance

    assert (await pay(client, owner_headers, fee_id, "0")).status_code == 422
    assert (await pay(client, owner_headers, fee_id, "-5")).status_code == 422

    fee = (await client.get(f"{API}/fees", params={"month": MONTH}, headers=owner_headers)).json()["items"][0]
    assert (fee["paid_amount"], fee["status"]) == ("400.00", "PARTIAL")  # untouched by the failures

    await pay(client, owner_headers, fee_id, "600")
    already_paid = await pay(client, owner_headers, fee_id, "1")
    assert already_paid.status_code == 400
    assert "fully paid" in already_paid.json()["detail"]


async def test_defaulters_lists_unpaid_and_optionally_partial_but_never_paid(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    month = today().strftime("%Y-%m")  # defaulters defaults to the current month
    batch_id = await create_batch(client, owner_headers, fee="1000")
    paid = await create_student(client, owner_headers, batch_id, "Paid Student")
    partial = await create_student(client, owner_headers, batch_id, "Partial Student")
    unpaid = await create_student(client, owner_headers, batch_id, "Unpaid Student")
    await generate_fees(client, owner_headers, batch_id, month)
    fees = await fee_ids_by_student(client, owner_headers, month)
    await pay(client, owner_headers, fees[paid], "1000")
    await pay(client, owner_headers, fees[partial], "300")

    default = (await client.get(f"{API}/fees/defaulters", headers=owner_headers)).json()
    assert [d["full_name"] for d in default["items"]] == ["Unpaid Student"]
    assert default["total"] == 1
    assert unpaid == default["items"][0]["student_id"]

    with_partial = (
        await client.get(f"{API}/fees/defaulters", params={"include_partial": True}, headers=owner_headers)
    ).json()
    assert [d["full_name"] for d in with_partial["items"]] == ["Partial Student", "Unpaid Student"]
    assert with_partial["items"][0]["balance"] == "700.00"


async def test_concurrent_payments_never_exceed_the_fee_total(
    client: httpx.AsyncClient, owner_headers: dict[str, str]
):
    fee_id = await _single_fee(client, owner_headers, total="1000")

    responses = await asyncio.gather(*[pay(client, owner_headers, fee_id, "300") for _ in range(5)])

    # Row lock serialises the payments: 3 x 300 fit into 1000, the other two overshoot.
    assert sorted(r.status_code for r in responses) == [200, 200, 200, 400, 400]
    fee = (await client.get(f"{API}/fees", params={"month": MONTH}, headers=owner_headers)).json()["items"][0]
    assert Decimal(fee["paid_amount"]) == Decimal("900.00")
    assert fee["status"] == "PARTIAL"
