import base64
import hashlib
import hmac
import json
import logging
import os
import time
from typing import Dict, List, Optional

import psycopg2
from psycopg2.extras import RealDictCursor
import redis
from fastapi import Depends, FastAPI, Header, HTTPException, Response, status
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Structured JSON logging to stdout (cloud-native observability pattern)
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("cloudshop")


def log_event(event: str, **fields) -> None:
    payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "instance": INSTANCE_ID,
        "event": event,
        **fields,
    }
    logger.info(json.dumps(payload))


# ---------------------------------------------------------------------------
# Configuration (injected via environment variables / .env)
# ---------------------------------------------------------------------------
INSTANCE_ID = os.getenv("INSTANCE_ID", "backend-local")
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "cloudshop")
DB_USER = os.getenv("DB_USER", "cloudshop_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "change_me_local_dev_password")

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "change_me_local_redis_password")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "30"))

AUTH_SECRET = os.getenv("AUTH_SECRET", "change_me_local_auth_secret_key_32chars")
DEMO_USERS = {
    "customer": {
        "password": os.getenv("DEMO_CUSTOMER_PASSWORD", "customer123"),
        "role": "customer",
    },
    "admin": {
        "password": os.getenv("DEMO_ADMIN_PASSWORD", "admin123"),
        "role": "admin",
    },
}

PRODUCTS_CACHE_KEY = "cloudshop:products:all"

app = FastAPI(title="CloudShop E-Commerce Prototype API", version="1.0.0")


# ---------------------------------------------------------------------------
# Database & Cache Helpers
# ---------------------------------------------------------------------------
def get_db_connection():
    try:
        return psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            connect_timeout=3,
        )
    except psycopg2.Error as exc:
        log_event("db_connection_error", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is temporarily unavailable. Please retry shortly.",
        )


def get_redis_client() -> redis.Redis:
    return redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


# ---------------------------------------------------------------------------
# Simplified HMAC Bearer Token Authentication & RBAC (Prototype Control)
# ---------------------------------------------------------------------------
def create_token(username: str, role: str) -> str:
    payload = {
        "sub": username,
        "role": role,
        "exp": int(time.time()) + 7200,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8")
    sig = hmac.new(AUTH_SECRET.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def verify_token(authorization: Optional[str] = Header(default=None)) -> Dict[str, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        encoded, sig = token.split(".", 1)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token format")

    expected_sig = hmac.new(
        AUTH_SECRET.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature")

    try:
        payload = json.loads(base64.urlsafe_b64decode(encoded.encode("utf-8")).decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token payload")

    if payload.get("exp", 0) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")

    return {"username": payload["sub"], "role": payload["role"]}


def require_admin(user: Dict[str, str] = Depends(verify_token)) -> Dict[str, str]:
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required for this action",
        )
    return user


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=1, max_length=120)


class OrderItemRequest(BaseModel):
    product_id: int = Field(..., ge=1)
    quantity: int = Field(..., ge=1, le=50)


class CreateOrderRequest(BaseModel):
    items: List[OrderItemRequest] = Field(..., min_length=1)


class CreateProductRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    description: str = Field(..., min_length=5, max_length=500)
    price: float = Field(..., gt=0)
    stock: int = Field(..., ge=0, le=10000)
    image_tag: str = Field(default="box", max_length=40)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health_check(response: Response):
    db_status = "up"
    redis_status = "up"

    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            connect_timeout=2,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
        conn.close()
    except Exception:
        db_status = "down"

    try:
        r = get_redis_client()
        r.ping()
    except Exception:
        redis_status = "down"

    response.headers["X-Served-By"] = INSTANCE_ID
    return {
        "status": "ok" if db_status == "up" else "degraded",
        "served_by": INSTANCE_ID,
        "database": db_status,
        "cache": redis_status,
    }


@app.post("/api/auth/login")
def login(body: LoginRequest, response: Response):
    record = DEMO_USERS.get(body.username)
    if not record or not hmac.compare_digest(body.password, record["password"]):
        log_event("auth_failed", username=body.username)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_token(body.username, record["role"])
    log_event("auth_success", username=body.username, role=record["role"])
    response.headers["X-Served-By"] = INSTANCE_ID
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": body.username,
        "role": record["role"],
        "served_by": INSTANCE_ID,
    }


@app.get("/api/products")
def list_products(response: Response):
    cache_status = "MISS"
    r = get_redis_client()

    # 1. Cache-aside lookup in Redis
    try:
        cached = r.get(PRODUCTS_CACHE_KEY)
        if cached:
            products = json.loads(cached)
            cache_status = "HIT"
            response.headers["X-Served-By"] = INSTANCE_ID
            response.headers["X-Cache"] = cache_status
            log_event("products_fetched", cache=cache_status, count=len(products))
            return {
                "served_by": INSTANCE_ID,
                "cache": cache_status,
                "products": products,
            }
    except Exception as exc:
        cache_status = "UNAVAILABLE"
        log_event("redis_read_error", error=str(exc))

    # 2. Fallback to PostgreSQL
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, name, category, description, price::float AS price, stock, image_tag
                FROM products
                ORDER BY id ASC;
                """
            )
            products = [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()

    # 3. Populate Redis cache on miss
    # When cache miss, populate Redis cache with products from PostgreSQL
    if cache_status == "MISS":
        try:
            r.setex(PRODUCTS_CACHE_KEY, CACHE_TTL_SECONDS, json.dumps(products))
        except Exception as exc:
            log_event("redis_write_error", error=str(exc))

    response.headers["X-Served-By"] = INSTANCE_ID
    response.headers["X-Cache"] = cache_status
    log_event("products_fetched", cache=cache_status, count=len(products))
    return {
        "served_by": INSTANCE_ID,
        "cache": cache_status,
        "products": products,
    }


@app.post("/api/orders", status_code=status.HTTP_201_CREATED)
def create_order(
    body: CreateOrderRequest,
    response: Response,
    user: Dict[str, str] = Depends(verify_token),
):
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                line_items = []
                total_amount = 0.0
                # 1. update product stock
                for item in body.items:
                    cur.execute(
                        """
                        UPDATE products
                        SET stock = stock - %s
                        WHERE id = %s AND stock >= %s
                        RETURNING id, name, price::float AS price, stock;
                        """,
                        (item.quantity, item.product_id, item.quantity),
                    )
                    updated = cur.fetchone()
                    if not updated:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Product #{item.product_id} not found or insufficient stock",
                        )
                    subtotal = round(updated["price"] * item.quantity, 2)
                    total_amount = round(total_amount + subtotal, 2)
                    line_items.append(
                        {
                            "product_id": updated["id"],
                            "product_name": updated["name"],
                            "quantity": item.quantity,
                            "unit_price": updated["price"],
                        }
                    )
                # 2. Insert the order into the orders table
                cur.execute(
                    """
                    INSERT INTO orders (username, total_amount, status, served_by)
                    VALUES (%s, %s, 'CONFIRMED', %s)
                    RETURNING id, username, total_amount::float AS total_amount, status, served_by, created_at;
                    """,
                    (user["username"], total_amount, INSTANCE_ID),
                )
                order_row = dict(cur.fetchone())
                order_row["created_at"] = order_row["created_at"].isoformat()

                for li in line_items:
                    cur.execute(
                        """
                        INSERT INTO order_items (order_id, product_id, product_name, quantity, unit_price)
                        VALUES (%s, %s, %s, %s, %s);
                        """,
                        (
                            order_row["id"],
                            li["product_id"],
                            li["product_name"],
                            li["quantity"],
                            li["unit_price"],
                        ),
                    )
                order_row["items"] = line_items
    finally:
        conn.close()

    # 3. delete redis cache because inventory changed
    try:
        get_redis_client().delete(PRODUCTS_CACHE_KEY)
    except Exception as exc:
        log_event("redis_invalidate_error", error=str(exc))

    log_event(
        "order_created",
        order_id=order_row["id"],
        username=user["username"],
        total=order_row["total_amount"],
    )
    response.headers["X-Served-By"] = INSTANCE_ID
    return {"served_by": INSTANCE_ID, "order": order_row}


@app.get("/api/orders")
def list_orders(response: Response, user: Dict[str, str] = Depends(verify_token)):
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if user["role"] == "admin":
                cur.execute(
                    """
                    SELECT id, username, total_amount::float AS total_amount, status, served_by, created_at
                    FROM orders
                    ORDER BY created_at DESC
                    LIMIT 30;
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT id, username, total_amount::float AS total_amount, status, served_by, created_at
                    FROM orders
                    WHERE username = %s
                    ORDER BY created_at DESC
                    LIMIT 30;
                    """,
                    (user["username"],),
                )
            orders = [dict(row) for row in cur.fetchall()]

            for order in orders:
                order["created_at"] = order["created_at"].isoformat()
                cur.execute(
                    """
                    SELECT product_id, product_name, quantity, unit_price::float AS unit_price
                    FROM order_items
                    WHERE order_id = %s;
                    """,
                    (order["id"],),
                )
                order["items"] = [dict(i) for i in cur.fetchall()]
    finally:
        conn.close()

    response.headers["X-Served-By"] = INSTANCE_ID
    return {"served_by": INSTANCE_ID, "orders": orders}


@app.post("/api/admin/products", status_code=status.HTTP_201_CREATED)
def admin_create_product(
    body: CreateProductRequest,
    response: Response,
    admin: Dict[str, str] = Depends(require_admin),
):
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    INSERT INTO products (name, category, description, price, stock, image_tag)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id, name, category, description, price::float AS price, stock, image_tag;
                    """,
                    (body.name, body.category, body.description, body.price, body.stock, body.image_tag),
                )
                product = dict(cur.fetchone())
    finally:
        conn.close()

    try:
        get_redis_client().delete(PRODUCTS_CACHE_KEY)
    except Exception as exc:
        log_event("redis_invalidate_error", error=str(exc))

    log_event("product_created", admin=admin["username"], product_id=product["id"])
    response.headers["X-Served-By"] = INSTANCE_ID
    return {"served_by": INSTANCE_ID, "product": product}

