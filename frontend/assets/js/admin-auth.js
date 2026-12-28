/**
 * TerraLeaf EcoStore — Admin JWT Authentication & Protected API Helper
 */
const AdminAuth = (() => {
  const TOKEN_KEY = "terraleaf_admin_jwt";
  const USER_KEY = "terraleaf_admin_user";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  function getUsername() {
    return localStorage.getItem(USER_KEY) || "Admin";
  }

  function setSession(token, username) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, username || "Admin");
  }

  function logout() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    window.location.href = "/admin/login";
  }

  async function request(path, options = {}) {
    const token = getToken();
    if (!token) {
      window.location.href = "/admin/login";
      throw new Error("Admin session required.");
    }
    const headers = Object.assign(
      { Authorization: `Bearer ${token}` },
      options.headers || {}
    );
    try {
      return await EcoAPI.request(path, { ...options, headers });
    } catch (err) {
      if (err.status === 401) {
        logout();
      }
      throw err;
    }
  }

  async function requireAuth() {
    if (!getToken()) {
      window.location.href = "/admin/login";
      return null;
    }
    try {
      const me = await request("/api/admin/me");
      const nameEl = document.getElementById("admin-username-display");
      if (nameEl) nameEl.textContent = me.username;
      return me;
    } catch {
      return null;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("admin-logout-btn")?.addEventListener("click", logout);
    document.getElementById("sidebar-toggle-btn")?.addEventListener("click", () => {
      document.querySelector(".admin-sidebar")?.classList.toggle("open");
    });
  });

  return { getToken, getUsername, setSession, logout, request, requireAuth };
})();
