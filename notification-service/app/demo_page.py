DEMO_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Real-Time Notification Service</title>
<style>
  :root { color-scheme: light dark; font-family: system-ui, sans-serif; }
  body { max-width: 760px; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }
  h1 { font-size: 1.6rem; margin-bottom: .25rem; }
  .muted { opacity: .7; }
  form { display: flex; gap: .5rem; flex-wrap: wrap; margin: 1rem 0; }
  input { flex: 1 1 180px; padding: .55rem .7rem; border: 1px solid #8886; border-radius: 6px; font: inherit; }
  button { padding: .55rem 1rem; border: 0; border-radius: 6px; background: #2563eb; color: #fff; font: inherit; cursor: pointer; }
  button:disabled { opacity: .6; }
  table { width: 100%; border-collapse: collapse; font-size: .92rem; }
  th, td { text-align: left; padding: .45rem .4rem; border-bottom: 1px solid #8884; }
  .SENT { color: #16a34a; font-weight: 600; }
  .PENDING { color: #ca8a04; font-weight: 600; }
  .FAILED { color: #dc2626; font-weight: 600; }
  code { font-size: .9em; }
</style>
</head>
<body>
<h1>Real-Time Notification Service</h1>
<p class="muted">Sign up a test user. The Node.js User Service publishes a
<code>USER_SIGNED_UP</code> event to a Redis Stream, the Python consumer group
reads it, stores it in PostgreSQL, sends a welcome notification and
acknowledges it with <code>XACK</code>.</p>

<form id="signup">
  <input name="name" placeholder="Name" required maxlength="100">
  <input name="email" type="email" placeholder="Email (any test address)" required maxlength="255">
  <button>Sign up</button>
</form>
<p id="status" class="muted" role="status"></p>

<h2>Latest notifications</h2>
<table>
  <thead><tr><th>Status</th><th>Message</th><th>Retries</th><th>Sent at</th></tr></thead>
  <tbody id="rows"><tr><td colspan="4" class="muted">Loading...</td></tr></tbody>
</table>
<p class="muted">API docs: <a href="/docs">/docs</a> &middot; Health: <a href="/health">/health</a></p>

<script>
const rows = document.getElementById("rows");
const status = document.getElementById("status");

function cell(text, cls) {
  const td = document.createElement("td");
  td.textContent = text == null ? "" : text;
  if (cls) td.className = cls;
  return td;
}

async function load() {
  try {
    const res = await fetch("/notifications");
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || res.statusText);
    rows.replaceChildren();
    if (!data.notifications.length) {
      const tr = document.createElement("tr");
      tr.append(cell("No notifications yet.", "muted"));
      tr.firstChild.colSpan = 4;
      rows.append(tr);
    }
    for (const n of data.notifications.slice(0, 20)) {
      const tr = document.createElement("tr");
      tr.append(cell(n.status, n.status), cell(n.message), cell(n.retry_count),
                cell(n.sent_at ? new Date(n.sent_at + "Z").toLocaleString() : "-"));
      rows.append(tr);
    }
  } catch (e) {
    rows.replaceChildren();
    const tr = document.createElement("tr");
    tr.append(cell("Could not load notifications: " + e.message, "FAILED"));
    tr.firstChild.colSpan = 4;
    rows.append(tr);
  }
}

document.getElementById("signup").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const button = form.querySelector("button");
  button.disabled = true;
  status.textContent = "Publishing event...";
  try {
    const res = await fetch("/users/signup", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({name: form.name.value, email: form.email.value})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    status.textContent = "Event published for " + data.user.name + " (" + data.user.user_id + ").";
    form.reset();
    await load();
  } catch (e) {
    status.textContent = "Signup failed: " + e.message;
  } finally {
    button.disabled = false;
  }
});

load();
</script>
</body>
</html>
"""
