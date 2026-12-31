let seen = null;
async function checkOrders() {
    const r = await fetch("/api/orders");
    if (!r.ok) return;
    const { orders } = await r.json();
    const pending = orders.filter(o => o.status === "Pending");
    const fresh = pending.filter(o => !seen || !seen.has(o.id));
    seen = new Set(pending.map(o => o.id));
    if (!fresh.length) return;
    const note = document.createElement("a");
    note.href = "/orders";
    note.className = "order-pop";
    note.setAttribute("role", "status");
    note.textContent = fresh.length + " order(s) waiting for review";
    document.body.append(note);
    setTimeout(() => note.remove(), 8000);
}
checkOrders();
setInterval(checkOrders, 15000);
