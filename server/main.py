from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pydantic import BaseModel
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

def _month_to_quarter(month: str) -> Optional[str]:
    """'2025-04' -> 'Q2-2025' using QUARTER_MAP, or None if outside the mapped year."""
    for quarter, months in QUARTER_MAP.items():
        if month in months:
            return quarter
    return None


def _filtered_orders(warehouse, category, status, month) -> list:
    return filter_by_month(apply_filters(orders, warehouse, category, status), month)


@app.get("/api/reports/quarterly")
def get_quarterly_reports(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get quarterly performance reports (supports the global filters)"""
    quarters = {}
    for order in _filtered_orders(warehouse, category, status, month):
        quarter = _month_to_quarter(order.get('order_date', '')[:7])
        if not quarter:
            continue
        q = quarters.setdefault(quarter, {
            'quarter': quarter, 'total_orders': 0, 'total_revenue': 0,
            'delivered_orders': 0, 'avg_order_value': 0, 'fulfillment_rate': 0
        })
        q['total_orders'] += 1
        q['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            q['delivered_orders'] += 1

    for q in quarters.values():
        q['avg_order_value'] = round(q['total_revenue'] / q['total_orders'], 2)
        q['fulfillment_rate'] = round(q['delivered_orders'] / q['total_orders'] * 100, 1)
    return sorted(quarters.values(), key=lambda x: x['quarter'])


@app.get("/api/reports/monthly-trends")
def get_monthly_trends(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get month-over-month trends (supports the global filters)"""
    months = {}
    for order in _filtered_orders(warehouse, category, status, month):
        key = order.get('order_date', '')[:7]  # YYYY-MM
        if not key:
            continue
        m = months.setdefault(key, {'month': key, 'order_count': 0, 'revenue': 0, 'delivered_count': 0})
        m['order_count'] += 1
        m['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            m['delivered_count'] += 1
    return sorted(months.values(), key=lambda x: x['month'])

# ---------------------------------------------------------------------------
# Restocking: budget-based recommendations from demand forecasts
# ---------------------------------------------------------------------------

# Demand forecasts carry no price, and most forecast SKUs are not in inventory.json,
# so we keep a supplier price list + lead time here. Inventory unit_cost wins when the SKU exists.
SUPPLIER_CATALOG = {
    "WDG-001": {"unit_cost": 42.50, "lead_time_days": 10},
    "BRG-102": {"unit_cost": 65.00, "lead_time_days": 14},
    "GSK-203": {"unit_cost": 8.75, "lead_time_days": 7},
    "MTR-304": {"unit_cost": 480.00, "lead_time_days": 21},
    "FLT-405": {"unit_cost": 12.40, "lead_time_days": 5},
    "VLV-506": {"unit_cost": 95.00, "lead_time_days": 12},
    "PSU-501": {"unit_cost": 18.99, "lead_time_days": 7},
    "SNR-420": {"unit_cost": 34.00, "lead_time_days": 10},
    "CTL-330": {"unit_cost": 145.00, "lead_time_days": 18},
}
DEFAULT_SUPPLY = {"unit_cost": 50.00, "lead_time_days": 14}
TREND_RANK = {"increasing": 0, "stable": 1, "decreasing": 2}

submitted_restock_orders: List[dict] = []


class RestockRecommendation(BaseModel):
    sku: str
    name: str
    trend: str
    current_demand: int
    forecasted_demand: int
    quantity_on_hand: Optional[int] = None
    needed_quantity: int
    recommended_quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int


class RestockRecommendationResponse(BaseModel):
    budget: float
    total_cost: float
    remaining_budget: float
    max_useful_budget: float
    items: List[RestockRecommendation]


class RestockOrderLine(BaseModel):
    sku: str
    quantity: int


class CreateRestockOrderRequest(BaseModel):
    budget: float
    items: List[RestockOrderLine]


class RestockOrder(BaseModel):
    id: str
    order_number: str
    created_date: str
    budget: float
    total_cost: float
    lead_time_days: int
    expected_delivery: str
    status: str
    items: List[dict]


def _restock_candidates() -> List[dict]:
    """Demand forecasts turned into priced restock needs, highest priority first."""
    stock_by_sku = {}
    for item in inventory_items:
        stock_by_sku[item["sku"]] = stock_by_sku.get(item["sku"], 0) + item["quantity_on_hand"]
    cost_by_sku = {item["sku"]: item["unit_cost"] for item in inventory_items}

    candidates = []
    for f in demand_forecasts:
        supply = SUPPLIER_CATALOG.get(f["item_sku"], DEFAULT_SUPPLY)
        on_hand = stock_by_sku.get(f["item_sku"])
        # Need = next-period forecast minus what is already on the shelf (when we know it).
        needed = max(f["forecasted_demand"] - (on_hand or 0), 0)
        if needed == 0:
            continue
        growth = (f["forecasted_demand"] - f["current_demand"]) / f["current_demand"] if f["current_demand"] else 0
        candidates.append({
            "sku": f["item_sku"],
            "name": f["item_name"],
            "trend": f["trend"],
            "current_demand": f["current_demand"],
            "forecasted_demand": f["forecasted_demand"],
            "quantity_on_hand": on_hand,
            "needed_quantity": needed,
            "unit_cost": cost_by_sku.get(f["item_sku"], supply["unit_cost"]),
            "lead_time_days": supply["lead_time_days"],
            "_growth": growth,
        })
    # Rising demand first, then by growth rate, so the budget goes where stock-outs are likeliest.
    candidates.sort(key=lambda c: (TREND_RANK.get(c["trend"], 3), -c["_growth"]))
    return candidates


@app.get("/api/restocking/recommendations", response_model=RestockRecommendationResponse)
def get_restock_recommendations(budget: float = 0):
    """Greedy allocation of the budget over prioritized demand-forecast needs."""
    if budget < 0:
        raise HTTPException(status_code=400, detail="Budget must be >= 0")
    remaining = budget
    items = []
    candidates = _restock_candidates()
    for c in candidates:
        # Buy the full need if affordable, otherwise as many whole units as the budget allows.
        qty = min(c["needed_quantity"], int(remaining // c["unit_cost"]))
        if qty <= 0:
            continue
        line_total = round(qty * c["unit_cost"], 2)
        remaining -= line_total
        rec = {k: v for k, v in c.items() if not k.startswith("_")}
        rec.update(recommended_quantity=qty, line_total=line_total)
        items.append(rec)
    total = round(sum(i["line_total"] for i in items), 2)
    return {
        "budget": budget,
        "total_cost": total,
        "remaining_budget": round(budget - total, 2),
        "max_useful_budget": round(sum(c["needed_quantity"] * c["unit_cost"] for c in candidates), 2),
        "items": items,
    }


@app.get("/api/restocking/orders", response_model=List[RestockOrder])
def get_restock_orders():
    """Submitted restocking orders, newest first."""
    return list(reversed(submitted_restock_orders))


@app.post("/api/restocking/orders", response_model=RestockOrder, status_code=201)
def create_restock_order(request: CreateRestockOrderRequest):
    """Submit a restocking order. Prices are re-derived server-side, never trusted from the client."""
    from datetime import datetime, timedelta

    if not request.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")
    catalog = {c["sku"]: c for c in _restock_candidates()}
    lines = []
    for line in request.items:
        c = catalog.get(line.sku)
        if c is None:
            raise HTTPException(status_code=400, detail=f"Unknown or non-restockable SKU: {line.sku}")
        if line.quantity <= 0:
            raise HTTPException(status_code=400, detail=f"Quantity must be positive for {line.sku}")
        lines.append({
            "sku": c["sku"], "name": c["name"], "quantity": line.quantity,
            "unit_cost": c["unit_cost"], "line_total": round(line.quantity * c["unit_cost"], 2),
            "lead_time_days": c["lead_time_days"],
        })
    total = round(sum(l["line_total"] for l in lines), 2)
    if total > request.budget + 0.01:
        raise HTTPException(status_code=400, detail="Order total exceeds budget")
    # The order arrives when its slowest line arrives.
    lead = max(l["lead_time_days"] for l in lines)
    now = datetime.now()
    seq = len(submitted_restock_orders) + 1
    order = {
        "id": f"RST-{seq}",
        "order_number": f"RST-{now.year}-{seq:04d}",
        "created_date": now.isoformat(timespec="seconds"),
        "budget": request.budget,
        "total_cost": total,
        "lead_time_days": lead,
        "expected_delivery": (now + timedelta(days=lead)).isoformat(timespec="seconds"),
        "status": "Submitted",
        "items": lines,
    }
    submitted_restock_orders.append(order)
    return order

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
