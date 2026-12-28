/**
 * TerraLeaf EcoStore — Shop Page (Search, Category Filter, Sort, Responsive Grid)
 */
document.addEventListener("DOMContentLoaded", async () => {
  const grid = document.getElementById("shop-products-grid");
  const countEl = document.getElementById("shop-results-count");
  const searchInput = document.getElementById("shop-search");
  const sortSelect = document.getElementById("shop-sort");
  const inStockCheck = document.getElementById("shop-instock");
  const categoryList = document.getElementById("shop-category-filters");
  const mobileCategorySelect = document.getElementById("shop-category-mobile");

  const params = new URLSearchParams(window.location.search);
  let activeCategory = params.get("category") || "all";
  let searchTerm = params.get("search") || "";
  if (searchInput && searchTerm) searchInput.value = searchTerm;

  async function loadCategories() {
    try {
      const res = await EcoAPI.request("/api/categories");
      const cats = res.items || [];

      if (categoryList) {
        const allBtn = `
          <button type="button" class="list-group-item list-group-item-action border-0 rounded-3 mb-1 ${
            activeCategory === "all" ? "bg-success text-white fw-semibold" : ""
          }" data-cat="all">
            All Eco Products
          </button>`;
        const catBtns = cats
          .map(
            (c) => `
          <button type="button" class="list-group-item list-group-item-action border-0 rounded-3 mb-1 d-flex justify-content-between align-items-center ${
            activeCategory.toLowerCase() === c.name.toLowerCase()
              ? "bg-success text-white fw-semibold"
              : ""
          }" data-cat="${EcoAPI.escapeHtml(c.name)}">
            <span>${EcoAPI.escapeHtml(c.name)}</span>
            <span class="badge rounded-pill ${
              activeCategory.toLowerCase() === c.name.toLowerCase()
                ? "bg-white text-success"
                : "bg-light text-dark"
            }">${c.product_count || 0}</span>
          </button>`
          )
          .join("");
        categoryList.innerHTML = allBtn + catBtns;

        categoryList.querySelectorAll("button[data-cat]").forEach((btn) => {
          btn.addEventListener("click", () => {
            activeCategory = btn.getAttribute("data-cat");
            loadCategories();
            loadProducts();
          });
        });
      }

      if (mobileCategorySelect) {
        mobileCategorySelect.innerHTML =
          `<option value="all">All Categories</option>` +
          cats
            .map(
              (c) =>
                `<option value="${EcoAPI.escapeHtml(c.name)}" ${
                  activeCategory.toLowerCase() === c.name.toLowerCase() ? "selected" : ""
                }>${EcoAPI.escapeHtml(c.name)}</option>`
            )
            .join("");
      }
    } catch {
      // Ignore
    }
  }

  async function loadProducts() {
    if (!grid) return;
    grid.innerHTML = `<div class="col-12 text-center py-5 text-muted"><div class="spinner-border text-success spinner-border-sm me-2"></div>Loading eco-friendly products...</div>`;

    const qs = new URLSearchParams();
    if (searchInput && searchInput.value.trim()) qs.set("search", searchInput.value.trim());
    if (activeCategory && activeCategory !== "all") qs.set("category", activeCategory);
    if (sortSelect && sortSelect.value) qs.set("sort", sortSelect.value);
    if (inStockCheck && inStockCheck.checked) qs.set("in_stock_only", "true");
    qs.set("limit", "60");

    try {
      const res = await EcoAPI.request(`/api/products?${qs.toString()}`);
      const items = res.items || [];
      if (countEl) {
        countEl.textContent = `Showing ${items.length} of ${res.total || items.length} sustainable product${
          items.length === 1 ? "" : "s"
        }`;
      }
      if (!items.length) {
        grid.innerHTML = `
          <div class="col-12 text-center py-5">
            <i class="bi bi-leaf display-4 text-muted"></i>
            <h5 class="mt-3">No matching eco products found</h5>
            <p class="text-muted">Try adjusting your search or category filter.</p>
            <button class="btn btn-eco-outline btn-sm" id="reset-filters-btn">Reset Filters</button>
          </div>`;
        document.getElementById("reset-filters-btn")?.addEventListener("click", () => {
          activeCategory = "all";
          if (searchInput) searchInput.value = "";
          if (sortSelect) sortSelect.value = "newest";
          if (inStockCheck) inStockCheck.checked = false;
          loadCategories();
          loadProducts();
        });
        return;
      }

      grid.innerHTML = items.map((p, i) => EcoUI.renderProductCard(p, i)).join("");
      EcoUI.observeReveals(grid);
    } catch (err) {
      grid.innerHTML = `<div class="col-12 text-center text-danger py-5">${EcoAPI.escapeHtml(err.message)}</div>`;
    }
  }

  let debounceTimer = null;
  searchInput?.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(loadProducts, 280);
  });
  sortSelect?.addEventListener("change", loadProducts);
  inStockCheck?.addEventListener("change", loadProducts);
  mobileCategorySelect?.addEventListener("change", () => {
    activeCategory = mobileCategorySelect.value;
    loadCategories();
    loadProducts();
  });

  await loadCategories();
  await loadProducts();
});
