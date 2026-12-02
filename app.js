let currentUser = null;
let adminCache = null;
let statusChartInstance = null;
let categoryChartInstance = null;

function showToast(msg, type = "success") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = `toast ${type}`;
  setTimeout(() => { el.className = "toast hidden"; }, 4000);
}

async function apiRequest(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...options,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function navigate(viewName) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
  const targetView = document.getElementById(`view-${viewName}`);
  if (targetView) targetView.classList.add("active");
  const activeBtn = document.querySelector(`.nav-btn[data-view="${viewName}"]`);
  if (activeBtn) activeBtn.classList.add("active");

  if (viewName === "home") loadPublicSummary();
  if (viewName === "donor") loadDonorDashboard();
  if (viewName === "ngo") loadNgoDashboard();
  if (viewName === "admin") loadAdminDashboard();
}

function updateNavForUser() {
  document.querySelectorAll(".guest-only").forEach((b) => b.classList.toggle("hidden", !!currentUser));
  document.querySelectorAll(".role-donor").forEach((b) => b.classList.toggle("hidden", currentUser?.role !== "donor"));
  document.querySelectorAll(".role-ngo").forEach((b) => b.classList.toggle("hidden", currentUser?.role !== "ngo"));
  document.querySelectorAll(".role-admin").forEach((b) => b.classList.toggle("hidden", currentUser?.role !== "admin"));
  const greeting = document.getElementById("userGreeting");
  const logoutBtn = document.getElementById("logoutBtn");
  if (currentUser) {
    greeting.textContent = `${currentUser.full_name} (${currentUser.role.toUpperCase()})`;
    greeting.classList.remove("hidden");
    logoutBtn.classList.remove("hidden");
  } else {
    greeting.classList.add("hidden");
    logoutBtn.classList.add("hidden");
  }
}

async function checkSession() {
  try {
    const data = await apiRequest("/api/auth/me");
    currentUser = data.authenticated ? data.user : null;
  } catch (e) {
    currentUser = null;
  }
  updateNavForUser();
}

async function loadPublicSummary() {
  try {
    const data = await apiRequest("/api/public/summary");
    document.getElementById("pub-donors").textContent = data.stats.donors;
    document.getElementById("pub-ngos").textContent = data.stats.ngos;
    document.getElementById("pub-donations").textContent = data.stats.donations;
    document.getElementById("pub-matched").textContent = data.stats.meals_rescued;
    document.getElementById("pub-delivered").textContent = data.stats.meals_delivered;

    const tbody = document.getElementById("publicNgoTable");
    if (!data.ngos.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted">No verified NGOs registered yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = data.ngos.map((n) => {
      const avail = n.max_capacity - n.current_load;
      return `<tr>
        <td><strong>${n.ngo_name}</strong></td>
        <td>${n.address}, ${n.city}</td>
        <td><span class="pill-green">${n.food_preference}</span></td>
        <td>${n.service_area_km} km</td>
        <td><strong>${avail}</strong> / ${n.max_capacity} meals</td>
        <td>${n.available_volunteers}</td>
      </tr>`;
    }).join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function switchAuthTab(tab, btn) {
  document.querySelectorAll("#view-auth .tab-btn").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  ["login", "reg-donor", "reg-ngo"].forEach((id) => {
    document.getElementById(`auth-${id}`).classList.toggle("hidden", id !== tab);
  });
}

async function handleLogin(e) {
  e.preventDefault();
  try {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: document.getElementById("loginEmail").value,
        password: document.getElementById("loginPassword").value,
      }),
    });
    currentUser = data.user;
    updateNavForUser();
    showToast(`Welcome back, ${currentUser.full_name}!`);
    navigate(currentUser.role);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleDonorRegister(e) {
  e.preventDefault();
  try {
    await apiRequest("/api/auth/register/donor", {
      method: "POST",
      body: JSON.stringify({
        full_name: document.getElementById("dFullName").value,
        email: document.getElementById("dEmail").value,
        password: document.getElementById("dPassword").value,
        phone: document.getElementById("dPhone").value,
        organization_name: document.getElementById("dOrgName").value,
        donor_type: document.getElementById("dType").value,
        address: document.getElementById("dAddress").value,
        city: document.getElementById("dCity").value,
        latitude: document.getElementById("dLat").value,
        longitude: document.getElementById("dLon").value,
      }),
    });
    await checkSession();
    showToast("Donor account created!");
    navigate("donor");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleNgoRegister(e) {
  e.preventDefault();
  try {
    await apiRequest("/api/auth/register/ngo", {
      method: "POST",
      body: JSON.stringify({
        full_name: document.getElementById("nFullName").value,
        email: document.getElementById("nEmail").value,
        password: document.getElementById("nPassword").value,
        phone: document.getElementById("nPhone").value,
        ngo_name: document.getElementById("nNgoName").value,
        registration_number: document.getElementById("nRegNo").value,
        address: document.getElementById("nAddress").value,
        city: document.getElementById("nCity").value,
        service_area_km: document.getElementById("nServiceArea").value,
        food_preference: document.getElementById("nFoodPref").value,
        max_capacity: document.getElementById("nCapacity").value,
        available_volunteers: document.getElementById("nVolunteers").value,
        latitude: document.getElementById("nLat").value,
        longitude: document.getElementById("nLon").value,
      }),
    });
    await checkSession();
    showToast("NGO account registered!");
    navigate("ngo");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function logoutUser() {
  await apiRequest("/api/auth/logout", { method: "POST" });
  currentUser = null;
  updateNavForUser();
  showToast("Logged out.");
  navigate("home");
}

function setDefaultDonationTimes() {
  const now = new Date();
  const expiry = new Date(now.getTime() + 4 * 60 * 60 * 1000);
  const toLocalInput = (d) => {
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };
  document.getElementById("prepTime").value = toLocalInput(now);
  document.getElementById("expiryTime").value = toLocalInput(expiry);
}

async function loadDonorDashboard() {
  try {
    const data = await apiRequest("/api/donor/donations");
    const d = data.donor;
    document.getElementById("donorHeaderTitle").textContent = `${d.organization_name} (${d.donor_type})`;
    document.getElementById("donorHeaderSub").textContent = `${d.address}, ${d.city}`;

    if (!document.getElementById("pickupAddr").value) {
      document.getElementById("pickupAddr").value = `${d.address}, ${d.city}`;
      document.getElementById("pickupLat").value = d.latitude;
      document.getElementById("pickupLon").value = d.longitude;
    }
    if (!document.getElementById("prepTime").value) setDefaultDonationTimes();

    const container = document.getElementById("donorHistoryList");
    if (!data.donations.length) {
      container.innerHTML = `<p class="muted">No donations submitted yet. Use the form above to post surplus food.</p>`;
      return;
    }

    container.innerHTML = data.donations.map((item) => {
      const matchesHtml = item.matches.length
        ? item.matches.map((m) => `<li><strong>${m.ngo_name}</strong> — <strong>${m.allocated_meals} meals</strong> (${m.distance_km} km | Score: <strong>${m.match_score}/100</strong>) <span class="status-badge status-${m.decision_status}">${m.decision_status}</span></li>`).join("")
        : `<li class="muted">Awaiting available NGO capacity</li>`;
      const historyHtml = item.tracking_history.map((h) => `<li><code>${h.timestamp}</code> — <strong>${h.status}</strong>: ${h.notes || ""}</li>`).join("");
      return `<div class="item-card">
        <div class="item-top">
          <div>
            <h4>${item.food_name} <span class="pill-green">${item.food_category}</span></h4>
            <small class="muted">Quantity: <strong>${item.quantity_meals} meals</strong> (${item.allocated_meals} matched) • Pickup: ${item.pickup_address}</small><br/>
            <small class="muted">Prepared: ${item.preparation_time} • Safe Until: ${item.expiry_time}</small>
          </div>
          <span class="status-badge status-${item.status}">${item.status}</span>
        </div>
        <div class="sub-list"><strong>AI NGO Allocation(s):</strong><ul>${matchesHtml}</ul></div>
        <div class="sub-list" style="border-left-color:#94a3b8;"><strong>Tracking Log:</strong><ul>${historyHtml}</ul></div>
      </div>`;
    }).join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleCreateDonation(e) {
  e.preventDefault();
  try {
    const res = await apiRequest("/api/donor/donations", {
      method: "POST",
      body: JSON.stringify({
        food_name: document.getElementById("foodName").value,
        description: document.getElementById("foodDesc").value,
        quantity_meals: document.getElementById("foodQty").value,
        food_category: document.getElementById("foodCat").value,
        preparation_time: document.getElementById("prepTime").value,
        expiry_time: document.getElementById("expiryTime").value,
        pickup_address: document.getElementById("pickupAddr").value,
        latitude: document.getElementById("pickupLat").value,
        longitude: document.getElementById("pickupLon").value,
      }),
    });
    const ai = res.ai_matching;
    document.getElementById("aiResultBox").innerHTML = `
      <p><strong>Engine:</strong> ${ai.engine_type}</p>
      <p><strong>Urgency:</strong> ${ai.urgency_level} (${ai.remaining_hours} hrs remaining)</p>
      <p><strong>Smart Food Splitting:</strong> ${ai.is_split ? "YES — Split across " + ai.allocations.length + " NGOs" : "Single NGO Allocation"}</p>
      <p><strong>Allocated:</strong> ${ai.allocated_meals} / ${ai.total_meals} meals</p>
      <hr style="margin:0.75rem 0; border:none; border-top:1px solid #e2e8f0;" />
      <strong>Ranked NGO Candidates:</strong>
      <ul style="margin-left:1.1rem; margin-top:0.4rem;">
        ${ai.ranked_candidates.length ? ai.ranked_candidates.map((c) =>
          `<li>#${c.rank} <strong>${c.ngo_name}</strong> — Score: <strong>${c.match_score}</strong> | Dist: ${c.distance_km} km | Avail Cap: ${c.available_capacity} | <strong>Allocated: ${c.allocated_meals} meals</strong></li>`
        ).join("") : "<li>No eligible NGOs within service radius with available capacity.</li>"}
      </ul>`;
    showToast("Donation submitted and matched!");
    document.getElementById("foodName").value = "";
    document.getElementById("foodDesc").value = "";
    document.getElementById("foodQty").value = "";
    loadDonorDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function loadNgoDashboard() {
  try {
    const data = await apiRequest("/api/ngo/requests");
    const n = data.ngo;
    document.getElementById("ngoHeaderTitle").textContent = n.ngo_name;
    document.getElementById("ngoHeaderSub").textContent = `Reg: ${n.registration_number || "N/A"} • ${n.address}, ${n.city}`;
    document.getElementById("profAddress").value = n.address;
    document.getElementById("profCity").value = n.city;
    document.getElementById("profServiceArea").value = n.service_area_km;
    document.getElementById("profFoodPref").value = n.food_preference;
    document.getElementById("profMaxCap").value = n.max_capacity;
    document.getElementById("profCurLoad").value = n.current_load;
    document.getElementById("profVolunteers").value = n.available_volunteers;

    const avail = Math.max(0, n.max_capacity - n.current_load);
    const pct = Math.min(100, Math.round((n.current_load / Math.max(1, n.max_capacity)) * 100));
    document.getElementById("capUsedLabel").textContent = `${n.current_load} / ${n.max_capacity} meals occupied (${pct}%)`;
    document.getElementById("capAvailLabel").textContent = `${avail} meals available`;
    document.getElementById("capProgressFill").style.width = `${pct}%`;

    const list = document.getElementById("ngoRequestsList");
    if (!data.requests.length) {
      list.innerHTML = `<p class="muted">No donation requests assigned to your NGO yet.</p>`;
      return;
    }

    list.innerHTML = data.requests.map((r) => {
      let actionsHtml = "";
      if (r.decision_status === "Proposed") {
        actionsHtml = `<button class="btn btn-primary btn-sm" onclick="respondMatch(${r.id}, 'accept')">Accept (${r.allocated_meals} meals)</button>
                       <button class="btn btn-danger btn-sm" onclick="respondMatch(${r.id}, 'reject')">Reject</button>`;
      } else if (r.decision_status === "Accepted") {
        actionsHtml = `<button class="btn btn-primary btn-sm" onclick="updateMatchStatus(${r.id}, 'Collected')">Mark Collected</button>`;
      } else if (r.decision_status === "Collected") {
        actionsHtml = `<button class="btn btn-primary btn-sm" onclick="updateMatchStatus(${r.id}, 'Delivered')">Mark Delivered</button>`;
      }
      return `<div class="item-card">
        <div class="item-top">
          <div>
            <h4>${r.food_name} <span class="pill-green">${r.food_category}</span></h4>
            <small class="muted">Donor: <strong>${r.donor_org}</strong> (${r.donor_phone || "No phone"}) • Distance: <strong>${r.distance_km} km</strong></small><br/>
            <small class="muted">Allocated Share: <strong>${r.allocated_meals} meals</strong> (of ${r.total_donation_meals} total) • AI Score: <strong>${r.match_score}/100</strong></small><br/>
            <small class="muted">Pickup: ${r.pickup_address} • Safe Until: ${r.expiry_time}</small>
          </div>
          <div style="display:flex; gap:0.5rem; align-items:center; flex-wrap:wrap;">
            <span class="status-badge status-${r.decision_status}">${r.decision_status}</span>
            ${actionsHtml}
          </div>
        </div>
      </div>`;
    }).join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleUpdateNgoProfile(e) {
  e.preventDefault();
  try {
    await apiRequest("/api/ngo/profile", {
      method: "PUT",
      body: JSON.stringify({
        address: document.getElementById("profAddress").value,
        city: document.getElementById("profCity").value,
        service_area_km: document.getElementById("profServiceArea").value,
        food_preference: document.getElementById("profFoodPref").value,
        max_capacity: document.getElementById("profMaxCap").value,
        available_volunteers: document.getElementById("profVolunteers").value,
      }),
    });
    showToast("NGO profile & capacity updated.");
    loadNgoDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function respondMatch(matchId, action) {
  try {
    const res = await apiRequest(`/api/ngo/requests/${matchId}/respond`, {
      method: "POST",
      body: JSON.stringify({ action }),
    });
    showToast(res.message);
    loadNgoDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function updateMatchStatus(matchId, status) {
  try {
    const res = await apiRequest(`/api/ngo/requests/${matchId}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
    showToast(res.message);
    loadNgoDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function loadAdminDashboard() {
  try {
    const data = await apiRequest("/api/admin/overview");
    adminCache = data;
    const s = data.stats;
    document.getElementById("adminStatsGrid").innerHTML = `
      <div class="stat-card"><span class="stat-label">Total Donors</span><strong class="stat-value">${s.total_donors}</strong></div>
      <div class="stat-card"><span class="stat-label">Total NGOs</span><strong class="stat-value">${s.total_ngos}</strong></div>
      <div class="stat-card"><span class="stat-label">Total Donations</span><strong class="stat-value">${s.total_donations}</strong></div>
      <div class="stat-card"><span class="stat-label">Meals Donated</span><strong class="stat-value">${s.total_meals_donated}</strong></div>
      <div class="stat-card"><span class="stat-label">Meals Delivered</span><strong class="stat-value">${s.total_meals_delivered}</strong></div>
      <div class="stat-card"><span class="stat-label">Smart-Split Donations</span><strong class="stat-value">${s.split_donations_count}</strong></div>
    `;
    renderAdminCharts(data.status_breakdown, data.category_breakdown);
    renderAdminSubTab("donations");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderAdminCharts(statusData, catData) {
  if (statusChartInstance) statusChartInstance.destroy();
  if (categoryChartInstance) categoryChartInstance.destroy();
  const statusLabels = ["Pending", "Matched", "Accepted", "Collected", "Delivered"];
  statusChartInstance = new Chart(document.getElementById("statusChart"), {
    type: "bar",
    data: {
      labels: statusLabels,
      datasets: [{ label: "Donations", data: statusLabels.map((k) => statusData[k] || 0), backgroundColor: ["#f59e0b", "#0284c7", "#22c55e", "#7c3aed", "#15803d"] }],
    },
    options: { responsive: true, plugins: { legend: { display: false } } },
  });
  const catLabels = Object.keys(catData).length ? Object.keys(catData) : ["Vegetarian", "Non-Vegetarian"];
  categoryChartInstance = new Chart(document.getElementById("categoryChart"), {
    type: "doughnut",
    data: { labels: catLabels, datasets: [{ data: catLabels.map((k) => catData[k] || 0), backgroundColor: ["#16a34a", "#ea580c"] }] },
    options: { responsive: true },
  });
}

function switchAdminTab(tab, btn) {
  document.querySelectorAll("#view-admin .tab-btn").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderAdminSubTab(tab);
}

function renderAdminSubTab(tab) {
  if (!adminCache) return;
  const el = document.getElementById("adminTabContent");
  if (tab === "donations") {
    el.innerHTML = `<table><thead><tr><th>ID</th><th>Donor</th><th>Food</th><th>Category</th><th>Meals (Matched/Total)</th><th>Expiry</th><th>Status</th></tr></thead><tbody>
      ${adminCache.donations.map((d) => `<tr><td>#${d.id}</td><td>${d.donor_org}</td><td><strong>${d.food_name}</strong></td><td>${d.food_category}</td><td>${d.allocated_meals} / ${d.quantity_meals}</td><td>${d.expiry_time}</td><td><span class="status-badge status-${d.status}">${d.status}</span></td></tr>`).join("") || `<tr><td colspan="7" class="muted">No donations yet.</td></tr>`}
    </tbody></table>`;
  } else if (tab === "matches") {
    el.innerHTML = `<table><thead><tr><th>Match ID</th><th>Donation</th><th>Donor</th><th>Assigned NGO</th><th>Allocated Meals</th><th>Distance</th><th>AI Score</th><th>Status</th></tr></thead><tbody>
      ${adminCache.matching_results.map((m) => `<tr><td>#${m.id}</td><td>${m.food_name}</td><td>${m.donor_org}</td><td><strong>${m.ngo_name}</strong></td><td>${m.allocated_meals} / ${m.total_meals}</td><td>${m.distance_km} km</td><td><strong>${m.match_score}</strong></td><td><span class="status-badge status-${m.decision_status}">${m.decision_status}</span></td></tr>`).join("") || `<tr><td colspan="8" class="muted">No matching records yet.</td></tr>`}
    </tbody></table>`;
  } else if (tab === "ngos") {
    el.innerHTML = `<table><thead><tr><th>NGO Name</th><th>City</th><th>Pref</th><th>Capacity (Load/Max)</th><th>Volunteers</th><th>Verified</th><th>Action</th></tr></thead><tbody>
      ${adminCache.ngos.map((n) => `<tr><td><strong>${n.ngo_name}</strong></td><td>${n.city}</td><td>${n.food_preference}</td><td>${n.current_load} / ${n.max_capacity}</td><td>${n.available_volunteers}</td><td>${n.verified ? "Yes" : "No"}</td><td><button class="btn btn-secondary btn-sm" onclick="toggleNgoVerify(${n.id})">${n.verified ? "Unverify" : "Verify"}</button></td></tr>`).join("")}
    </tbody></table>`;
  } else if (tab === "donors") {
    el.innerHTML = `<table><thead><tr><th>Organization</th><th>Type</th><th>Contact</th><th>Email</th><th>City</th></tr></thead><tbody>
      ${adminCache.donors.map((d) => `<tr><td><strong>${d.organization_name}</strong></td><td>${d.donor_type}</td><td>${d.full_name}</td><td>${d.email}</td><td>${d.city}</td></tr>`).join("")}
    </tbody></table>`;
  } else if (tab === "users") {
    el.innerHTML = `<table><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead><tbody>
      ${adminCache.users.map((u) => `<tr><td>#${u.id}</td><td>${u.full_name}</td><td>${u.email}</td><td>${u.role.toUpperCase()}</td><td>${u.is_active ? "Active" : "Suspended"}</td><td><button class="btn btn-outline-sm" onclick="toggleUserActive(${u.id})">${u.is_active ? "Suspend" : "Activate"}</button></td></tr>`).join("")}
    </tbody></table>`;
  } else if (tab === "logs") {
    el.innerHTML = `<table><thead><tr><th>Timestamp</th><th>Donation</th><th>Status</th><th>Notes</th><th>Actor</th></tr></thead><tbody>
      ${adminCache.tracking_logs.map((l) => `<tr><td><code>${l.timestamp}</code></td><td>${l.food_name}</td><td><span class="status-badge status-${l.status}">${l.status}</span></td><td>${l.notes || ""}</td><td>${l.actor_name || "System"}</td></tr>`).join("") || `<tr><td colspan="5" class="muted">No tracking logs yet.</td></tr>`}
    </tbody></table>`;
  }
}

async function toggleUserActive(userId) {
  try {
    const res = await apiRequest(`/api/admin/users/${userId}/toggle-active`, { method: "POST" });
    showToast(res.message);
    loadAdminDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function toggleNgoVerify(ngoId) {
  try {
    const res = await apiRequest(`/api/admin/ngos/${ngoId}/verify`, { method: "POST" });
    showToast(res.message);
    loadAdminDashboard();
  } catch (err) {
    showToast(err.message, "error");
  }
}

window.addEventListener("DOMContentLoaded", async () => {
  await checkSession();
  loadPublicSummary();
});
