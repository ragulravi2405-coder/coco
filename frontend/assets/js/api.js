/**
 * TerraLeaf EcoStore — Shared API Client & Formatting Utilities
 */
const EcoAPI = (() => {
  const BASE = "";

  async function request(path, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    if (options.body instanceof FormData) {
      delete headers["Content-Type"];
    }
    const res = await fetch(`${BASE}${path}`, {
      ...options,
      headers,
    });
    const text = await res.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { detail: text || "Unexpected server response" };
    }
    if (!res.ok) {
      const msg =
        typeof data.detail === "string"
          ? data.detail
          : Array.isArray(data.detail)
          ? data.detail.map((e) => e.msg).join(", ")
          : "Request failed. Please try again.";
      const err = new Error(msg);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function formatINR(amount) {
    const num = Number(amount || 0);
    return `₹${num.toLocaleString("en-IN", { minimumFractionDigits: num % 1 === 0 ? 0 : 2, maximumFractionDigits: 2 })}`;
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    try {
      return new Date(isoStr).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return isoStr;
    }
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str == null ? "" : String(str);
    return div.innerHTML;
  }

  function showToast(message, type = "success") {
    let container = document.getElementById("eco-toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "eco-toast-container";
      container.className = "eco-toast-container";
      document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = "eco-toast";
    const icon =
      type === "error"
        ? '<i class="bi bi-exclamation-circle-fill text-danger"></i>'
        : '<i class="bi bi-check-circle-fill text-success"></i>';
    toast.innerHTML = `${icon}<span>${escapeHtml(message)}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 0.25s ease";
      setTimeout(() => toast.remove(), 260);
    }, 3000);
  }

  return { request, formatINR, formatDate, escapeHtml, showToast };
})();
