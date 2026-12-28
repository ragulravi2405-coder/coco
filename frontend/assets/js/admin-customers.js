/**
 * TerraLeaf EcoStore — Admin Customers Directory
 */
document.addEventListener("DOMContentLoaded", async () => {
  const me = await AdminAuth.requireAuth();
  if (!me) return;

  const tbody = document.getElementById("admin-customers-tbody");
  const searchInput = document.getElementById("cust-search");
  const modal = new bootstrap.Modal(document.getElementById("customerOrdersModal"));

  async function loadCustomers() {
    const qs = searchInput.value.trim() ? `?search=${encodeURIComponent(searchInput.value.trim())}` : "";
    try {
      const res = await AdminAuth.request(`/api/admin/customers${qs}`);
      const list = res.items || [];
      tbody.innerHTML = list.length
        ? list
            .map(
              (c) => `
          <tr>
            <td class="fw-semibold">${EcoAPI.escapeHtml(c.name)}</td>
            <td>${EcoAPI.escapeHtml(c.mobile_number)}</td>
            <td class="small text-muted">${EcoAPI.escapeHtml(c.default_address?.city || "—")}, ${EcoAPI.escapeHtml(c.default_address?.state || "")}</td>
            <td><span class="badge bg-success-subtle text-success">${c.total_orders || 0}</span></td>
            <td class="fw-bold">${EcoAPI.formatINR(c.total_spent || 0)}</td>
            <td class="small text-muted">${EcoAPI.formatDate(c.created_at)}</td>
            <td class="text-end">
              <button class="btn btn-sm btn-outline-success" onclick="viewCustomerOrders('${c.id}')">Orders</button>
            </td>
          </tr>`
            )
            .join("")
        : `<tr><td colspan="7" class="text-center text-muted py-4">No customers found yet.</td></tr>`;
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  }

  window.viewCustomerOrders = async function (customerId) {
    try {
      const res = await AdminAuth.request(`/api/admin/customers/${customerId}/orders`);
      const c = res.customer;
      const orders = res.orders || [];
      document.getElementById("cust-modal-title").textContent = `${c.name} (${c.mobile_number})`;
      document.getElementById("cust-modal-body").innerHTML = orders.length
        ? orders
            .map(
              (o) => `
          <div class="border rounded-3 p-3 mb-2">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <strong>${EcoAPI.escapeHtml(o.order_number)}</strong>
              <span class="fw-bold text-success">${EcoAPI.formatINR(o.final_total)}</span>
            </div>
            <div class="small text-muted mb-2">${EcoAPI.formatDate(o.created_at)}</div>
            <div class="d-flex gap-2">
              <span class="status-pill status-${EcoAPI.escapeHtml(o.order_status)}">${EcoAPI.escapeHtml(o.order_status)}</span>
              <span class="status-pill status-${EcoAPI.escapeHtml(o.payment_status)}">${EcoAPI.escapeHtml(o.payment_status)}</span>
            </div>
          </div>`
            )
            .join("")
        : `<p class="text-muted text-center py-3">No orders found.</p>`;
      modal.show();
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  };

  let timer = null;
  searchInput?.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(loadCustomers, 250);
  });

  loadCustomers();
});
