/**
 * TerraLeaf EcoStore — Admin Dashboard Overview
 */
document.addEventListener("DOMContentLoaded", async () => {
  const me = await AdminAuth.requireAuth();
  if (!me) return;

  try {
    const data = await AdminAuth.request("/api/admin/analytics");
    const s = data.summary;

    document.getElementById("kpi-revenue").textContent = EcoAPI.formatINR(s.total_revenue);
    document.getElementById("kpi-delivered-rev").textContent = `Delivered: ${EcoAPI.formatINR(s.delivered_revenue)} · Pending Pay: ${EcoAPI.formatINR(s.pending_payment_amount)}`;
    document.getElementById("kpi-total-orders").textContent = s.total_orders;
    document.getElementById("kpi-pending-orders").textContent = s.pending_orders;
    document.getElementById("kpi-delivered-orders").textContent = s.delivered_orders;
    document.getElementById("kpi-total-products").textContent = s.total_products;
    document.getElementById("kpi-total-customers").textContent = s.total_customers;
    document.getElementById("kpi-low-stock").textContent = s.low_stock_count;

    // Daily Sales Chart
    const daily = data.charts.daily_sales || [];
    new Chart(document.getElementById("chart-daily-sales"), {
      type: "line",
      data: {
        labels: daily.map((d) => d.label.slice(5)),
        datasets: [
          {
            label: "Verified Revenue (₹)",
            data: daily.map((d) => d.revenue),
            borderColor: "#1f4e3d",
            backgroundColor: "rgba(31, 78, 61, 0.12)",
            fill: true,
            tension: 0.35,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true } },
      },
    });

    // Order Status Distribution Doughnut
    const dist = data.charts.order_status_distribution || {};
    new Chart(document.getElementById("chart-status-dist"), {
      type: "doughnut",
      data: {
        labels: ["Pending", "Confirmed", "Processing", "Shipped", "Delivered", "Cancelled"],
        datasets: [
          {
            data: [
              dist.pending || 0,
              dist.confirmed || 0,
              dist.processing || 0,
              dist.shipped || 0,
              dist.delivered || 0,
              dist.cancelled || 0,
            ],
            backgroundColor: ["#f39c12", "#2ecc71", "#3498db", "#9b59b6", "#1f4e3d", "#e74c3c"],
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
      },
    });

    // Low Stock Alerts Table
    const lowStockBody = document.getElementById("low-stock-table-body");
    const lowList = data.low_stock_products || [];
    lowStockBody.innerHTML = lowList.length
      ? lowList
          .map(
            (p) => `
          <tr>
            <td class="fw-semibold">${EcoAPI.escapeHtml(p.name)}</td>
            <td class="small text-muted">${EcoAPI.escapeHtml(p.sku)}</td>
            <td><span class="badge ${p.stock_quantity === 0 ? "bg-danger" : "bg-warning text-dark"}">${p.stock_quantity} left</span></td>
            <td><a href="/admin/products" class="btn btn-sm btn-outline-success">Restock</a></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="4" class="text-center text-muted py-3">All products are well stocked!</td></tr>`;

    // Recent Orders Table
    const recentBody = document.getElementById("recent-orders-body");
    const recent = data.recent_orders || [];
    recentBody.innerHTML = recent.length
      ? recent
          .map(
            (o) => `
          <tr>
            <td class="fw-bold">${EcoAPI.escapeHtml(o.order_number)}</td>
            <td>${EcoAPI.escapeHtml(o.customer_name)}<div class="small text-muted">${EcoAPI.escapeHtml(o.mobile_number)}</div></td>
            <td class="fw-semibold">${EcoAPI.formatINR(o.final_total)}</td>
            <td><span class="status-pill status-${EcoAPI.escapeHtml(o.payment_status)}">${EcoAPI.escapeHtml(o.payment_status)}</span></td>
            <td><span class="status-pill status-${EcoAPI.escapeHtml(o.order_status)}">${EcoAPI.escapeHtml(o.order_status)}</span></td>
            <td class="small text-muted">${EcoAPI.formatDate(o.created_at)}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="6" class="text-center text-muted py-3">No orders placed yet.</td></tr>`;
  } catch (err) {
    EcoAPI.showToast(err.message, "error");
  }
});
