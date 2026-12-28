/**
 * TerraLeaf EcoStore — Admin Full Analytics Charts (Chart.js + Real MongoDB Data)
 */
document.addEventListener("DOMContentLoaded", async () => {
  const me = await AdminAuth.requireAuth();
  if (!me) return;

  try {
    const data = await AdminAuth.request("/api/admin/analytics");
    const s = data.summary;
    const c = data.charts;

    document.getElementById("ana-verified-rev").textContent = EcoAPI.formatINR(s.total_revenue);
    document.getElementById("ana-delivered-rev").textContent = EcoAPI.formatINR(s.delivered_revenue);
    document.getElementById("ana-pending-pay").textContent = EcoAPI.formatINR(s.pending_payment_amount);
    document.getElementById("ana-cancelled-amt").textContent = EcoAPI.formatINR(s.cancelled_order_amount);

    // 1. Daily Sales
    new Chart(document.getElementById("ana-daily-chart"), {
      type: "line",
      data: {
        labels: (c.daily_sales || []).map((x) => x.label.slice(5)),
        datasets: [
          {
            label: "Verified Revenue (₹)",
            data: (c.daily_sales || []).map((x) => x.revenue),
            borderColor: "#1f4e3d",
            backgroundColor: "rgba(31,78,61,0.14)",
            fill: true,
            tension: 0.35,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
    });

    // 2. Weekly Sales
    new Chart(document.getElementById("ana-weekly-chart"), {
      type: "bar",
      data: {
        labels: (c.weekly_sales || []).map((x) => x.label),
        datasets: [
          {
            label: "Weekly Verified Revenue (₹)",
            data: (c.weekly_sales || []).map((x) => x.revenue),
            backgroundColor: "#2e6b54",
            borderRadius: 6,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
    });

    // 3. Monthly Sales
    new Chart(document.getElementById("ana-monthly-chart"), {
      type: "bar",
      data: {
        labels: (c.monthly_sales || []).map((x) => x.label),
        datasets: [
          {
            label: "Monthly Verified Revenue (₹)",
            data: (c.monthly_sales || []).map((x) => x.revenue),
            backgroundColor: "#c67d3b",
            borderRadius: 6,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } },
    });

    // 4. Order Status Distribution
    const dist = c.order_status_distribution || {};
    new Chart(document.getElementById("ana-status-chart"), {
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
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } },
    });

    // 5. Best-Selling Products
    const best = c.best_selling_products || [];
    new Chart(document.getElementById("ana-bestsellers-chart"), {
      type: "bar",
      data: {
        labels: best.length ? best.map((b) => b.product_name.slice(0, 28)) : ["No sales yet"],
        datasets: [
          {
            label: "Units Sold",
            data: best.length ? best.map((b) => b.units_sold) : [0],
            backgroundColor: "#1f4e3d",
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { beginAtZero: true } },
      },
    });
  } catch (err) {
    EcoAPI.showToast(err.message, "error");
  }
});
