const state = {
  products: [],
  cart: {}, // { productId: quantity }
  token: localStorage.getItem("cloudshop_token") || null,
  username: localStorage.getItem("cloudshop_user") || null,
  role: localStorage.getItem("cloudshop_role") || null,
};

function showToast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function updateTelemetry({ instance, cache, health }) {
  if (instance) document.getElementById("telemetry-instance").textContent = instance;
  if (cache) document.getElementById("telemetry-cache").textContent = cache;
  if (health) document.getElementById("telemetry-health").textContent = health;
}

function updateAuthUI() {
  const guestEl = document.getElementById("auth-guest");
  const userEl = document.getElementById("auth-user");
  const adminPanel = document.getElementById("admin-panel");

  if (state.token && state.username) {
    guestEl.classList.add("hidden");
    userEl.classList.remove("hidden");
    document.getElementById("current-user").textContent = state.username;
    document.getElementById("current-role").textContent = state.role;
    adminPanel.classList.toggle("hidden", state.role !== "admin");
  } else {
    guestEl.classList.remove("hidden");
    userEl.classList.add("hidden");
    adminPanel.classList.add("hidden");
  }
  renderCart();
}

async function checkHealth() {
  try {
    const res = await fetch("/api/health", { cache: "no-store" });
    const data = await res.json();
    updateTelemetry({
      instance: data.served_by,
      health: `${data.database.toUpperCase()} (${data.status})`,
    });
  } catch {
    updateTelemetry({ health: "UNREACHABLE" });
  }
}

async function loadProducts() {
  try {
    const res = await fetch("/api/products", { cache: "no-store" });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Failed to load products");
    }
    const data = await res.json();
    state.products = data.products;
    updateTelemetry({ instance: data.served_by, cache: data.cache });
    renderProducts();
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderProducts() {
  const grid = document.getElementById("product-grid");
  document.getElementById("catalog-count").textContent = `${state.products.length} items`;

  grid.innerHTML = state.products
    .map((p) => {
      const stockClass = p.stock === 0 ? "out" : p.stock <= 5 ? "low" : "";
      const stockLabel = p.stock === 0 ? "Out of stock" : `${p.stock} in stock`;
      return `
        <article class="card product-card">
          <div>
            <span class="product-tag">${escapeHtml(p.category)}</span>
            <h3>${escapeHtml(p.name)}</h3>
            <p class="product-desc">${escapeHtml(p.description)}</p>
          </div>
          <div>
            <div class="product-meta">
              <span class="price">$${Number(p.price).toFixed(2)}</span>
              <span class="stock ${stockClass}">${stockLabel}</span>
            </div>
            <button
              class="btn btn-primary full-width"
              style="margin-top: 0.7rem"
              onclick="addToCart(${p.id})"
              ${p.stock === 0 ? "disabled" : ""}
            >
              Add to Cart
            </button>
          </div>
        </article>
      `;
    })
    .join("");
}

function addToCart(productId) {
  const product = state.products.find((p) => p.id === productId);
  if (!product) return;
  const current = state.cart[productId] || 0;
  if (current >= product.stock) {
    showToast("Cannot exceed available stock.", true);
    return;
  }
  state.cart[productId] = current + 1;
  renderCart();
}

function changeCartQty(productId, delta) {
  const next = (state.cart[productId] || 0) + delta;
  if (next <= 0) {
    delete state.cart[productId];
  } else {
    const product = state.products.find((p) => p.id === productId);
    if (product && next > product.stock) {
      showToast("Reached stock limit.", true);
      return;
    }
    state.cart[productId] = next;
  }
  renderCart();
}

function renderCart() {
  const container = document.getElementById("cart-items");
  const entries = Object.entries(state.cart);
  let total = 0;
  let count = 0;

  if (entries.length === 0) {
    container.innerHTML = `<p class="muted">Your cart is empty.</p>`;
  } else {
    container.innerHTML = entries
      .map(([idStr, qty]) => {
        const product = state.products.find((p) => p.id === Number(idStr));
        if (!product) return "";
        count += qty;
        total += Number(product.price) * qty;
        return `
          <div class="cart-item">
            <div>
              <strong>${escapeHtml(product.name)}</strong>
              <div class="muted">$${Number(product.price).toFixed(2)} each</div>
            </div>
            <div class="cart-actions">
              <button class="qty-btn" onclick="changeCartQty(${product.id}, -1)">-</button>
              <span>${qty}</span>
              <button class="qty-btn" onclick="changeCartQty(${product.id}, 1)">+</button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  document.getElementById("cart-count").textContent = String(count);
  document.getElementById("cart-total").textContent = `$${total.toFixed(2)}`;
  document.getElementById("checkout-btn").disabled = count === 0;
}

async function quickLogin(username, password) {
  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Login failed");

    state.token = data.access_token;
    state.username = data.username;
    state.role = data.role;
    localStorage.setItem("cloudshop_token", state.token);
    localStorage.setItem("cloudshop_user", state.username);
    localStorage.setItem("cloudshop_role", state.role);

    updateTelemetry({ instance: data.served_by });
    updateAuthUI();
    showToast(`Signed in as ${data.username} (${data.role})`);
    await loadOrders();
  } catch (err) {
    showToast(err.message, true);
  }
}

function logout() {
  state.token = null;
  state.username = null;
  state.role = null;
  localStorage.removeItem("cloudshop_token");
  localStorage.removeItem("cloudshop_user");
  localStorage.removeItem("cloudshop_role");
  updateAuthUI();
  document.getElementById("orders-list").innerHTML = `<p class="muted">Sign in to view persisted orders.</p>`;
  showToast("Signed out.");
}

async function checkout() {
  if (!state.token) {
    showToast("Please sign in as Customer or Admin before placing an order.", true);
    return;
  }
  const items = Object.entries(state.cart).map(([product_id, quantity]) => ({
    product_id: Number(product_id),
    quantity,
  }));

  try {
    const res = await fetch("/api/orders", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${state.token}`,
      },
      body: JSON.stringify({ items }),
    });
    // 1. wait for backend return results
    const data = await res.json();
    // if not ok, throw error
    if (!res.ok) throw new Error(data.detail || "Checkout failed");

    // 2. resest cart and update UI
    state.cart = {};
    updateTelemetry({ instance: data.served_by });
    showToast(`Order #${data.order.id} confirmed by ${data.served_by}!`);
    // render cart UI
    renderCart();
    // load products and orders
    await loadProducts();
    await loadOrders();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadOrders() {
  const listEl = document.getElementById("orders-list");
  if (!state.token) {
    listEl.innerHTML = `<p class="muted">Sign in to view persisted orders.</p>`;
    return;
  }
  try {
    const res = await fetch("/api/orders", {
      headers: { Authorization: `Bearer ${state.token}` },
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Unable to load orders");

    updateTelemetry({ instance: data.served_by });
    if (data.orders.length === 0) {
      listEl.innerHTML = `<p class="muted">No orders yet. Place one above!</p>`;
      return;
    }

    listEl.innerHTML = data.orders
      .map(
        (o) => `
        <div class="order-card">
          <div class="order-top">
            <span>Order #${o.id} (${escapeHtml(o.username)})</span>
            <span>$${Number(o.total_amount).toFixed(2)}</span>
          </div>
          <div class="order-meta">
            ${o.items.map((i) => `${i.quantity}× ${escapeHtml(i.product_name)}`).join(", ")}
          </div>
          <div class="order-meta">
            Status: ${escapeHtml(o.status)} · Handled by: ${escapeHtml(o.served_by)}
          </div>
        </div>
      `
      )
      .join("");
  } catch (err) {
    listEl.innerHTML = `<p class="muted">${escapeHtml(err.message)}</p>`;
  }
}

document.getElementById("refresh-btn").addEventListener("click", async () => {
  await loadProducts();
});

document.getElementById("admin-product-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.token || state.role !== "admin") {
    showToast("Admin role required.", true);
    return;
  }
  const payload = {
    name: document.getElementById("prod-name").value.trim(),
    category: document.getElementById("prod-category").value.trim(),
    price: Number(document.getElementById("prod-price").value),
    stock: Number(document.getElementById("prod-stock").value),
    description: document.getElementById("prod-desc").value.trim(),
  };

  try {
    const res = await fetch("/api/admin/products", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${state.token}`,
      },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Failed to create product");

    e.target.reset();
    showToast(`Added "${data.product.name}" via ${data.served_by}`);
    await loadProducts();
  } catch (err) {
    showToast(err.message, true);
  }
});

// Initialize storefront
updateAuthUI();
checkHealth();
loadProducts();
if (state.token) {
  loadOrders();
}

