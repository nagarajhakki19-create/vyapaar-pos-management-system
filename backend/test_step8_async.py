"""
test_step8_async.py — Step 8 tests using httpx.AsyncClient
===========================================================
Avoids TestClient blocking issues by using asyncio directly.
Run from backend/ directory:
  .venv\Scripts\python.exe test_step8_async.py
"""
import os, sys, uuid, asyncio
sys.path.insert(0, '.')

os.environ["DATABASE_URL"] = "sqlite://"

from sqlalchemy import create_engine, event as sa_event
from sqlalchemy.orm import sessionmaker

TEST_ENGINE = create_engine("sqlite://", connect_args={"check_same_thread": False})

@sa_event.listens_for(TEST_ENGINE, "connect")
def _fk(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")

import app.database as _db
_db.engine        = TEST_ENGINE
_db.SessionLocal  = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)

from app.models import Base
Base.metadata.create_all(bind=TEST_ENGINE)

# Patch lifespan to no-op
from contextlib import asynccontextmanager

@asynccontextmanager
async def _noop_lifespan(app):
    yield

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import products, sales, health as health_router, inventory as inventory_router

test_app = FastAPI(lifespan=_noop_lifespan)
test_app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
test_app.include_router(health_router.router)
test_app.include_router(products.router)
test_app.include_router(sales.router)
test_app.include_router(inventory_router.router)

import httpx

PASS = []
FAIL = []

def ok(name, detail=""):
    PASS.append(name)
    print(f"  PASS {name}" + (f" - {detail}" if detail else ""))

def fail(name, detail=""):
    FAIL.append(name)
    print(f"  FAIL {name}" + (f" - {detail}" if detail else ""))

def section(title):
    print(f"\n{'='*55}\n  {title}\n{'='*55}")

async def run_tests():
    state = {}
    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        print("AsyncClient started OK")

        # T1
        section("T1 - Add a product")
        uniq = uuid.uuid4().hex[:8]
        r = await client.post("/api/products/", json={
            "name": f"Test Widget {uniq}", "sku": f"TW-{uniq}",
            "category": "Test Category", "description": "Automated test",
            "price": 99.99, "cost_price": 55.00,
            "quantity": 50, "low_stock_threshold": 10, "unit": "pcs",
        })
        print(f"  POST /api/products/ -> {r.status_code}")
        if r.status_code == 201:
            p = r.json()
            state.update({"pid": p["id"], "pname": p["name"], "sku": p["sku"], "qty0": p["quantity"]})
            ok("T1", f"id={p['id']} sku={p['sku']} qty={p['quantity']}")
        else:
            fail("T1", r.text[:200])

        # T2
        section("T2 - Edit a product")
        if "pid" in state:
            r = await client.put(f"/api/products/{state['pid']}", json={
                "name": state["pname"] + " edited",
                "price": 109.50, "cost_price": 60.00,
                "quantity": state["qty0"], "low_stock_threshold": 8,
            })
            print(f"  PUT /api/products/{state['pid']} -> {r.status_code}")
            if r.status_code == 200:
                p = r.json()
                if p["price"] == 109.50 and p.get("low_stock_threshold") == 8:
                    ok("T2", f"price={p['price']} threshold={p.get('low_stock_threshold')}")
                else:
                    fail("T2", f"unexpected: {p}")
            else:
                fail("T2", r.text[:100])
        else:
            fail("T2", "no product")

        # T3
        section("T3 - Search products")
        r1 = await client.get(f"/api/products/search?q={state.get('pname','')[:8]}")
        r2 = await client.get(f"/api/products/search?q={state.get('sku','')[:6]}")
        print(f"  search by name -> {r1.status_code}, by sku -> {r2.status_code}")
        if r1.status_code == 200 and r2.status_code == 200:
            h1 = [x for x in r1.json() if x["id"] == state.get("pid")]
            h2 = [x for x in r2.json() if x["id"] == state.get("pid")]
            if h1 and h2:
                ok("T3", "found by name and sku")
            else:
                fail("T3", f"name_hits={len(h1)} sku_hits={len(h2)}")
        else:
            fail("T3", "bad status")

        # T4
        section("T4 - Add stock via inventory adjustment")
        pid = state.get("pid")
        if pid:
            r = await client.post("/api/inventory/adjustments", json={
                "product_id": pid, "adjustment_type": "add",
                "quantity": 20, "reason": "Test restock",
            })
            print(f"  POST /api/inventory/adjustments (add 20) -> {r.status_code}")
            if r.status_code == 201:
                mv = r.json()
                rp = await client.get(f"/api/products/{pid}")
                new_qty = rp.json()["quantity"]
                expected = state["qty0"] + 20
                if new_qty == expected and mv.get("movement_type") == "adjustment_in":
                    state["qty1"] = new_qty
                    ok("T4", f"qty {state['qty0']} -> {new_qty} movement_type={mv['movement_type']}")
                else:
                    fail("T4", f"qty={new_qty} expected={expected} mv={mv.get('movement_type')}")
            else:
                fail("T4", r.text[:100])
        else:
            fail("T4", "no product")

        # T5
        section("T5 - Reduce stock")
        if pid:
            r = await client.post("/api/inventory/adjustments", json={
                "product_id": pid, "adjustment_type": "reduce",
                "quantity": 5, "reason": "Test damage",
            })
            print(f"  POST /api/inventory/adjustments (reduce 5) -> {r.status_code}")
            if r.status_code == 201:
                mv = r.json()
                rp = await client.get(f"/api/products/{pid}")
                new_qty = rp.json()["quantity"]
                expected = state.get("qty1", state["qty0"] + 20) - 5
                if new_qty == expected and mv.get("movement_type") == "adjustment_out":
                    state["qty2"] = new_qty
                    ok("T5", f"qty reduced to {new_qty}")
                else:
                    fail("T5", f"qty={new_qty} expected={expected} mv={mv.get('movement_type')}")
            else:
                fail("T5", r.text[:100])
        else:
            fail("T5", "no product")

        # T6
        section("T6 - Reject negative stock adjustment")
        if pid:
            cur = state.get("qty2", 65)
            r = await client.post("/api/inventory/adjustments", json={
                "product_id": pid, "adjustment_type": "reduce",
                "quantity": cur + 9999, "reason": "Should fail",
            })
            print(f"  POST reduce {cur+9999} from {cur} -> {r.status_code}")
            if r.status_code == 409:
                ok("T6", "correctly returned 409 Conflict")
            else:
                fail("T6", f"expected 409 got {r.status_code}")
        else:
            fail("T6", "no product")

        # T7
        section("T7 - Stock movement history")
        if pid:
            r = await client.get(f"/api/inventory/movements?product_id={pid}")
            print(f"  GET /api/inventory/movements?product_id={pid} -> {r.status_code}")
            if r.status_code == 200:
                mvs = r.json()
                types = [m.get("movement_type") for m in mvs]
                in_ok  = all(m.get("quantity_change", 0) > 0 for m in mvs if m.get("movement_type") == "adjustment_in")
                out_ok = all(m.get("quantity_change", 0) < 0 for m in mvs if m.get("movement_type") == "adjustment_out")
                if "adjustment_in" in types and "adjustment_out" in types and in_ok and out_ok:
                    ok("T7", f"{len(mvs)} movements, signs correct")
                else:
                    fail("T7", f"types={types} in_ok={in_ok} out_ok={out_ok}")
            else:
                fail("T7", r.text[:100])
        else:
            fail("T7", "no product")

        # T8
        section("T8 - Low-stock alerts in inventory summary")
        uniq2 = uuid.uuid4().hex[:8]
        await client.post("/api/products/", json={
            "name": f"LowStock {uniq2}", "sku": f"LS-{uniq2}",
            "price": 10.0, "quantity": 3, "low_stock_threshold": 5,
        })
        r = await client.get("/api/inventory/summary")
        print(f"  GET /api/inventory/summary -> {r.status_code}")
        if r.status_code == 200:
            s = r.json()
            print(f"  {s}")
            keys_ok = all(k in s for k in ["total_products","total_stock_units","low_stock_count","out_of_stock","total_stock_value"])
            if keys_ok and s["total_products"] > 0 and s["low_stock_count"] > 0:
                ok("T8", f"total={s['total_products']} low={s['low_stock_count']} out={s['out_of_stock']}")
            else:
                fail("T8", f"keys_ok={keys_ok} data={s}")
        else:
            fail("T8", r.text[:100])

        # T9
        section("T9 - POS sale reduces stock")
        if pid:
            rp = await client.get(f"/api/products/{pid}")
            qty_before = rp.json()["quantity"]
            idem = f"test-step8-{uuid.uuid4().hex}"
            r = await client.post("/api/sales/checkout", json={
                "items": [{"product_id": pid, "quantity": 2}],
                "discount": 0, "payment_method": "Cash", "idempotency_key": idem,
            })
            print(f"  POST /api/sales/checkout -> {r.status_code}")
            if r.status_code == 201:
                sale = r.json()
                rp2 = await client.get(f"/api/products/{pid}")
                qty_after = rp2.json()["quantity"]
                if qty_after == qty_before - 2:
                    ok("T9", f"stock {qty_before} -> {qty_after}, sale_id={sale['id']}")
                    rm = await client.get(f"/api/inventory/movements?product_id={pid}&limit=10")
                    if rm.status_code == 200:
                        sale_mvs = [m for m in rm.json() if m.get("movement_type") == "sale"]
                        if sale_mvs:
                            ok("T9b", f"sale movement qty_change={sale_mvs[0].get('quantity_change')}")
                        else:
                            fail("T9b", "no movement_type='sale' found")
                else:
                    fail("T9", f"qty_before={qty_before} after={qty_after} expected {qty_before-2}")
            else:
                fail("T9", r.text[:200])
        else:
            fail("T9", "no product")

        # T10
        section("T10 - Cleanup")
        ok("T10", "in-memory DB auto-destroyed on process exit")

asyncio.run(run_tests())

section("RESULTS")
total = len(PASS) + len(FAIL)
print(f"\n  Passed: {len(PASS)}/{total}")
if FAIL:
    print(f"  Failed: {FAIL}")
else:
    print("  All tests passed!")

sys.exit(0 if not FAIL else 1)
