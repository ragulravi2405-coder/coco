/**
 * TerraLeaf EcoStore — Client-Side Shopping Cart State (localStorage)
 */
const EcoCart = (() => {
  const STORAGE_KEY = "terraleaf_cart_v1";
  let storeConfig = {
    free_shipping_threshold: 499,
    flat_shipping_charge: 49,
    whatsapp_number: "919514701296",
    razorpay_enabled: false,
  };

  function getItems() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function saveItems(items) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
    updateCartBadges();
    window.dispatchEvent(new CustomEvent("ecocart:updated", { detail: { items } }));
  }

  function addItem(product, qty = 1) {
    if (!product || !product.id) return false;
    const stock = Number(product.stock_quantity || 0);
    if (stock <= 0) {
      EcoAPI.showToast("This product is currently out of stock.", "error");
      return false;
    }

    const items = getItems();
    const existing = items.find((i) => i.product_id === product.id);
    const nextQty = (existing ? existing.quantity : 0) + Number(qty);

    if (nextQty > stock) {
      EcoAPI.showToast(`Only ${stock} unit(s) available in stock.`, "error");
      return false;
    }

    if (existing) {
      existing.quantity = nextQty;
      existing.stock_quantity = stock;
      existing.selling_price = Number(product.selling_price);
      existing.original_price = Number(product.original_price);
    } else {
      items.push({
        product_id: product.id,
        name: product.name,
        slug: product.slug || product.id,
        image: (product.images && product.images[0]) || "/assets/images/prod-coconut-scrubber.jpg",
        original_price: Number(product.original_price),
        selling_price: Number(product.selling_price),
        stock_quantity: stock,
        quantity: Number(qty),
      });
    }

    saveItems(items);
    EcoAPI.showToast(`Added "${product.name}" to cart`);
    return true;
  }

  function updateQuantity(productId, delta) {
    const items = getItems();
    const idx = items.findIndex((i) => i.product_id === productId);
    if (idx === -1) return;

    const next = items[idx].quantity + delta;
    if (next <= 0) {
      items.splice(idx, 1);
    } else if (items[idx].stock_quantity && next > items[idx].stock_quantity) {
      EcoAPI.showToast(`Maximum ${items[idx].stock_quantity} available in stock.`, "error");
      return;
    } else {
      items[idx].quantity = next;
    }
    saveItems(items);
  }

  function removeItem(productId) {
    const items = getItems().filter((i) => i.product_id !== productId);
    saveItems(items);
  }

  function clear() {
    saveItems([]);
  }

  function getTotals() {
    const items = getItems();
    const itemCount = items.reduce((sum, i) => sum + i.quantity, 0);
    const mrpTotal = items.reduce((sum, i) => sum + i.original_price * i.quantity, 0);
    const subtotal = items.reduce((sum, i) => sum + i.selling_price * i.quantity, 0);
    const discount = Math.max(0, mrpTotal - subtotal);
    const shipping =
      subtotal === 0
        ? 0
        : subtotal >= storeConfig.free_shipping_threshold
        ? 0
        : storeConfig.flat_shipping_charge;
    const finalTotal = subtotal + shipping;
    const freeShippingRemaining = Math.max(0, storeConfig.free_shipping_threshold - subtotal);
    return {
      items,
      itemCount,
      mrpTotal: Number(mrpTotal.toFixed(2)),
      subtotal: Number(subtotal.toFixed(2)),
      discount: Number(discount.toFixed(2)),
      shipping: Number(shipping.toFixed(2)),
      finalTotal: Number(finalTotal.toFixed(2)),
      freeShippingRemaining: Number(freeShippingRemaining.toFixed(2)),
    };
  }

  function updateCartBadges() {
    const { itemCount, finalTotal } = getTotals();
    document.querySelectorAll("[data-cart-count]").forEach((el) => {
      el.textContent = itemCount;
    });
    const mobileBar = document.getElementById("mobile-cart-bar");
    if (mobileBar) {
      if (itemCount > 0 && window.innerWidth < 768) {
        mobileBar.classList.add("visible");
        document.body.classList.add("has-mobile-cart");
        const info = mobileBar.querySelector("[data-mobile-cart-info]");
        if (info) info.textContent = `${itemCount} item${itemCount > 1 ? "s" : ""} · ${EcoAPI.formatINR(finalTotal)}`;
      } else {
        mobileBar.classList.remove("visible");
        document.body.classList.remove("has-mobile-cart");
      }
    }
  }

  async function loadStoreConfig() {
    try {
      const cfg = await EcoAPI.request("/api/store/config");
      storeConfig = { ...storeConfig, ...cfg };
      updateCartBadges();
    } catch {
      // Use defaults
    }
    return storeConfig;
  }

  function getConfig() {
    return storeConfig;
  }

  window.addEventListener("resize", updateCartBadges);
  document.addEventListener("DOMContentLoaded", () => {
    updateCartBadges();
    loadStoreConfig();
  });

  return {
    getItems,
    addItem,
    updateQuantity,
    removeItem,
    clear,
    getTotals,
    updateCartBadges,
    loadStoreConfig,
    getConfig,
  };
})();
