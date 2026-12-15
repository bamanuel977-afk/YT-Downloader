const $ = (id) => document.getElementById(id);
let video = null,
  selectedHeight = null,
  poll = null;
function error(msg) {
  $("alert").textContent = msg;
  $("alert").classList.remove("hidden");
}
function clearError() {
  $("alert").classList.add("hidden");
}
function duration(s) {
  if (!s) return "Duration unavailable";
  s = Math.floor(s);
  let h = Math.floor(s / 3600),
    m = Math.floor((s % 3600) / 60),
    v = s % 60;
  return h
    ? `${h}:${String(m).padStart(2, "0")}:${String(v).padStart(2, "0")}`
    : `${m}:${String(v).padStart(2, "0")}`;
}
function eta(s) {
  if (s == null || !Number.isFinite(Number(s))) return "—";
  s = Math.max(0, Math.round(s));
  return s >= 3600
    ? `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`
    : s >= 60
      ? `${Math.floor(s / 60)}m ${s % 60}s`
      : `${s}s`;
}
$("lookup-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();
  $("inspect-btn").disabled = true;
  $("inspect-btn").textContent = "Inspecting…";
  $("video-panel").classList.add("hidden");
  $("progress-panel").classList.add("hidden");
  try {
    let r = await fetch("/api/info", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: $("video-url").value.trim() }),
    });
    let d = await r.json();
    if (!r.ok) throw Error(d.detail || "Could not inspect video");
    video = d;
    render(d);
  } catch (x) {
    error(x.message);
  } finally {
    $("inspect-btn").disabled = false;
    $("inspect-btn").textContent = "Inspect video →";
  }
});
function render(d) {
  $("video-title").textContent = d.title;
  $("video-channel").textContent = d.channel;
  $("video-duration").textContent = "◷ " + duration(d.duration);
  $("duration-badge").textContent = duration(d.duration);
  $("video-views").textContent = d.view_count
    ? "◉ " + Number(d.view_count).toLocaleString() + " views"
    : "Views unavailable";
  $("thumbnail").src = d.thumbnail || "";
  $("quality-grid").innerHTML = "";
  selectedHeight = null;
  let q = d.qualities || [];
  if (!q.length) {
    $("quality-grid").textContent = "No video resolutions were reported.";
    $("download-btn").disabled = true;
  } else
    q.forEach((v, i) => {
      let b = document.createElement("button");
      b.className = "quality-option";
      b.innerHTML = `<b>${v.label}</b><small>${v.estimated_size || "Size unavailable"}</small>`;
      b.onclick = () => choose(v, b);
      $("quality-grid").appendChild(b);
      if (i === 0) choose(v, b);
    });
  $("video-panel").classList.remove("hidden");
}
function choose(q, b) {
  selectedHeight = q.height;
  document
    .querySelectorAll(".quality-option")
    .forEach((x) => x.classList.remove("selected"));
  b.classList.add("selected");
  $("selected-summary").textContent = q.label + " video";
  $("selected-size").textContent = q.estimated_size
    ? "Approx. " + q.estimated_size + " · final size may differ"
    : "Estimated size unavailable";
  $("download-btn").disabled = false;
}
$("download-btn").addEventListener("click", async () => {
  if (!video || !selectedHeight) return;
  clearError();
  $("download-btn").disabled = true;
  $("download-btn").textContent = "Starting…";
  $("progress-panel").classList.remove("hidden");
  $("save-file").classList.add("hidden");
  $("progress-title").textContent = video.title;
  try {
    let r = await fetch("/api/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: video.webpage_url, height: selectedHeight }),
    });
    let d = await r.json();
    if (!r.ok) throw Error(d.detail || "Could not start download");
    watch(d.job_id);
  } catch (e) {
    error(e.message);
    $("download-btn").disabled = false;
  } finally {
    $("download-btn").textContent = "↓ Start download";
  }
});
function update(j) {
  let s = j.status || "queued",
    p = j.percent;
  $("status-pill").textContent = s[0].toUpperCase() + s.slice(1);
  $("progress-label").textContent =
    s === "processing"
      ? "Preparing final file"
      : s === "completed"
        ? "Download ready"
        : s === "error"
          ? "Download failed"
          : "Downloading your video";
  $("progress-percent").textContent = p == null ? "—" : p + "%";
  $("progress-fill").style.width =
    p == null ? "0%" : Math.max(0, Math.min(100, p)) + "%";
  $("downloaded-value").textContent = j.downloaded_text || "0 B";
  $("total-value").textContent = j.total_text || "Unknown";
  $("speed-value").textContent = j.speed_text || "—";
  $("eta-value").textContent = eta(j.eta);
  $("job-message").textContent = j.message || "Working…";
  if (j.status === "completed") {
    $("save-file").href = j.download_url;
    $("save-file").classList.remove("hidden");
    $("download-btn").disabled = false;
  }
  if (j.status === "error") $("download-btn").disabled = false;
}
async function watch(id) {
  if (poll) clearInterval(poll);
  let done = false;
  const check = async () => {
    try {
      let r = await fetch("/api/jobs/" + id),
        j = await r.json();
      if (!r.ok) throw Error(j.detail || "Could not get status");
      update(j);
      if (["completed", "error"].includes(j.status)) {
        done = true;
        clearInterval(poll);
        poll = null;
      }
    } catch (e) {
      clearInterval(poll);
      poll = null;
      error(e.message);
      $("download-btn").disabled = false;
    }
  };
  await check();
  if (!done) poll = setInterval(check, 900);
}
