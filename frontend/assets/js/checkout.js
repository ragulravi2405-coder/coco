/**
 * TerraLeaf EcoStore — Guest Checkout (WhatsApp Order + Razorpay Online Payment)
 */
document.addEventListener("DOMContentLoaded", async () => {
  const summaryEl = document.getElementById("checkout-summary");
  const form = document.getElementById("checkout-form");
  const whatsappBtn = document.getElementById("btn-whatsapp-order");
  const razorpayBtn = document.getElementById("btn-razorpay-order");
  const razorpayNotice = document.getElementById("razorpay-status-notice");
  const confirmationEl = document.getElementById("order-confirmation-panel");
  const checkoutWrap = document.getElementById("checkout-main-grid");

  // Unique idempotency key per checkout session to prevent duplicate submissions
  let sessionIdempotencyKey = `chk_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
  let isSubmitting = false;

  const config = await EcoCart.loadStoreConfig();
  if (!config.razorpay_enabled && razorpayNotice) {
    razorpayNotice.classList.remove("d-none");
  }

  function renderSummary() {
    const totals = EcoCart.getTotals();
    if (!totals.items.length) {
      checkoutWrap.innerHTML = `
        <div class="col-12">
          <div class="eco-card text-center py-5">
            <i class="bi bi-bag-x display-4 text-muted"></i>
            <h4 class="mt-3">Your cart is empty</h4>
            <p class="text-muted">Add eco-friendly products to your cart before checking out.</p>
            <a href="/shop" class="btn btn-eco mt-2">Browse Eco Store</a>
          </div>
        </div>`;
      return;
    }

    summaryEl.innerHTML = `
      <h5 class="fw-bold mb-3">Order Summary (${totals.itemCount} item${totals.itemCount > 1 ? "s" : ""})</h5>
      <div class="d-flex flex-column gap-3 mb-3">
        ${totals.items
          .map(
            (i) => `
          <div class="d-flex align-items-center gap-3">
            <img src="${EcoAPI.escapeHtml(i.image)}" alt="${EcoAPI.escapeHtml(i.name)}" width="54" height="54" class="rounded-3 object-fit-cover border" />
            <div class="flex-grow-1">
              <div class="small fw-semibold">${EcoAPI.escapeHtml(i.name)}</div>
              <div class="small text-muted">Qty: ${i.quantity} × ${EcoAPI.formatINR(i.selling_price)}</div>
            </div>
            <div class="fw-bold small">${EcoAPI.formatINR(i.selling_price * i.quantity)}</div>
          </div>`
          )
          .join("")}
      </div>
      <hr />
      <div class="d-flex justify-content-between small mb-2">
        <span class="text-muted">Subtotal</span>
        <span>${EcoAPI.formatINR(totals.subtotal)}</span>
      </div>
      ${
        totals.discount > 0
          ? `<div class="d-flex justify-content-between small text-success mb-2">
              <span>Eco Discount Savings</span>
              <span>− ${EcoAPI.formatINR(totals.discount)}</span>
            </div>`
          : ""
      }
      <div class="d-flex justify-content-between small mb-2">
        <span class="text-muted">Shipping</span>
        <span>${totals.shipping === 0 ? '<span class="text-success fw-semibold">FREE</span>' : EcoAPI.formatINR(totals.shipping)}</span>
      </div>
      <hr />
      <div class="d-flex justify-content-between fs-5 fw-bold">
        <span>Total Payable</span>
        <span class="text-success">${EcoAPI.formatINR(totals.finalTotal)}</span>
      </div>
    `;
  }

  function collectPayload(paymentMethod) {
    if (!form.checkValidity()) {
      form.reportValidity();
      return null;
    }
    const totals = EcoCart.getTotals();
    if (!totals.items.length) {
      EcoAPI.showToast("Your cart is empty.", "error");
      return null;
    }

    const storedToken = localStorage.getItem("terraleaf_customer_token") || null;

    return {
      customer_name: document.getElementById("cust-name").value.trim(),
      mobile_number: document.getElementById("cust-mobile").value.trim(),
      shipping_address: {
        address_line: document.getElementById("addr-line").value.trim(),
        landmark: document.getElementById("addr-landmark").value.trim(),
        city: document.getElementById("addr-city").value.trim(),
        state: document.getElementById("addr-state").value.trim(),
        pin_code: document.getElementById("addr-pin").value.trim(),
      },
      items: totals.items.map((i) => ({
        product_id: i.product_id,
        quantity: i.quantity,
      })),
      payment_method: paymentMethod,
      notes: document.getElementById("order-notes").value.trim(),
      idempotency_key: `${sessionIdempotencyKey}_${paymentMethod}`,
      customer_access_token: storedToken,
    };
  }

  function saveAccessToken(token) {
    if (token) {
      localStorage.setItem("terraleaf_customer_token", token);
    }
  }

  function showConfirmation({ order, accessToken, whatsappUrl, razorpayMeUrl, paid }) {
    EcoCart.clear();
    checkoutWrap.classList.add("d-none");
    confirmationEl.classList.remove("d-none");

    const waReceiptMsg = encodeURIComponent(
      `Hello TerraLeaf EcoStore! I have completed my Razorpay payment of ₹${order.final_total} for Order ${order.order_number} (${order.customer_name}, ${order.mobile_number}). Sharing my payment receipt below:`
    );
    const waReceiptUrl = `https://wa.me/${config.whatsapp_number || "919514701296"}?text=${waReceiptMsg}`;

    confirmationEl.innerHTML = `
      <div class="eco-card text-center py-5 mx-auto" style="max-width: 680px;">
        <div class="mb-3">
          <span class="d-inline-flex align-items-center justify-content-center rounded-circle bg-success-subtle text-success" style="width:72px;height:72px;font-size:2rem;">
            <i class="bi bi-check-lg"></i>
          </span>
        </div>
        <h2 class="fw-bold mb-2">${paid ? "Payment Verified & Order Confirmed!" : "Order Saved Successfully!"}</h2>
        <p class="text-muted mb-4">
          Order Number: <strong class="text-dark">${EcoAPI.escapeHtml(order.order_number)}</strong> ·
          Total: <strong class="text-success font-mono-num">${EcoAPI.formatINR(order.final_total)}</strong>
        </p>

        ${
          razorpayMeUrl
            ? `<div class="alert alert-success text-start mb-4">
                <div class="fw-bold mb-1"><i class="bi bi-credit-card-2-front me-1"></i>Complete Your Direct Razorpay Payment</div>
                <p class="small mb-3">
                  Your order <strong>${EcoAPI.escapeHtml(order.order_number)}</strong> is saved. Pay the exact amount <strong>${EcoAPI.formatINR(order.final_total)}</strong> directly via Razorpay below (your payment will be verified by our team and marked Paid):
                </p>
                <div class="d-flex flex-wrap gap-2">
                  <a href="${EcoAPI.escapeHtml(razorpayMeUrl)}" target="_blank" rel="noopener noreferrer" class="btn btn-eco btn-sm">
                    <i class="bi bi-shield-check me-1"></i>Open Razorpay (${EcoAPI.formatINR(order.final_total)})
                  </a>
                  <button type="button" class="btn btn-eco-outline btn-sm" onclick="navigator.clipboard.writeText('${order.final_total}'); EcoAPI.showToast('Amount ₹${order.final_total} copied!');">
                    <i class="bi bi-clipboard me-1"></i>Copy Amount
                  </button>
                  <a href="${EcoAPI.escapeHtml(waReceiptUrl)}" target="_blank" rel="noopener noreferrer" class="btn btn-whatsapp btn-sm">
                    <i class="bi bi-whatsapp me-1"></i>Share Payment Receipt
                  </a>
                </div>
              </div>`
            : ""
        }

        ${
          whatsappUrl
            ? `<div class="alert alert-success text-start mb-4">
                <div class="fw-bold mb-1"><i class="bi bi-whatsapp me-1"></i>Complete Your WhatsApp Order</div>
                <p class="small mb-2">Your order has been saved with payment status <strong>Pending (WhatsApp / Manual Payment)</strong>. Click below if WhatsApp did not open automatically:</p>
                <a href="${EcoAPI.escapeHtml(whatsappUrl)}" target="_blank" rel="noopener noreferrer" class="btn btn-whatsapp btn-sm">
                  <i class="bi bi-whatsapp me-1"></i>Open WhatsApp Order Summary
                </a>
              </div>`
            : ""
        }

        ${
          accessToken
            ? `<div class="alert alert-light border text-start mb-4">
                <div class="fw-bold small text-uppercase text-muted mb-1"><i class="bi bi-shield-lock me-1 text-success"></i>Your Private Order Access Key</div>
                <p class="small text-muted mb-2">Save this key to view your order history anytime on the Customer Profile page (we never expose your orders using your phone number alone).</p>
                <div class="input-group">
                  <input type="text" class="form-control fw-bold" id="copy-access-token" value="${EcoAPI.escapeHtml(accessToken)}" readonly />
                  <button class="btn btn-eco-outline" type="button" onclick="navigator.clipboard.writeText(document.getElementById('copy-access-token').value); EcoAPI.showToast('Access key copied!');">
                    Copy Key
                  </button>
                </div>
              </div>`
            : ""
        }

        <div class="d-flex justify-content-center gap-3 flex-wrap">
          <a href="/profile" class="btn btn-eco">Track My Orders</a>
          <a href="/shop" class="btn btn-eco-outline">Continue Shopping</a>
        </div>
      </div>
    `;
  }

  // OPTION 1: WHATSAPP ORDER
  whatsappBtn?.addEventListener("click", async () => {
    if (isSubmitting) return;
    const payload = collectPayload("whatsapp_manual");
    if (!payload) return;

    isSubmitting = true;
    whatsappBtn.disabled = true;
    whatsappBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Saving Order...`;

    try {
      const res = await EcoAPI.request("/api/orders", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      saveAccessToken(res.customer_access_token);
      showConfirmation({
        order: res.order,
        accessToken: res.customer_access_token,
        whatsappUrl: res.whatsapp_url,
        paid: false,
      });
      // Redirect / open WhatsApp with URL-encoded order summary
      if (res.whatsapp_url) {
        window.open(res.whatsapp_url, "_blank", "noopener,noreferrer");
      }
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
      whatsappBtn.disabled = false;
      whatsappBtn.innerHTML = `<i class="bi bi-whatsapp me-2"></i>Order via WhatsApp`;
    } finally {
      isSubmitting = false;
    }
  });

  // OPTION 2: RAZORPAY ONLINE PAYMENT (Direct Razorpay.me link or Razorpay API Checkout)
  razorpayBtn?.addEventListener("click", async () => {
    if (isSubmitting) return;
    const payload = collectPayload("razorpay");
    if (!payload) return;

    isSubmitting = true;
    razorpayBtn.disabled = true;
    razorpayBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Preparing Razorpay...`;

    try {
      const res = await EcoAPI.request("/api/orders", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      saveAccessToken(res.customer_access_token);

      // Direct Razorpay.me dynamic-amount link (https://razorpay.me/@ravirahul601/{amount})
      if (res.razorpay_me_url) {
        showConfirmation({
          order: res.order,
          accessToken: res.customer_access_token,
          whatsappUrl: null,
          razorpayMeUrl: res.razorpay_me_url,
          paid: false,
        });
        window.open(res.razorpay_me_url, "_blank", "noopener,noreferrer");
        return;
      }

      if (typeof Razorpay === "undefined") {
        throw new Error("Razorpay checkout script failed to load. Please refresh or use WhatsApp Order.");
      }

      const rp = res.razorpay;
      if (!rp || !rp.key_id || !rp.razorpay_order_id) {
        throw new Error("Razorpay order could not be initialized.");
      }

      const options = {
        key: rp.key_id,
        amount: rp.amount,
        currency: rp.currency || "INR",
        name: "TerraLeaf EcoStore",
        description: `Order ${res.order.order_number}`,
        order_id: rp.razorpay_order_id,
        prefill: {
          name: payload.customer_name,
          contact: payload.mobile_number,
        },
        theme: { color: "#1f4e3d" },
        handler: async function (response) {
          try {
            const verifyRes = await EcoAPI.request("/api/payments/razorpay/verify", {
              method: "POST",
              body: JSON.stringify({
                order_id: res.order.id,
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
              }),
            });
            showConfirmation({
              order: verifyRes.order,
              accessToken: res.customer_access_token,
              whatsappUrl: null,
              paid: true,
            });
          } catch (verifyErr) {
            EcoAPI.showToast(`Payment verification failed: ${verifyErr.message}`, "error");
          }
        },
        modal: {
          ondismiss: function () {
            EcoAPI.showToast("Payment cancelled. Your order remains pending.", "error");
            razorpayBtn.disabled = false;
            razorpayBtn.innerHTML = `<i class="bi bi-credit-card me-2"></i>Pay Online (Razorpay)`;
            // Generate a fresh key for next attempt
            sessionIdempotencyKey = `chk_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
          },
        },
      };

      const rzp = new Razorpay(options);
      rzp.open();
    } catch (err) {
      EcoAPI.showToast(err.message, "error");
      razorpayBtn.disabled = false;
      razorpayBtn.innerHTML = `<i class="bi bi-credit-card me-2"></i>Pay Online (Razorpay)`;
    } finally {
      isSubmitting = false;
    }
  });

  renderSummary();
});
