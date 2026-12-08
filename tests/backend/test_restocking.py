"""Tests for the budget-based restocking endpoints."""
import main


def setup_function():
    main.submitted_restock_orders.clear()


def test_recommendations_respect_budget(client):
    data = client.get("/api/restocking/recommendations?budget=5000").json()
    assert data["total_cost"] <= 5000
    assert data["remaining_budget"] == round(5000 - data["total_cost"], 2)
    assert all(i["recommended_quantity"] <= i["needed_quantity"] for i in data["items"])


def test_recommendations_prioritize_increasing_demand(client):
    items = client.get("/api/restocking/recommendations?budget=1000000").json()["items"]
    trends = [i["trend"] for i in items]
    assert trends == sorted(trends, key=lambda t: main.TREND_RANK[t])


def test_zero_budget_returns_nothing(client):
    assert client.get("/api/restocking/recommendations?budget=0").json()["items"] == []


def test_negative_budget_rejected(client):
    assert client.get("/api/restocking/recommendations?budget=-1").status_code == 400


def test_place_order_and_list(client):
    rec = client.get("/api/restocking/recommendations?budget=3000").json()
    body = {"budget": 3000, "items": [{"sku": i["sku"], "quantity": i["recommended_quantity"]} for i in rec["items"]]}
    r = client.post("/api/restocking/orders", json=body)
    assert r.status_code == 201
    order = r.json()
    assert order["total_cost"] == rec["total_cost"]
    assert order["lead_time_days"] == max(i["lead_time_days"] for i in rec["items"])
    assert client.get("/api/restocking/orders").json()[0]["id"] == order["id"]


def test_order_over_budget_rejected(client):
    r = client.post("/api/restocking/orders", json={"budget": 10, "items": [{"sku": "MTR-304", "quantity": 5}]})
    assert r.status_code == 400


def test_unknown_sku_rejected(client):
    r = client.post("/api/restocking/orders", json={"budget": 1000, "items": [{"sku": "NOPE", "quantity": 1}]})
    assert r.status_code == 400
