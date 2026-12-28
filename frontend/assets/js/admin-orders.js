/**
 * TerraLeaf EcoStore — Admin Order Management
 */
document.addEventListener("DOMContentLoaded", async () => {
  const me = await AdminAuth.requireAuth();
  if (!me) return;

  const tbody = document.getElementById("admin-orders-tbody");
  const searchInput = document.getElementById("order-search");
  const statusFilter = document.getElementById("order-status-filter");
  const payFilter = document.getElementById("payment-status-filter");
  const dateFrom = document.getElementById("order-date-from");
  const dateTo = document.getElementById("order-date-to");
  const detailModal = new bootstrap.Modal(document.getElementById("orderDetailModal"));

  let currentOrderId = null;

  async function loadOrders() {
    const qs = new URLSearchParams();
    if (searchInput.value.trim()) qs.set("search", searchInput.value.trim());
    if (statusFilter.value !== "all") qs.set("order_status", statusFilter.value);
    if (payFilter.value !== "all") qs.set("payment_status", payFilter.value);
    if (dateFrom.value) qs.set("date_from", dateFrom.value);
    if (dateTo.value) qs.set("date_to", dateTo.value);

    try {
      const res = await AdminAuth.request(`/api/admin/orders?${qs.toString()}`);
      const orders = res.items || [];
      if (!orders.length) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-center text-muted py-4">No orders match your filters.</td></tr>`;
        return;
      }

      tbody.innerHTML = orders
        .map(
          (o) => `
        <tr>
          <td class="fw-bold">${EcoAPI.escapeHtml(o.order_number)}</td>
          <td>
            <div class="fw-semibold">${EcoAPI.escapeHtml(o.customer_name)}</div>
            <div class="small text-muted">${EcoAPI.escapeHtml(o.mobile_number)}</div>
          </td>
          <td class="small">
            ${(o.items || []).map((i) => `${EcoAPI.escapeHtml(i.product_name)} × ${i.quantity}`).join("<br>")}
          </td>
          <td class="fw-bold text-success">${EcoAPI.formatINR(o.final_total)}</td>
          <td class="small">${o.payment_method === "razorpay" ? "Razorpay" : "WhatsApp / Manual"}</td>
          <td><span class="status-pill status-${EcoAPI.escapeHtml(o.payment_status)}">${EcoAPI.escapeHtml(o.payment_status)}</span></td>
          <td><span class="status-pill status-${EcoAPI.escapeHtml(o.order_status)}">${EcoAPI.escapeHtml(o.order_status)}</span></td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-success" onclick="openOrderDetail('${o.id}')">Manage</button>
          </td>
        </tr>`
        )
        .join("");
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  }

  window.openOrderDetail = async function (orderId) {
    currentOrderId = orderId;
    try {
      const res = await AdminAuth.request(`/api/admin/orders/${orderId}`);
      const o = res.order;
      const addr = o.shipping_address || {};

      document.getElementById("modal-order-number").textContent = o.order_number;
      document.getElementById("modal-order-body").innerHTML = `
        <div class="row g-3 mb-3">
          <div class="col-md-6">
            <div class="small text-muted">Customer</div>
            <div class="fw-bold">${EcoAPI.escapeHtml(o.customer_name)}</div>
            <div class="small">${EcoAPI.escapeHtml(o.mobile_number)}</div>
          </div>
          <div class="col-md-6">
            <div class="small text-muted">Delivery Address</div>
            <div class="small">
              ${EcoAPI.escapeHtml(addr.address_line || "")}<br>
              ${addr.landmark ? EcoAPI.escapeHtml(addr.landmark) + "<br>" : ""}
              ${EcoAPI.escapeHtml(addr.city || "")}, ${EcoAPI.escapeHtml(addr.state || "")} - ${EcoAPI.escapeHtml(addr.pin_code || "")}
            </div>
          </div>
        </div>
        <div class="table-responsive mb-3">
          <table class="table table-sm align-middle">
            <thead><tr><th>Product (Snapshot)</th><th>Qty</th><th>Unit Price</th><th class="text-end">Total</th></tr></thead>
            <tbody>
              ${(o.items || [])
                .map(
                  (i) => `<tr>
                    <td>${EcoAPI.escapeHtml(i.product_name)}</td>
                    <td>${i.quantity}</td>
                    <td>${EcoAPI.formatINR(i.unit_price)}</td>
                    <td class="text-end fw-semibold">${EcoAPI.formatINR(i.line_total)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
        <div class="d-flex justify-content-between fw-bold border-top pt-2 mb-3">
          <span>Final Total (incl. ₹${o.shipping_charge || 0} shipping)</span>
          <span class="text-success">${EcoAPI.formatINR(o.final_total)}</span>
        </div>
        <div class="row g-3">
          <div class="col-md-6">
            <label class="form-label small fw-bold">Update Order Status</label>
            <div class="input-group">
              <select id="upd-order-status" class="form-select">
                ${["pending", "confirmed", "processing", "shipped", "delivered", "cancelled"]
                  .map((s) => `<option value="${s}" ${o.order_status === s ? "selected" : ""}>${s.toUpperCase()}</option>`)
                  .join("")}
              </select>
              <button class="btn btn-success" type="button" id="save-order-status-btn">Save</button>
            </div>
          </div>
          <div class="col-md-6">
            <label class="form-label small fw-bold">Update Payment Status (Manual Verification)</label>
            <div class="input-group">
              <select id="upd-payment-status" class="form-select">
                ${["pending", "paid", "failed", "refunded"]
                  .map((s) => `<option value="${s}" ${o.payment_status === s ? "selected" : ""}>${s.toUpperCase()}</option>`)
                  .join("")}
              </select>
              <button class="btn btn-outline-success" type="button" id="save-payment-status-btn">Save</button>
            </div>
          </div>
        </div>
      `;

      document.getElementById("save-order-status-btn").addEventListener("click", async () => {
        const nextStatus = document.getElementById("upd-order-status").value;
        try {
          await AdminAuth.request(`/api/admin/orders/${currentOrderId}/status`, {
            method: "PATCH",
            body: JSON.stringify({ order_status: nextStatus }),
          });
          EcoAPI.showToast(`Order marked as ${nextStatus}.`);
          detailModal.hide();
          loadOrders();
        } catch (err) {
          EcoAPI.showToast(err.message, "error");
        }
      });

      document.getElementById("save-payment-status-btn").addEventListener("click", async () => {
        const nextPay = document.getElementById("upd-payment-status").value;
        try {
          await AdminAuth.request(`/api/admin/orders/${currentOrderId}/payment-status`, {
            method: "PATCH",
            body: JSON.stringify({ payment_status: nextPay }),
          });
          EcoAPI.showToast(`Payment status updated to ${nextPay}.`);
          detailModal.hide();
          loadOrders();
        } catch (err) {
          EcoAPI.showToast(err.message, "error");
        }
      });

      detailModal.show();
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  };

  let timer = null;
  searchInput?.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(loadOrders, 250);
  });
  [statusFilter, payFilter, dateFrom, dateTo].forEach((el) => el?.addEventListener("change", loadOrders));

  loadOrders();
});
