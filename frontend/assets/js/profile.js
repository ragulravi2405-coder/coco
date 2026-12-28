/**
 * TerraLeaf EcoStore — Secure Customer Profile & Order History
 * Uses private customer_access_token (never exposes history by mobile number alone).
 */
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("profile-lookup-form");
  const tokenInput = document.getElementById("profile-access-token");
  const mobileInput = document.getElementById("profile-mobile");
  const resultEl = document.getElementById("profile-result");
  const clearBtn = document.getElementById("clear-saved-token");

  async function fetchProfile(accessToken, mobileNumber = "") {
    resultEl.innerHTML = `<div class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm text-success me-2"></div>Loading your orders...</div>`;
    try {
      const payload = { access_token: accessToken };
      if (mobileNumber) payload.mobile_number = mobileNumber;

      const data = await EcoAPI.request("/api/customers/profile", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      localStorage.setItem("terraleaf_customer_token", accessToken);
      const cust = data.customer || {};
      const orders = data.orders || [];

      resultEl.innerHTML = `
        <div class="eco-card mb-4">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
            <div>
              <span class="badge bg-success-subtle text-success rounded-pill mb-2"><i class="bi bi-shield-check me-1"></i>Verified Access</span>
              <h4 class="fw-bold mb-1">${EcoAPI.escapeHtml(cust.name || "Eco Customer")}</h4>
              <div class="text-muted small"><i class="bi bi-telephone me-1"></i>${EcoAPI.escapeHtml(cust.mobile_number || "")} · ${orders.length} order(s)</div>
            </div>
            <button type="button" class="btn btn-outline-secondary btn-sm" id="signout-profile-btn">
              <i class="bi bi-box-arrow-right me-1"></i>Clear Session
            </button>
          </div>
        </div>

        <h5 class="fw-bold mb-3">Your Previous Orders</h5>
        ${
          !orders.length
            ? `<div class="eco-card text-center text-muted py-4">No orders found yet.</div>`
            : `<div class="d-flex flex-column gap-3">
                ${orders
                  .map(
                    (o) => `
                  <div class="eco-card">
                    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3 pb-2 border-bottom">
                      <div>
                        <div class="fw-bold">${EcoAPI.escapeHtml(o.order_number)}</div>
                        <div class="small text-muted">${EcoAPI.formatDate(o.created_at)}</div>
                      </div>
                      <div class="d-flex gap-2 flex-wrap">
                        <span class="status-pill status-${EcoAPI.escapeHtml(o.order_status)}">Order: ${EcoAPI.escapeHtml(o.order_status)}</span>
                        <span class="status-pill status-${EcoAPI.escapeHtml(o.payment_status)}">Payment: ${EcoAPI.escapeHtml(o.payment_status)}</span>
                      </div>
                    </div>
                    <div class="mb-3">
                      ${(o.items || [])
                        .map(
                          (item) => `
                        <div class="d-flex justify-content-between small py-1">
                          <span>${EcoAPI.escapeHtml(item.product_name)} × ${item.quantity}</span>
                          <span class="fw-semibold">${EcoAPI.formatINR(item.line_total)}</span>
                        </div>`
                        )
                        .join("")}
                    </div>
                    <div class="d-flex justify-content-between align-items-center pt-2 border-top">
                      <span class="small text-muted">Method: ${o.payment_method === "razorpay" ? "Online (Razorpay)" : "WhatsApp / Manual"}</span>
                      <span class="fw-bold text-success fs-6">Total: ${EcoAPI.formatINR(o.final_total)}</span>
                    </div>
                  </div>`
                  )
                  .join("")}
              </div>`
        }
      `;

      document.getElementById("signout-profile-btn")?.addEventListener("click", () => {
        localStorage.removeItem("terraleaf_customer_token");
        tokenInput.value = "";
        resultEl.innerHTML = "";
        EcoAPI.showToast("Saved access key cleared from this browser.");
      });
    } catch (err) {
      resultEl.innerHTML = `<div class="alert alert-danger">${EcoAPI.escapeHtml(err.message)}</div>`;
    }
  }

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    const token = tokenInput.value.trim();
    const mobile = mobileInput.value.trim();
    if (!token) {
      EcoAPI.showToast("Please enter your Order Access Key.", "error");
      return;
    }
    fetchProfile(token, mobile);
  });

  clearBtn?.addEventListener("click", () => {
    localStorage.removeItem("terraleaf_customer_token");
    tokenInput.value = "";
    mobileInput.value = "";
    resultEl.innerHTML = "";
  });

  // Auto-load if user placed an order on this device
  const savedToken = localStorage.getItem("terraleaf_customer_token");
  if (savedToken && tokenInput) {
    tokenInput.value = savedToken;
    fetchProfile(savedToken);
  }
});
