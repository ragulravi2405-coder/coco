/**
 * TerraLeaf EcoStore — Admin Product Management (CRUD + Image Upload + Low Stock Alerts)
 */
document.addEventListener("DOMContentLoaded", async () => {
  const me = await AdminAuth.requireAuth();
  if (!me) return;

  const tbody = document.getElementById("admin-products-tbody");
  const searchInput = document.getElementById("prod-search");
  const lowStockToggle = document.getElementById("prod-low-stock-only");
  const modalEl = document.getElementById("productModal");
  const modal = new bootstrap.Modal(modalEl);
  const form = document.getElementById("product-form");
  const uploadInput = document.getElementById("prod-image-file");
  const imageUrlInput = document.getElementById("prod-image-url");
  const discountPreview = document.getElementById("discount-preview");

  let productsList = [];

  function updateDiscountPreview() {
    const orig = Number(document.getElementById("prod-orig-price").value || 0);
    const sell = Number(document.getElementById("prod-sell-price").value || 0);
    if (orig > 0 && sell > 0 && sell <= orig) {
      const pct = (((orig - sell) / orig) * 100).toFixed(1);
      discountPreview.textContent = `Auto Discount: ${pct}% OFF`;
    } else {
      discountPreview.textContent = "Auto Discount: 0%";
    }
  }

  document.getElementById("prod-orig-price")?.addEventListener("input", updateDiscountPreview);
  document.getElementById("prod-sell-price")?.addEventListener("input", updateDiscountPreview);

  async function loadProducts() {
    const qs = new URLSearchParams();
    if (searchInput.value.trim()) qs.set("search", searchInput.value.trim());
    if (lowStockToggle.checked) qs.set("low_stock_only", "true");

    try {
      const res = await AdminAuth.request(`/api/admin/products?${qs.toString()}`);
      productsList = res.items || [];
      renderTable();
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  }

  function renderTable() {
    if (!productsList.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center text-muted py-4">No products found.</td></tr>`;
      return;
    }
    tbody.innerHTML = productsList
      .map((p) => {
        const img = (p.images && p.images[0]) || "/assets/images/prod-coconut-scrubber.svg";
        return `
          <tr>
            <td>
              <div class="d-flex align-items-center gap-2">
                <img src="${EcoAPI.escapeHtml(img)}" width="44" height="44" class="rounded-2 object-fit-cover border" />
                <div>
                  <div class="fw-semibold">${EcoAPI.escapeHtml(p.name)}</div>
                  <div class="small text-muted">SKU: ${EcoAPI.escapeHtml(p.sku)}</div>
                </div>
              </div>
            </td>
            <td>${EcoAPI.escapeHtml(p.category_name || "—")}</td>
            <td>
              <div class="fw-bold text-success">${EcoAPI.formatINR(p.selling_price)}</div>
              <div class="small text-muted text-decoration-line-through">${EcoAPI.formatINR(p.original_price)}</div>
            </td>
            <td><span class="badge bg-warning-subtle text-dark">${p.discount_percentage || 0}%</span></td>
            <td>
              <span class="badge ${
                p.stock_quantity === 0
                  ? "bg-danger"
                  : p.is_low_stock
                  ? "bg-warning text-dark"
                  : "bg-success-subtle text-success"
              }">${p.stock_quantity}</span>
            </td>
            <td>${p.is_featured ? '<i class="bi bi-star-fill text-warning"></i>' : '<i class="bi bi-star text-muted"></i>'}</td>
            <td><span class="badge ${p.is_active ? "bg-success" : "bg-secondary"}">${p.is_active ? "Active" : "Inactive"}</span></td>
            <td class="text-end text-nowrap">
              <button class="btn btn-sm btn-outline-primary me-1" onclick="editProduct('${p.id}')"><i class="bi bi-pencil"></i></button>
              <button class="btn btn-sm btn-outline-danger" onclick="deleteProduct('${p.id}', '${EcoAPI.escapeHtml(p.name).replace(/'/g, "\\'")}')"><i class="bi bi-trash"></i></button>
            </td>
          </tr>`;
      })
      .join("");
  }

  document.getElementById("btn-add-product")?.addEventListener("click", () => {
    form.reset();
    document.getElementById("prod-id").value = "";
    document.getElementById("productModalTitle").textContent = "Add New Eco Product";
    document.getElementById("prod-active").checked = true;
    document.getElementById("prod-low-threshold").value = 10;
    updateDiscountPreview();
    modal.show();
  });

  window.editProduct = function (id) {
    const p = productsList.find((x) => x.id === id);
    if (!p) return;
    document.getElementById("prod-id").value = p.id;
    document.getElementById("productModalTitle").textContent = "Edit Product";
    document.getElementById("prod-name").value = p.name;
    document.getElementById("prod-sku").value = p.sku;
    document.getElementById("prod-category").value = p.category_name || "";
    document.getElementById("prod-short-desc").value = p.short_description || "";
    document.getElementById("prod-desc").value = p.description || "";
    document.getElementById("prod-orig-price").value = p.original_price;
    document.getElementById("prod-sell-price").value = p.selling_price;
    document.getElementById("prod-stock").value = p.stock_quantity;
    document.getElementById("prod-low-threshold").value = p.low_stock_threshold ?? 10;
    imageUrlInput.value = (p.images || []).join(", ");
    document.getElementById("prod-featured").checked = !!p.is_featured;
    document.getElementById("prod-bestseller").checked = !!p.is_bestseller;
    document.getElementById("prod-active").checked = p.is_active !== false;
    updateDiscountPreview();
    modal.show();
  };

  window.deleteProduct = async function (id, name) {
    if (!confirm(`Delete "${name}" permanently? Historical order snapshots will remain intact.`)) return;
    try {
      await AdminAuth.request(`/api/admin/products/${id}`, { method: "DELETE" });
      EcoAPI.showToast("Product deleted.");
      loadProducts();
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  };

  // Image upload to Cloudinary (or local dev uploads)
  uploadInput?.addEventListener("change", async () => {
    const file = uploadInput.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    EcoAPI.showToast("Uploading image...");
    try {
      const res = await AdminAuth.request("/api/admin/products/upload-image", {
        method: "POST",
        body: fd,
      });
      const existing = imageUrlInput.value.trim();
      imageUrlInput.value = existing ? `${existing}, ${res.url}` : res.url;
      EcoAPI.showToast(`Image uploaded (${res.provider})!`);
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    } finally {
      uploadInput.value = "";
    }
  });

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("prod-id").value;
    const images = imageUrlInput.value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const payload = {
      name: document.getElementById("prod-name").value.trim(),
      sku: document.getElementById("prod-sku").value.trim(),
      category_name: document.getElementById("prod-category").value.trim(),
      short_description: document.getElementById("prod-short-desc").value.trim(),
      description: document.getElementById("prod-desc").value.trim(),
      original_price: Number(document.getElementById("prod-orig-price").value),
      selling_price: Number(document.getElementById("prod-sell-price").value),
      stock_quantity: Number(document.getElementById("prod-stock").value),
      low_stock_threshold: Number(document.getElementById("prod-low-threshold").value || 10),
      images,
      is_featured: document.getElementById("prod-featured").checked,
      is_bestseller: document.getElementById("prod-bestseller").checked,
      is_active: document.getElementById("prod-active").checked,
    };

    try {
      if (id) {
        await AdminAuth.request(`/api/admin/products/${id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        EcoAPI.showToast("Product updated successfully!");
      } else {
        await AdminAuth.request("/api/admin/products", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        EcoAPI.showToast("Product created successfully!");
      }
      modal.hide();
      loadProducts();
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
    }
  });

  let timer = null;
  searchInput?.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(loadProducts, 250);
  });
  lowStockToggle?.addEventListener("change", loadProducts);

  loadProducts();
});
