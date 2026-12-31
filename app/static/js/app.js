
"use strict";

/* =====================================
   PHARMAOPS FRONTEND
   Connects the website to Flask APIs
===================================== */

const API = "";
let currentUser = null;
let csrfToken = null;

async function ensureCsrf() {
    if (!csrfToken) {
        const response = await fetch("/api/auth/csrf", {credentials: "same-origin"});
        const data = await response.json();
        csrfToken = data.csrf_token;
    }
    return csrfToken;
}


async function initializeAuthentication() {
    try {
        const data = await apiRequest("/api/auth/me");
        currentUser = data.user;
        document.getElementById("login-overlay").classList.add("hidden");
        document.getElementById("current-user-label").textContent =
            `${currentUser.username} (${currentUser.role})`;
        document.getElementById("profile-avatar").textContent =
            currentUser.username.charAt(0).toUpperCase();
        applyRoleVisibility();
        refreshDashboard();
    } catch {
        currentUser = null;
        document.getElementById("login-overlay").classList.remove("hidden");
    }
}


function applyRoleVisibility() {
    const isAdmin = ["admin", "manager"].includes(currentUser?.role?.toLowerCase());
    document.querySelectorAll(
        "#add-medicine-form button, #add-supplier-form button, #add-batch-form button"
    ).forEach(element => {
        element.disabled = !isAdmin;
    });
}


/* ---------- GENERAL HELPERS ---------- */

async function apiRequest(url, options = {}) {

    const method = (options.method || "GET").toUpperCase();
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
        options.headers = {...(options.headers || {}), "X-CSRF-Token": await ensureCsrf()};
    }
    const response = await fetch(API + url, {
        credentials: "same-origin",
        ...options,
        headers: {
            ...(options.body ? {
                "Content-Type": "application/json"
            } : {}),
            ...options.headers
        }
    });

    const text = await response.text();

    let data;

    try {
        data = text ? JSON.parse(text) : {};
    } catch {
        throw new Error("Server returned an unexpected response.");
    }

    if (!response.ok) {
        throw new Error(data.error || data.message || "Request failed.");
    }

    return data;
}


function getList(data, possibleKeys) {

    if (Array.isArray(data)) return data;

    for (const key of possibleKeys) {
        if (Array.isArray(data?.[key])) {
            return data[key];
        }
    }

    return [];
}


function safe(value) {

    if (value === null || value === undefined || value === "") {
        return "-";
    }

    return String(value);
}


function escapeHTML(value) {

    return String(safe(value))
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}


function showToast(message) {

    const toast = document.getElementById("toast");

    toast.textContent = message;
    toast.classList.add("show");

    setTimeout(() => {
        toast.classList.remove("show");
    }, 3000);
}


function showError(error) {

    console.error(error);

    showToast(error.message || "Something went wrong.");
}


function setTable(id, rows, emptyMessage, columns) {

    const table = document.getElementById(id);

    if (!table) return;

    if (!rows.length) {
        table.innerHTML = `
            <tr>
                <td colspan="${columns}">
                    ${escapeHTML(emptyMessage)}
                </td>
            </tr>
        `;
        return;
    }

    table.innerHTML = rows.join("");
}


function toggleForm(id) {

    document.getElementById(id).classList.toggle("hidden");
}


function formDataToObject(form) {

    const result = {};

    new FormData(form).forEach((value, key) => {

        const trimmed = value.trim();

        if (trimmed === "") return;

        result[key] = trimmed;
    });

    return result;
}


/* ---------- PAGE NAVIGATION ---------- */

function showPage(pageName) {

    document.querySelectorAll(".page").forEach(page => {
        page.classList.remove("active");
    });

    document.querySelectorAll(".nav-item[data-page]").forEach(button => {
        button.classList.remove("active");
    });

    const page = document.getElementById(pageName);

    if (!page) return;

    page.classList.add("active");

    const nav = document.querySelector(
        `.nav-item[data-page="${pageName}"]`
    );

    if (nav) nav.classList.add("active");

    const headings = {
        dashboard: "Dashboard",
        medicines: "Medicine Management",
        suppliers: "Supplier Management",
        batches: "Batch Management",
        stock: "Stock Movements",
        alerts: "Inventory Alerts",
        health: "System Health"
    };

    document.getElementById("page-heading").textContent =
        headings[pageName] || "PharmaOps";

    const loaders = {
        dashboard: refreshDashboard,
        medicines: loadMedicines,
        suppliers: loadSuppliers,
        batches: loadBatches,
        stock: loadMovements,
        alerts: loadAlerts,
        health: loadHealth
    };

    if (loaders[pageName]) {
        loaders[pageName]();
    }
}


document.querySelectorAll(".nav-item[data-page]").forEach(button => {

    button.addEventListener("click", () => {
        showPage(button.dataset.page);
    });

});


/* ---------- MEDICINES ---------- */

async function loadMedicines() {

    try {

        const data = await apiRequest("/api/medicines");

        const medicines = getList(data, ["medicines", "items"]);

        setTable(
            "medicine-table",
            medicines.map(m => `
                <tr>
                    <td>${escapeHTML(m.id)}</td>
                    <td>${escapeHTML(m.name)}</td>
                    <td>${escapeHTML(m.generic_name)}</td>
                    <td>${escapeHTML(m.category)}</td>
                    <td>${escapeHTML(m.manufacturer)}</td>
                    <td>${escapeHTML(m.reorder_level)}</td>
                </tr>
            `),
            "No medicines found.",
            6
        );

        document.getElementById("medicine-count").textContent =
            medicines.length;

        setTable(
            "dashboard-medicines",
            medicines.slice(0, 5).map(m => `
                <tr>
                    <td>${escapeHTML(m.name)}</td>
                    <td>${escapeHTML(m.category)}</td>
                    <td>${escapeHTML(m.manufacturer)}</td>
                </tr>
            `),
            "No medicines available.",
            3
        );

    } catch (error) {
        showError(error);
    }
}


document.getElementById("add-medicine-form")
    .addEventListener("submit", async event => {

        event.preventDefault();

        try {

            const data = formDataToObject(event.target);

            data.reorder_level = Number(data.reorder_level || 10);

            if (data.supplier_id) {
                data.supplier_id = Number(data.supplier_id);
            }

            await apiRequest("/api/medicines", {
                method: "POST",
                body: JSON.stringify(data)
            });

            event.target.reset();

            document.getElementById("medicine-form")
                .classList.add("hidden");

            showToast("Medicine added successfully.");

            await loadMedicines();

            await loadBatches();

        } catch (error) {
            showError(error);
        }
    });


/* ---------- SUPPLIERS ---------- */

async function loadSuppliers() {

    try {

        const data = await apiRequest("/api/suppliers");

        const suppliers = getList(data, ["suppliers", "items"]);

        setTable(
            "supplier-table",
            suppliers.map(s => `
                <tr>
                    <td>${escapeHTML(s.id)}</td>
                    <td>${escapeHTML(s.name)}</td>
                    <td>${escapeHTML(s.email)}</td>
                    <td>${escapeHTML(s.phone)}</td>
                    <td>${escapeHTML(s.address)}</td>
                </tr>
            `),
            "No suppliers found.",
            5
        );

        document.getElementById("supplier-count").textContent =
            suppliers.length;

    } catch (error) {
        showError(error);
    }
}


document.getElementById("add-supplier-form")
    .addEventListener("submit", async event => {

        event.preventDefault();

        try {

            const data = formDataToObject(event.target);

            await apiRequest("/api/suppliers", {
                method: "POST",
                body: JSON.stringify(data)
            });

            event.target.reset();

            document.getElementById("supplier-form")
                .classList.add("hidden");

            showToast("Supplier added successfully.");

            await loadSuppliers();

        } catch (error) {
            showError(error);
        }
    });


/* ---------- BATCHES ---------- */

async function loadBatches() {

    try {

        const data = await apiRequest("/api/batches");

        const batches = getList(data, ["batches", "items"]);

        setTable(
            "batch-table",
            batches.map(b => `
                <tr>
                    <td>${escapeHTML(b.id)}</td>
                    <td>${escapeHTML(b.medicine)}</td>
                    <td>${escapeHTML(b.batch_number)}</td>
                    <td>${escapeHTML(b.quantity)}</td>
                    <td>${escapeHTML(b.expiry_date)}</td>
                </tr>
            `),
            "No batches found.",
            5
        );

        document.getElementById("batch-count").textContent =
            batches.length;

    } catch (error) {
        showError(error);
    }
}


document.getElementById("add-batch-form")
    .addEventListener("submit", async event => {

        event.preventDefault();

        try {

            const data = formDataToObject(event.target);

            data.medicine_id = Number(data.medicine_id);
            data.quantity = Number(data.quantity);

            await apiRequest("/api/batches", {
                method: "POST",
                body: JSON.stringify(data)
            });

            event.target.reset();

            document.getElementById("batch-form")
                .classList.add("hidden");

            showToast("Batch added successfully.");

            await loadBatches();

        } catch (error) {
            showError(error);
        }
    });


/* ---------- STOCK MOVEMENTS ---------- */

async function loadMovements() {

    try {

        const data = await apiRequest("/api/stock-movements");

        const movements = getList(data, ["movements", "items"]);

        setTable(
            "movement-table",
            movements.map(m => `
                <tr>
                    <td>${escapeHTML(m.id)}</td>
                    <td>${escapeHTML(m.medicine)}</td>
                    <td>${escapeHTML(m.batch_number)}</td>
                    <td>${escapeHTML(m.movement_type)}</td>
                    <td>${escapeHTML(m.quantity)}</td>
                    <td>${escapeHTML(m.username)}</td>
                    <td>${escapeHTML(m.created_at)}</td>
                </tr>
            `),
            "No stock movements found.",
            7
        );

    } catch (error) {
        showError(error);
    }
}


/* ---------- ALERTS ---------- */

async function loadAlerts() {

    try {

        const [listData, summary] = await Promise.all([
            apiRequest("/api/alerts"),
            apiRequest("/api/alerts/summary")
        ]);

        const alerts = getList(listData, ["alerts", "items"]);

        document.getElementById("active-alerts").textContent =
            summary.active_alerts ?? 0;

        document.getElementById("low-stock").textContent =
            summary.low_stock ?? 0;

        document.getElementById("expired").textContent =
            summary.expired ?? 0;

        document.getElementById("expiry-soon").textContent =
            summary.expiry_soon ?? 0;

        document.getElementById("alert-count").textContent =
            summary.active_alerts ?? 0;

        setTable(
            "alert-table",
            alerts.map(a => `
                <tr>
                    <td>${escapeHTML(a.id)}</td>
                    <td>${escapeHTML(a.medicine_id)}</td>
                    <td>${escapeHTML(a.alert_type)}</td>
                    <td>${escapeHTML(a.message)}</td>
                    <td>${escapeHTML(a.status)}</td>
                </tr>
            `),
            "No alerts available.",
            5
        );

    } catch (error) {
        showError(error);
    }
}


async function refreshAlerts() {

    try {

        await apiRequest("/api/alerts/refresh", {
            method: "POST"
        });

        showToast("Inventory alerts refreshed.");

        await loadAlerts();

    } catch (error) {
        showError(error);
    }
}


/* ---------- HEALTH ---------- */

async function loadHealth() {

    const container = document.getElementById("health-details");

    try {

        const data = await apiRequest("/health");

        container.innerHTML = `
            <h3 class="health-good">● System Healthy</h3>
            <p><strong>Application:</strong>
                ${escapeHTML(data.application)}</p>
            <p><strong>Database:</strong>
                ${escapeHTML(data.database)}</p>
            <p><strong>Status:</strong>
                ${escapeHTML(data.status)}</p>
        `;

        document.getElementById("dashboard-health").innerHTML =
            `<p class="health-good">● ${escapeHTML(data.status)}</p>
             <p>Database: ${escapeHTML(data.database)}</p>`;

    } catch (error) {

        container.innerHTML =
            '<p class="health-bad">● System unavailable</p>';

        document.getElementById("dashboard-health").innerHTML =
            '<p class="health-bad">● Backend unavailable</p>';

        showError(error);
    }
}


/* ---------- DASHBOARD ---------- */

async function refreshDashboard() {

    await Promise.allSettled([
        loadMedicines(),
        loadSuppliers(),
        loadBatches(),
        loadAlerts(),
        loadHealth()
    ]);

    showToast("Dashboard refreshed.");
}


/* ---------- INITIAL STARTUP ---------- */

document.addEventListener("DOMContentLoaded", () => {
    initializeAuthentication();
});


document.getElementById("login-form")
    .addEventListener("submit", async event => {
        event.preventDefault();
        const loginError = document.getElementById("login-error");
        loginError.textContent = "";

        try {
            const data = formDataToObject(event.target);
            const result = await apiRequest("/api/auth/login", {
                method: "POST",
                body: JSON.stringify(data)
            });
            currentUser = result.user;
            event.target.reset();
            document.getElementById("login-overlay").classList.add("hidden");
            document.getElementById("current-user-label").textContent =
                `${currentUser.username} (${currentUser.role})`;
            document.getElementById("profile-avatar").textContent =
                currentUser.username.charAt(0).toUpperCase();
            applyRoleVisibility();
            showToast("Login successful.");
            await refreshDashboard();
        } catch (error) {
            loginError.textContent =
                error.message || "Unable to sign in.";
        }
    });


document.getElementById("logout-button")
    .addEventListener("click", async () => {
        try {
            await apiRequest("/api/auth/logout", {
                method: "POST"
            });
            currentUser = null;
            document.getElementById("current-user-label").textContent = "";
            document.getElementById("login-overlay").classList.remove("hidden");
            showToast("Logged out successfully.");
            window.location.href = "/";
        } catch (error) {
            showError(error);
        }
    });
