/**
 * TerraLeaf EcoStore — Glassy Product Card Renderer, Scroll Reveal Observer & Motion Wiring
 */
const EcoUI = (() => {
  const productCache = new Map();
  let revealObserver = null;

  function ensureRevealObserver() {
    if (revealObserver) return revealObserver;
    const prefersReduced =
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced || typeof IntersectionObserver === "undefined") {
      return null;
    }

    revealObserver = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -30px 0px" }
    );
    return revealObserver;
  }

  function observeReveals(root = document) {
    const cards = root.querySelectorAll(".reveal-card:not(.is-visible)");
    const obs = ensureRevealObserver();
    if (!obs) {
      cards.forEach((el) => el.classList.add("is-visible"));
      return;
    }
    cards.forEach((el) => obs.observe(el));
  }

  function renderProductCard(product, index = 0) {
    productCache.set(product.id, product);
    const img = (product.images && product.images[0]) || "/assets/images/prod-coconut-scrubber.jpg";
    const discountPct = Number(product.discount_percentage || 0);
    const stock = Number(product.stock_quantity || 0);
    const lowThreshold = Number(product.low_stock_threshold || 10);
    const staggerMs = Math.min(index, 7) * 65;

    let stockBadge = `<span class="stock-badge">In Stock</span>`;
    if (stock <= 0) {
      stockBadge = `<span class="stock-badge out">Out of Stock</span>`;
    } else if (stock <= lowThreshold) {
      stockBadge = `<span class="stock-badge low tabular-nums">Only ${stock} left</span>`;
    }

    return `
      <div class="col-6 col-md-4 col-lg-3 reveal-card" style="--stagger-delay: ${staggerMs}ms;">
        <article class="product-card">
          <a href="/product?id=${encodeURIComponent(product.id)}" class="product-img-wrap d-block">
            <img src="${EcoAPI.escapeHtml(img)}" alt="${EcoAPI.escapeHtml(product.name)}" loading="lazy" />
            ${discountPct > 0 ? `<span class="discount-badge">${Math.round(discountPct)}% OFF</span>` : ""}
            ${stockBadge}
          </a>
          <div class="product-card-body">
            <div class="product-category-label">${EcoAPI.escapeHtml(product.category_name || "Eco Essentials")}</div>
            <a href="/product?id=${encodeURIComponent(product.id)}" class="product-title">${EcoAPI.escapeHtml(product.name)}</a>
            <div class="price-row">
              <span class="price-current">${EcoAPI.formatINR(product.selling_price)}</span>
              ${
                product.original_price > product.selling_price
                  ? `<span class="price-original">${EcoAPI.formatINR(product.original_price)}</span>`
                  : ""
              }
            </div>
            <div class="product-actions">
              <button
                type="button"
                class="btn btn-eco-outline"
                ${stock <= 0 ? "disabled" : ""}
                onclick="EcoUI.handleAddToCart('${product.id}', this)"
              >
                <i class="bi bi-bag-plus me-1"></i>Add
              </button>
              <button
                type="button"
                class="btn btn-eco"
                ${stock <= 0 ? "disabled" : ""}
                onclick="EcoUI.handleBuyNow('${product.id}')"
              >
                Buy Now
              </button>
            </div>
          </div>
        </article>
      </div>
    `;
  }

  function handleAddToCart(productId, btnEl) {
    const product = productCache.get(productId);
    if (!product) return;
    const added = EcoCart.addItem(product, 1);
    if (added && btnEl && !btnEl.dataset.animating) {
      btnEl.dataset.animating = "1";
      const originalHtml = btnEl.innerHTML;
      btnEl.classList.add("btn-added-state");
      btnEl.innerHTML = `<i class="bi bi-check2 me-1"></i>Added`;
      setTimeout(() => {
        btnEl.classList.remove("btn-added-state");
        btnEl.innerHTML = originalHtml;
        delete btnEl.dataset.animating;
      }, 1150);
    }
  }

  function handleBuyNow(productId) {
    const product = productCache.get(productId);
    if (product && EcoCart.addItem(product, 1)) {
      window.location.href = "/checkout";
    }
  }

  function initHeroParallax() {
    const prefersReduced =
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;

    const heroVisual = document.getElementById("hero-parallax-frame");
    if (!heroVisual) return;

    let ticking = false;
    window.addEventListener(
      "scroll",
      () => {
        if (ticking) return;
        ticking = true;
        requestAnimationFrame(() => {
          const y = Math.min(window.scrollY, 500);
          heroVisual.style.transform = `translate3d(0, ${(y * 0.055).toFixed(1)}px, 0)`;
          ticking = false;
        });
      },
      { passive: true }
    );
  }

  function initSpotlightCarousel() {
    const shell = document.getElementById("spotlight-carousel");
    const track = document.getElementById("spotlight-track");
    const dotsWrap = document.getElementById("spotlight-dots");
    if (!shell || !track || !dotsWrap) return;

    const dots = Array.from(dotsWrap.querySelectorAll(".spotlight-dot"));
    const total = dots.length;
    if (total <= 1) return;

    const prefersReduced =
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let current = 0;
    let paused = false;
    let touchStartX = 0;

    function goTo(idx) {
      current = (idx + total) % total;
      track.style.transform = `translate3d(-${current * 100}%, 0, 0)`;
      dots.forEach((d, i) => d.classList.toggle("active", i === current));
    }

    dots.forEach((d) => {
      d.addEventListener("click", () => goTo(Number(d.dataset.slide || 0)));
    });

    shell.addEventListener("mouseenter", () => { paused = true; });
    shell.addEventListener("mouseleave", () => { paused = false; });
    shell.addEventListener("focusin", () => { paused = true; });
    shell.addEventListener("focusout", () => { paused = false; });

    shell.addEventListener("touchstart", (e) => {
      touchStartX = e.changedTouches[0].clientX;
      paused = true;
    }, { passive: true });
    shell.addEventListener("touchend", (e) => {
      const dx = e.changedTouches[0].clientX - touchStartX;
      if (Math.abs(dx) > 40) goTo(dx < 0 ? current + 1 : current - 1);
      paused = false;
    }, { passive: true });

    if (!prefersReduced) {
      setInterval(() => {
        if (!paused) goTo(current + 1);
      }, 4800);
    }
  }

  async function initHomePage() {
    observeReveals(document);
    initHeroParallax();
    initSpotlightCarousel();

    const featuredEl = document.getElementById("featured-products-grid");
    const bestsellerEl = document.getElementById("bestseller-products-grid");
    const discountEl = document.getElementById("discount-products-grid");
    const categoriesEl = document.getElementById("home-categories-grid");

    if (!featuredEl && !categoriesEl) return;

    try {
      const [catRes, featRes, bestRes, discRes] = await Promise.all([
        EcoAPI.request("/api/categories"),
        EcoAPI.request("/api/products?featured=true&limit=4"),
        EcoAPI.request("/api/products?bestseller=true&limit=4"),
        EcoAPI.request("/api/products?discounted=true&sort=discount_desc&limit=4"),
      ]);

      if (categoriesEl) {
        categoriesEl.innerHTML = (catRes.items || [])
          .map(
            (c, idx) => `
          <div class="col-6 col-lg-3 reveal-card" style="--stagger-delay: ${idx * 65}ms;">
            <a href="/shop?category=${encodeURIComponent(c.name)}" class="category-card text-decoration-none">
              <div class="category-media-wrap">
                <img src="${EcoAPI.escapeHtml(c.image_url || "/assets/images/prod-coconut-scrubber.jpg")}" alt="${EcoAPI.escapeHtml(c.name)}" loading="lazy" />
              </div>
              <div class="category-card-body">
                <h5 class="h6 fw-bold mb-1 text-dark">${EcoAPI.escapeHtml(c.name)}</h5>
                <p class="small text-muted mb-2 flex-grow-1">${EcoAPI.escapeHtml(c.description || "")}</p>
                <span class="small fw-semibold text-success tabular-nums">${c.product_count || 0} Products <i class="bi bi-arrow-right"></i></span>
              </div>
            </a>
          </div>
        `
          )
          .join("");
        observeReveals(categoriesEl);
      }

      if (featuredEl) {
        featuredEl.innerHTML =
          (featRes.items || []).map((p, i) => renderProductCard(p, i)).join("") ||
          `<div class="col-12 text-center text-muted py-4">No featured products yet.</div>`;
        observeReveals(featuredEl);
      }
      if (bestsellerEl) {
        bestsellerEl.innerHTML =
          (bestRes.items || []).map((p, i) => renderProductCard(p, i)).join("") ||
          `<div class="col-12 text-center text-muted py-4">No best sellers yet.</div>`;
        observeReveals(bestsellerEl);
      }
      if (discountEl) {
        discountEl.innerHTML =
          (discRes.items || []).map((p, i) => renderProductCard(p, i)).join("") ||
          `<div class="col-12 text-center text-muted py-4">Check back soon for special eco offers!</div>`;
        observeReveals(discountEl);
      }
    } catch (err) {
      if (featuredEl) {
        featuredEl.innerHTML = `<div class="col-12 text-center text-danger py-4">Unable to load products right now.</div>`;
      }
    }

    // Newsletter subscription
    const newsForm = document.getElementById("newsletter-form");
    if (newsForm) {
      newsForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const emailInput = document.getElementById("newsletter-email");
        const email = emailInput.value.trim();
        if (!email) return;
        try {
          const res = await EcoAPI.request("/api/newsletter/subscribe", {
            method: "POST",
            body: JSON.stringify({ email }),
          });
          EcoAPI.showToast(res.message || "Subscribed!");
          emailInput.value = "";
        } catch (err) {
          EcoAPI.showToast(err.message, "error");
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", initHomePage);

  return { renderProductCard, handleAddToCart, handleBuyNow, observeReveals, productCache };
})();
