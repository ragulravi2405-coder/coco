/**
 * TerraLeaf EcoStore — Product Details Page
 */
document.addEventListener("DOMContentLoaded", async () => {
  const container = document.getElementById("product-detail-container");
  const relatedGrid = document.getElementById("related-products-grid");
  const params = new URLSearchParams(window.location.search);
  const idOrSlug = params.get("id") || params.get("slug");

  if (!idOrSlug) {
    container.innerHTML = `<div class="text-center py-5"><h4>Product not specified</h4><a href="/shop" class="btn btn-eco mt-3">Back to Shop</a></div>`;
    return;
  }

  try {
    const res = await EcoAPI.request(`/api/products/${encodeURIComponent(idOrSlug)}`);
    const product = res.product;
    const related = res.related_products || [];
    document.title = `${product.name} — TerraLeaf EcoStore`;

    const images = product.images && product.images.length ? product.images : ["/assets/images/prod-coconut-scrubber.jpg"];
    const stock = Number(product.stock_quantity || 0);
    const discountPct = Number(product.discount_percentage || 0);

    container.innerHTML = `
      <nav aria-label="breadcrumb" class="mb-4">
        <ol class="breadcrumb small">
          <li class="breadcrumb-item"><a href="/">Home</a></li>
          <li class="breadcrumb-item"><a href="/shop">Shop</a></li>
          <li class="breadcrumb-item"><a href="/shop?category=${encodeURIComponent(product.category_name || "")}">${EcoAPI.escapeHtml(product.category_name || "Eco Products")}</a></li>
          <li class="breadcrumb-item active" aria-current="page">${EcoAPI.escapeHtml(product.name)}</li>
        </ol>
      </nav>
      <div class="row g-4 g-lg-5 align-items-start">
        <div class="col-lg-6">
          <img id="main-product-img" src="${EcoAPI.escapeHtml(images[0])}" alt="${EcoAPI.escapeHtml(product.name)}" class="product-main-img mb-3" />
          ${
            images.length > 1
              ? `<div class="d-flex gap-2 flex-wrap">
                  ${images
                    .map(
                      (img, idx) =>
                        `<img src="${EcoAPI.escapeHtml(img)}" class="product-thumb ${idx === 0 ? "active" : ""}" data-thumb-src="${EcoAPI.escapeHtml(img)}" alt="Thumbnail ${idx + 1}" />`
                    )
                    .join("")}
                </div>`
              : ""
          }
        </div>
        <div class="col-lg-6">
          <span class="badge bg-success-subtle text-success rounded-pill px-3 py-2 mb-2">${EcoAPI.escapeHtml(product.category_name || "Eco Essentials")}</span>
          <h1 class="h2 fw-bold mb-2">${EcoAPI.escapeHtml(product.name)}</h1>
          <div class="small text-muted mb-3">SKU: <strong>${EcoAPI.escapeHtml(product.sku || "N/A")}</strong></div>

          <div class="d-flex align-items-baseline gap-3 mb-3">
            <span class="fs-2 fw-bold text-success">${EcoAPI.formatINR(product.selling_price)}</span>
            ${
              product.original_price > product.selling_price
                ? `<span class="fs-5 text-muted text-decoration-line-through">${EcoAPI.formatINR(product.original_price)}</span>
                   <span class="badge bg-warning-subtle text-dark fw-bold">${Math.round(discountPct)}% OFF</span>`
                : ""
            }
          </div>

          <div class="mb-4">
            ${
              stock > 0
                ? `<span class="text-success fw-semibold"><i class="bi bi-check-circle-fill me-1"></i>In Stock (${stock} available)</span>`
                : `<span class="text-danger fw-semibold"><i class="bi bi-x-circle-fill me-1"></i>Currently Out of Stock</span>`
            }
          </div>

          <p class="text-muted mb-4" style="white-space: pre-line;">${EcoAPI.escapeHtml(product.description || product.short_description || "")}</p>

          <div class="d-flex flex-wrap align-items-center gap-3 mb-4">
            <div class="qty-control">
              <button type="button" id="qty-dec" aria-label="Decrease quantity">−</button>
              <input type="number" id="qty-input" value="1" min="1" max="${Math.max(1, stock)}" readonly />
              <button type="button" id="qty-inc" aria-label="Increase quantity">+</button>
            </div>
            <button type="button" id="detail-add-cart" class="btn btn-eco-outline flex-grow-1" ${stock <= 0 ? "disabled" : ""}>
              <i class="bi bi-bag-plus me-2"></i>Add to Cart
            </button>
            <button type="button" id="detail-buy-now" class="btn btn-eco flex-grow-1" ${stock <= 0 ? "disabled" : ""}>
              <i class="bi bi-lightning-charge me-1"></i>Buy Now
            </button>
          </div>

          <div class="eco-card bg-light border-0 p-3">
            <div class="row g-2 small text-muted">
              <div class="col-6"><i class="bi bi-recycle text-success me-1"></i>100% Plastic-Free Packaging</div>
              <div class="col-6"><i class="bi bi-truck text-success me-1"></i>Free Shipping above ₹499</div>
              <div class="col-6"><i class="bi bi-whatsapp text-success me-1"></i>Instant WhatsApp Ordering</div>
              <div class="col-6"><i class="bi bi-shield-check text-success me-1"></i>Secure Razorpay Checkout</div>
            </div>
          </div>
        </div>
      </div>
    `;

    // Thumbnail switching
    container.querySelectorAll(".product-thumb").forEach((thumb) => {
      thumb.addEventListener("click", () => {
        document.getElementById("main-product-img").src = thumb.getAttribute("data-thumb-src");
        container.querySelectorAll(".product-thumb").forEach((t) => t.classList.remove("active"));
        thumb.classList.add("active");
      });
    });

    // Quantity controls
    const qtyInput = document.getElementById("qty-input");
    document.getElementById("qty-dec")?.addEventListener("click", () => {
      const val = Math.max(1, Number(qtyInput.value) - 1);
      qtyInput.value = val;
    });
    document.getElementById("qty-inc")?.addEventListener("click", () => {
      const val = Math.min(stock, Number(qtyInput.value) + 1);
      qtyInput.value = val;
    });

    document.getElementById("detail-add-cart")?.addEventListener("click", () => {
      EcoCart.addItem(product, Number(qtyInput.value));
    });
    document.getElementById("detail-buy-now")?.addEventListener("click", () => {
      if (EcoCart.addItem(product, Number(qtyInput.value))) {
        window.location.href = "/checkout";
      }
    });

    if (relatedGrid) {
      relatedGrid.innerHTML = related.map((p, i) => EcoUI.renderProductCard(p, i)).join("");
      EcoUI.observeReveals(relatedGrid);
    }
  } catch (err) {
    container.innerHTML = `<div class="text-center py-5 text-danger"><h4>${EcoAPI.escapeHtml(err.message)}</h4><a href="/shop" class="btn btn-eco mt-3">Back to Shop</a></div>`;
  }
});
