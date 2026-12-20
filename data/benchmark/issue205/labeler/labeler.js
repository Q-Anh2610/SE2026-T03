"use strict";

const titles = {
  "k3-ottoman": "Đôn bọc vải",
  "k3-bar-stool": "Ghế bar",
  "k3-ceiling-fan": "Quạt trần",
  "k3-microwave": "Lò vi sóng",
  "k3-washer": "Máy giặt",
  "k3-stacked-books": "Chồng sách",
  "k3-candlestick": "Nến để bàn",
  "k3-teapot": "Ấm trà",
  "k3-vase": "Bình hoa",
  "k3-fireplace": "Lò sưởi",
  "k3-radiator": "Bộ tản nhiệt",
  "k3-range-hood": "Máy hút mùi",
  "k3-gas-cooktop": "Mặt bếp ga",
  "k3-coffee-maker": "Máy pha cà phê",
  "k3-mug": "Cốc có quai",
};
const id = (name) => document.getElementById(name);
const grades = Array.from(document.querySelectorAll("[data-score]"));
const number = new Intl.NumberFormat("vi-VN");
const state = {
  session: null, group: null, labels: {}, progress: {}, split: "validation",
  index: 0, busy: false, imageReady: false, imageRequest: 0,
};

function message(text, error = false) {
  id("status").textContent = text;
  id("status").dataset.error = String(error);
}

async function request(path, data) {
  const options = data === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  };
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) {
    const error = new Error(body.error || "Không mở được dữ liệu.");
    error.status = response.status;
    throw error;
  }
  return body;
}

function rememberGroup() {
  try {
    localStorage.setItem(state.session.session_key, state.group.id);
  } catch {
    // Labels live on disk. Browser preferences are only a convenience.
  }
}

function recalledGroup() {
  try {
    return localStorage.getItem(state.session.session_key);
  } catch {
    return null;
  }
}

function currentAsset() {
  return state.session.assets[state.index];
}

function currentDecision() {
  return state.progress[state.group?.id]?.decision;
}

function syncControls() {
  const canLabel = !state.busy && state.imageReady && currentDecision() === "equivalent";
  const saved = state.labels[currentAsset()?.id];
  for (const button of grades) {
    button.disabled = !canLabel;
    button.setAttribute("aria-pressed", String(saved?.relevance === Number(button.dataset.score)));
  }
  id("clear").hidden = !saved;
  id("clear").disabled = state.busy || currentDecision() !== "equivalent";
  id("confirm").disabled = state.busy || currentDecision() === "equivalent";
  id("flag").disabled = state.busy || currentDecision() === "revise";
  id("note-details").hidden = currentDecision() !== "equivalent";
  id("previous").disabled = state.busy || state.index === 0;
  id("next").disabled = state.busy || state.index === state.session.assets.length - 1;
  id("skip").disabled = state.busy;
  id("resume").disabled = state.busy;
  id("zoom").disabled = !state.imageReady;
  id("split-validation").disabled = state.busy;
  id("split-test").disabled = state.busy;
  for (const button of id("groups").querySelectorAll("button")) {
    button.disabled = state.busy;
  }
}

function refreshProgress() {
  const total = state.session.assets.length * state.session.groups.length;
  const completed = Object.values(state.progress)
    .filter((item) => item.decision === "equivalent")
    .reduce((sum, item) => sum + item.count, 0);
  id("total-progress").textContent = `${number.format(completed)} / ${number.format(total)}`;
  id("total-bar").max = total;
  id("total-bar").value = completed;
  const own = state.progress[state.group.id];
  id("group-progress").textContent = `${number.format(own?.count ?? 0)} / ${number.format(state.session.assets.length)} đã chấm`;
  const decision = currentDecision();
  id("consent-text").textContent = {
    equivalent: "Đã xác nhận hai câu cùng ý",
    revise: "Đã đánh dấu cần rà lại",
  }[decision] ?? "Hai câu có cùng ý định tìm kiếm?";
  id("split-validation").setAttribute("aria-pressed", String(state.split === "validation"));
  id("split-test").setAttribute("aria-pressed", String(state.split === "test"));
  id("groups").replaceChildren(...state.session.groups.filter((group) => group.split === state.split)
    .map((group) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "group" + (group.id === state.group.id ? " current" : "");
      if (group.id === state.group.id) button.setAttribute("aria-current", "true");
      const name = document.createElement("span");
      name.textContent = titles[group.id] || group.id;
      const count = document.createElement("span");
      const progress = state.progress[group.id];
      count.className = "count";
      count.textContent = progress?.decision === "revise" ? "Cần rà" : number.format(progress?.count ?? 0);
      button.append(name, count);
      button.addEventListener("click", () => openGroup(group).catch(() => {}));
      return button;
    }));
  syncControls();
}

function showSaved() {
  const saved = state.labels[currentAsset().id];
  id("saved-label").textContent = saved ? `Điểm đã lưu ${saved.relevance}. ${saved.evidence_note}` : "";
}

function showAsset(index) {
  state.index = index;
  const asset = currentAsset();
  id("asset-position").textContent = `Ảnh ${number.format(index + 1)} / ${number.format(state.session.assets.length)}`;
  id("asset-meta").textContent = [asset.name, asset.id].filter(Boolean).join(" · ");
  id("source-details").open = false;
  id("extra-note").value = "";
  id("note-details").open = false;
  state.imageReady = false;
  const version = ++state.imageRequest;
  const preview = id("preview");
  preview.hidden = true;
  id("preview-status").hidden = false;
  id("preview-status").textContent = "Đang tải ảnh…";
  id("preview-frame").setAttribute("aria-busy", "true");
  showSaved();
  syncControls();
  const source = "/preview/" + encodeURIComponent(asset.id);
  preview.src = source;
  preview.decode().then(() => {
    if (version !== state.imageRequest) return;
    state.imageReady = true;
    preview.hidden = false;
    id("preview-status").hidden = true;
    id("preview-frame").setAttribute("aria-busy", "false");
    syncControls();
  }).catch(() => {
    if (version !== state.imageRequest) return;
    id("preview-status").textContent = "Ảnh chưa tải được. Có thể bỏ qua và quay lại sau.";
    id("preview-frame").setAttribute("aria-busy", "false");
  });
}

function firstPending(start = 0, includeCurrent = true) {
  const items = state.session.assets;
  const length = includeCurrent ? items.length : items.length - 1;
  for (let offset = 0; offset < length; offset += 1) {
    const at = (start + offset) % items.length;
    if (!includeCurrent && at === state.index) continue;
    if (!state.labels[items[at].id]) return at;
  }
  return -1;
}

async function openGroup(group) {
  if (state.busy) return;
  state.busy = true;
  syncControls();
  try {
    const data = await request("/api/group?id=" + encodeURIComponent(group.id));
    state.group = group;
    state.split = group.split;
    state.labels = data.labels;
    state.progress = data.progress;
    id("group-title").textContent = titles[group.id] || group.id;
    id("query-vi").textContent = group.vi;
    id("query-en").textContent = group.en;
    rememberGroup();
    const first = firstPending();
    showAsset(first < 0 ? 0 : first);
    refreshProgress();
    message(first < 0 ? "Đã chấm hết nhóm này." : "");
  } catch (error) {
    message(error.message, true);
    throw error;
  } finally {
    state.busy = false;
    syncControls();
  }
}

async function setDecision(decision) {
  if (state.busy) return;
  state.busy = true;
  syncControls();
  try {
    const result = await request("/api/decision", {group: state.group.id, decision});
    state.progress = result.progress;
    refreshProgress();
    message(decision === "equivalent" ? "Có thể chọn điểm cho ảnh đang xem." : "Nhóm này được giữ lại để rà câu hỏi.");
  } catch (error) {
    message(error.message, true);
  } finally {
    state.busy = false;
    syncControls();
  }
}

async function choose(score) {
  if (state.busy || currentDecision() !== "equivalent" || (score !== null && !state.imageReady)) return;
  const asset = currentAsset();
  const current = state.labels[asset.id];
  state.busy = true;
  syncControls();
  message("Đang lưu…");
  try {
    const result = await request("/api/judgment", {
      group: state.group.id, asset: asset.id, score,
      note: id("extra-note").value, previous_time: current?.annotated_at_utc ?? null,
    });
    if (result.label) state.labels[asset.id] = result.label;
    else delete state.labels[asset.id];
    state.progress = result.progress;
    if (score === null) {
      showSaved();
      message("Đã bỏ điểm. Mục này trở về chưa chấm.");
    } else {
      const next = firstPending(state.index + 1);
      if (next >= 0) showAsset(next);
      else showSaved();
      message(next >= 0 ? `Đã lưu điểm ${score}. ${result.label.evidence_note}` : "Đã lưu và hoàn thành nhóm.");
    }
    refreshProgress();
  } catch (error) {
    if (error.status === 409) {
      try {
        const updated = await request("/api/group?id=" + encodeURIComponent(state.group.id));
        state.labels = updated.labels;
        state.progress = updated.progress;
        refreshProgress();
        showSaved();
      } catch {
        // Keep the current asset visible so the reviewer can try again.
      }
    }
    message(error.message, true);
  } finally {
    state.busy = false;
    syncControls();
  }
}

function move(direction) {
  const index = state.index + direction;
  if (state.busy || index < 0 || index >= state.session.assets.length) return;
  showAsset(index);
  message("");
}

function showPending(skip) {
  if (state.busy) return;
  const pending = firstPending(skip ? state.index + 1 : 0, !skip);
  if (pending >= 0) {
    showAsset(pending);
    message(skip ? "Đã chuyển ảnh. Những mục chưa chấm sẽ được giữ lại." : "");
  } else {
    message("Nhóm này không còn mục khác chưa chấm.");
  }
}

function changeSplit(split) {
  if (state.busy || state.split === split) return;
  const groups = state.session.groups.filter((group) => group.split === split);
  const next = groups.find((group) => state.progress[group.id]?.decision !== "revise" &&
    (state.progress[group.id]?.count ?? 0) < state.session.assets.length);
  openGroup(next ?? groups[0]).catch(() => {});
}

async function exportLabels() {
  const button = id("export");
  button.disabled = true;
  const link = id("download-export");
  link.hidden = true;
  id("export-receipt").hidden = false;
  id("export-path").textContent = "Đang lưu bản chấm…";
  try {
    const result = await request("/api/export", {});
    id("export-path").textContent = "Đã lưu " + result.path;
    link.href = result.download;
    link.download = result.filename;
    link.hidden = false;
  } catch (error) {
    id("export-path").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

function events() {
  id("export").addEventListener("click", exportLabels);
  id("confirm").addEventListener("click", () => setDecision("equivalent"));
  id("flag").addEventListener("click", () => setDecision("revise"));
  id("previous").addEventListener("click", () => move(-1));
  id("next").addEventListener("click", () => move(1));
  id("skip").addEventListener("click", () => showPending(true));
  id("resume").addEventListener("click", () => showPending(false));
  id("clear").addEventListener("click", () => choose(null));
  id("split-validation").addEventListener("click", () => changeSplit("validation"));
  id("split-test").addEventListener("click", () => changeSplit("test"));
  for (const button of grades) button.addEventListener("click", () => choose(Number(button.dataset.score)));
  id("zoom").addEventListener("click", () => {
    id("preview-large").src = id("preview").src;
    id("preview-dialog").showModal();
  });
  document.addEventListener("keydown", (event) => {
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey || id("preview-dialog").open ||
        (event.target instanceof Element && event.target.closest("input, textarea, select, [contenteditable]"))) return;
    if (/^[012]$/.test(event.key)) {
      event.preventDefault();
      choose(Number(event.key));
    } else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      move(event.key === "ArrowLeft" ? -1 : 1);
    }
  });
}

async function start() {
  try {
    state.session = await request("/api/session");
    state.progress = state.session.progress;
    id("reviewer").textContent = state.session.reviewer;
    const group = state.session.groups.find((item) => item.id === recalledGroup()) ??
      state.session.groups.find((item) => item.split === "validation");
    await openGroup(group);
    events();
    id("export").disabled = false;
    id("workspace").hidden = false;
    id("startup").hidden = true;
  } catch (error) {
    id("startup").textContent = error.message;
  }
}
start();
