"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
};
const state = {
  url: "",
  token: "",
  connected: false,
  ready: false,
  config: null,
  ratio: "9:16",
  style: "auto",
  provider: "vieneu",
  styles: [],
  thumbs: new Map(),
  jobs: [],
  maxCards: 12,
  poll: null,
  previewURL: null,
  submitting: false,
  refreshing: false,
  connecting: false,
  planVersion: 0,
};
const fallback = [
  [
    "003",
    "Hoạt hình phẳng viền đậm",
    "flat",
    "#c5a56b",
    "Mô hình phòng và chuyển động thời gian",
  ],
  ["004", "Hồ sơ bí ẩn đêm bão", "mystery", "#ac655b", "Mưa, tương phản lạnh"],
  [
    "011",
    "Giấy cắt dán giải thích",
    "paper",
    "#ccae89",
    "Kể chuyện giải thích",
  ],
  ["012", "Thuỷ mặc trích dẫn", "ink", "#9fb7a9", "Nét bút lông, sương"],
  ["022", "Băng VHS nửa đêm", "vhs", "#659682", "Kinh dị analog"],
  ["024", "Vách hang dưới ánh đuốc", "torch", "#c39056", "Ánh đuốc, nét khắc"],
  [
    "025",
    "Tranh khắc gỗ dân gian",
    "woodblock",
    "#d4a970",
    "Truyện dân gian Việt",
  ],
  ["029", "Phim câm kinh dị", "noir", "#9badab", "Bóng dài, đơn sắc"],
  ["032", "Rối bóng giấy đục lỗ", "shadow", "#cd9353", "Màn hổ phách"],
  ["035", "Quán nhỏ đêm mưa 3D", "rain", "#86a6b7", "Mưa đêm, ánh đèn"],
  ["059", "Phông nền anime gió lộng", "wind", "#93a795", "Phong cảnh, gió"],
  ["077", "Nét bút bi sôi nguệch ngoạc", "sketch", "#b6a18b", "Bút bi, giấy"],
  ["086", "Tranh vector dưới trăng", "moon", "#8aaeb3", "Vector, ánh trăng"],
  ["092", "Ảnh in cyanotype", "cyan", "#62a9b6", "Xanh Phổ, vết in"],
  ["129", "Đèn kéo quân", "lantern", "#dca65b", "Bóng đèn, văn hoá Việt"],
].map((x) => ({
  id: x[0],
  name: x[1],
  category: "local",
  supported: true,
  profile: { theme: x[2], accent: x[3], description: x[4] },
  blurb: x[4],
  thumbnail: false,
}));
state.styles = fallback;
let toastTimer;
function toast(msg) {
  $("toast").textContent = msg;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").hidden = true), 3800);
}
function formError(msg) {
  $("formError").textContent = msg;
  $("formError").hidden = !msg;
}
function normalizeURL(raw) {
  const u = new URL(raw);
  if (
    u.username ||
    u.password ||
    u.search ||
    u.hash ||
    !["", "/"].includes(u.pathname)
  )
    throw Error(
      "Nhập địa chỉ gốc worker, không kèm tài khoản, query hoặc đường dẫn.",
    );
  if (
    u.protocol !== "https:" &&
    !(
      u.protocol === "http:" &&
      ["localhost", "127.0.0.1", "[::1]"].includes(u.hostname)
    )
  )
    throw Error("Worker từ xa cần HTTPS; HTTP chỉ dùng loopback.");
  return u.origin;
}
async function api(path, options = {}) {
  if (!state.connected && !options.connecting)
    throw Error("Chưa kết nối worker");
  const headers = new Headers(options.headers || {});
  headers.set("Authorization", "Bearer " + state.token);
  const res = await fetch(state.url + path, {
    method: options.method || "GET",
    headers,
    body: options.body,
    credentials: "omit",
    cache: "no-store",
    redirect: "error",
    signal: options.signal,
  });
  if (!res.ok) {
    let data;
    try {
      data = await res.json();
    } catch {}
    let d = data?.detail;
    const err = Error(typeof d === "string" ? d : "Worker trả lỗi " + res.status);
    err.status = res.status;
    throw err;
  }
  return options.blob ? res.blob() : res.json();
}
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
async function connect(event) {
  event?.preventDefault();
  if (state.connecting) return;
  state.connecting = true;
  $("connectError").textContent = "Đang đánh thức máy dựng miễn phí… có thể mất khoảng 1 phút.";
  $("connectBtn").disabled = true;
  $("disconnectBtn").disabled = true;
  try {
    state.url = normalizeURL($("workerUrl").value.trim());
    state.token = $("workerToken").value.trim();
    if (!state.token) throw Error("Nhập worker token.");
    let config;
    for (let attempt=0; attempt<3; attempt++) {
      try {
        config=await api("/api/config", {connecting:true,signal:AbortSignal.timeout(30000)});
        break;
      } catch(err) {
        if (err.status && ![502,503,504].includes(err.status)) throw err;
        if (attempt===2) throw err;
        $("connectError").textContent=`Đang khởi động worker… thử lại ${attempt+2}/3. Không cần nhập token lại.`;
        await wait(2500);
      }
    }
    state.config = config;
    state.connected = true;
    state.ready = config.ready;
    applyCapabilities();
    $("workerToken").value = "";
    $("workerBadge").classList.add("online");
    $("workerBadgeText").textContent = state.ready
      ? config.profile === "lite"
        ? "Worker Lite online"
        : "Worker sẵn sàng"
      : "Worker thiếu tool";
    $("connectionToggle").textContent = "Worker";
    $("elevenPill").textContent = config.providers.elevenlabs
      ? "ĐÃ BẬT"
      : "CHƯA BẬT";
    $("elevenPill").classList.toggle("green", config.providers.elevenlabs);
    $("elevenHint").textContent = config.providers.elevenlabs
      ? "API key được cấu hình trên worker. Chỉ chạy khi bạn đồng ý dùng credits."
      : "ElevenLabs chưa được bật. Cấu hình STUDIO_ENABLE_ELEVENLABS=1 và ELEVENLABS_API_KEY trên worker.";
    $("connectError").textContent = state.ready
      ? "Kết nối thành công."
      : "Worker online nhưng chưa đủ công cụ; chạy bootstrap.sh.";
    await loadCatalog();
    await refreshJobs();
    schedulePoll();
    if (state.ready) {
      $("connectionPanel").hidden = true;
      toast("Worker đã xác thực và sẵn sàng.");
    }
    updateSummary();
  } catch (e) {
    disconnect(false);
    $("connectError").textContent =
      e.message === "Failed to fetch"
        ? "Không kết nối được. Kiểm tra worker, HTTPS/CORS hoặc mở giao diện cục bộ."
        : e.message;
  } finally {
    state.connecting = false;
    $("connectBtn").disabled = false;
    $("disconnectBtn").disabled = false;
  }
}
function disconnect(show = true) {
  clearTimeout(state.poll);
  state.poll = null;
  state.token = "";
  state.connected = false;
  state.ready = false;
  state.config = null;
  invalidatePlan();
  applyCapabilities();
  state.jobs = [];
  for (const u of state.thumbs.values()) URL.revokeObjectURL(u);
  state.thumbs.clear();
  clearPreview();
  $("workerBadge").classList.remove("online");
  $("workerBadgeText").textContent = "Chưa kết nối";
  $("connectionToggle").textContent = "Kết nối worker";
  $("elevenPill").textContent = "CHƯA BẬT";
  state.styles = state.staticStyles || fallback;
  renderPresets();
  renderJobs();
  updateSummary();
  if (show) {
    $("connectionPanel").hidden = false;
    toast("Đã ngắt kết nối.");
  }
}
async function loadCatalog() {
  const r = await api("/api/catalog");
  if (Array.isArray(r.styles) && r.styles.length) {
    state.styles = r.styles;
    if (
      state.style !== "auto" &&
      !r.styles.some((v) => v.id === state.style && v.supported)
    )
      state.style = "auto";
    $("catalogCount").textContent =
      r.count +
      " mẫu · " +
      r.local_count +
      (state.config?.profile === "lite" ? " Lite vector" : " local");
    const sel = $("presetCategory"),
      old = sel.value;
    sel.replaceChildren(el("option", "", "Tất cả nhóm"));
    sel.firstChild.value = "all";
    for (const c of [...new Set(r.styles.map((v) => v.category))]
      .filter(Boolean)
      .sort()) {
      const o = el(
        "option",
        "",
        c === "faceless" ? "Faceless" : c === "viet-nam" ? "Việt Nam" : c,
      );
      o.value = c;
      sel.append(o);
    }
    if ([...sel.options].some((o) => o.value === old)) sel.value = old;
  } else {
    $("catalogCount").textContent = "Catalog chưa tải";
  }
  state.maxCards = 12;
  renderPresets();
}
function styleName() {
  return state.style === "auto"
    ? "Auto"
    : state.styles.find((v) => v.id === state.style)?.name || state.style;
}
function addPresetCard(container, p) {
  const b = el(
    "button",
    "preset-card" +
      (p.id === state.style ? " active" : "") +
      (p.supported ? "" : " disabled"),
  );
  b.type = "button";
  b.dataset.style = p.id;
  b.disabled = !p.supported;
  b.setAttribute("aria-pressed", String(p.id === state.style));
  const img = el("div", "preset-image");
  const color = p.profile?.accent || "#6d858a";
  img.style.background = "linear-gradient(130deg,#203743," + color + ")";
  img.append(el("strong", "", p.id === "auto" ? "AUTO" : p.id));
  img.append(
    el(
      "span",
      "profile-tag",
      p.id === "auto"
        ? "TỰ CHỌN"
        : p.supported
          ? "LOCAL ADAPTER"
          : "CẦN SCENE AUTHOR",
    ),
  );
  if (p.thumbnail && state.connected) {
    const picture = el("img");
    picture.alt =
      p.name +
      " — hình tham chiếu catalog LumReels, không phải kết quả local renderer";
    picture.loading = "lazy";
    img.append(picture);
    if (state.thumbs.has(p.id)) picture.src = state.thumbs.get(p.id);
    else
      api("/api/catalog/" + p.id + "/thumbnail", { blob: true })
        .then((blob) => {
          if (!state.connected) return;
          const url = URL.createObjectURL(blob);
          state.thumbs.set(p.id, url);
          picture.src = url;
        })
        .catch(() => {
          picture.remove();
        });
  }
  const bd = el("div", "preset-body");
  bd.append(
    el("strong", "", p.name),
    el(
      "p",
      "",
      p.profile?.description || p.blurb || p.genre || "Phong cách LumReels",
    ),
  );
  b.append(img, bd);
  if (p.id === state.style) b.append(el("span", "selected-dot", "✓"));
  b.addEventListener("click", () => {
    state.style = p.id;
    renderPresets();
    updateSummary();
    invalidatePlan();
  });
  container.append(b);
}
function catalogCategories(items) {
  const sel = $("presetCategory"),
    old = sel.value;
  sel.replaceChildren(el("option", "", "Tất cả nhóm"));
  sel.firstChild.value = "all";
  for (const c of [...new Set(items.map((v) => v.category))]
    .filter(Boolean)
    .sort()) {
    const o = el(
      "option",
      "",
      c === "faceless" ? "Faceless" : c === "viet-nam" ? "Việt Nam" : c,
    );
    o.value = c;
    sel.append(o);
  }
  if ([...sel.options].some((o) => o.value === old)) sel.value = old;
}
function renderPresets() {
  const container = $("presets");
  container.replaceChildren();
  const query = $("presetSearch").value.trim().toLowerCase(),
    group = $("presetCategory").value,
    local = $("supportedOnly").checked;
  if (!query && group === "all")
    addPresetCard(container, {
      id: "auto",
      name: "Tự chọn phong cách",
      blurb: "Phân tích chủ đề, chọn một animation adapter local",
      supported: true,
      profile: { accent: "#d1a869", description: "Chọn tự động theo nội dung" },
    });
  const items = state.styles.filter(
    (x) =>
      (!local || x.supported) &&
      (group === "all" || x.category === group) &&
      (!query ||
        (x.name + " " + x.blurb + " " + x.id + " " + x.genre)
          .toLowerCase()
          .includes(query)),
  );
  for (const p of items.slice(0, state.maxCards)) addPresetCard(container, p);
  if (!items.length) {
    const n = el("p", "muted", "Không có mẫu phù hợp.");
    container.append(n);
  }
  const footer = $("presetFooter");
  footer.replaceChildren(
    el(
      "span",
      "",
      items.length +
        " mẫu phù hợp. Ảnh là tham chiếu kho gốc; local adapter chuyển thể phong cách. Các mẫu khác cần authoring scene riêng.",
    ),
  );
  if (items.length > state.maxCards) {
    footer.append(document.createTextNode(" "));
    let b = el("button", "text-button", "Xem thêm ↗");
    b.type = "button";
    b.onclick = () => {
      state.maxCards += 12;
      renderPresets();
    };
    footer.append(b);
  }
}
function applyCapabilities() {
  const cfg = state.config,
    lite = cfg?.profile === "lite";
  const notice = $("profileNotice");
  notice.hidden = !lite;
  notice.textContent = lite
    ? "LITE MIỄN PHÍ · 720p / 24fps / tối đa 30s, 90 từ lời đọc. Phân cảnh có nhân vật & góc máy, minh hoạ 2.5D theo luật từ khóa. Không phải AI text-to-video hay LumReels engine. Tải file ngay; Render có thể xoá job khi ngủ."
    : "";
  for (const id of ["resolution", "fps", "quality"]) {
    const control = $(id);
    for (const o of control.options)
      o.disabled =
        lite &&
        o.value !== { resolution: "720p", fps: "24", quality: "draft" }[id];
    if (lite)
      control.value = { resolution: "720p", fps: "24", quality: "draft" }[id];
  }
  $("duration").max = cfg?.max_seconds || 600;
  if (lite && Number($("duration").value) > 30) $("duration").value = 30;
  document.querySelectorAll(".provider").forEach((b) => {
    const provider = b.dataset.provider;
    b.hidden = ["piper","silent"].includes(provider) && !lite;
    b.disabled = !!cfg && !cfg.providers[provider];
  });
  document.querySelectorAll(".full-audio").forEach(n=>n.hidden=!!lite);
  $("liteAudioNote").hidden=!lite;
  if (lite) { $("music").value="none"; $("sfx").checked=false; if(!["piper","silent"].includes(state.provider)||!cfg.providers[state.provider]) selectProvider("piper"); }
  $("planBtn").disabled = !cfg?.storyboard;
  if (!cfg?.storyboard) $("planStatus").textContent="Kết nối worker Lite để xem bảng phân cảnh và khung hình thật.";
  scriptStats();
  if (!lite && (
    ["piper","silent"].includes(state.provider) ||
    (cfg && !cfg.providers[state.provider])
  ))
    selectProvider("vieneu");
}
function selectProvider(provider) {
  if (state.config && !state.config.providers[provider]) return;
  state.provider = provider;
  document.querySelectorAll(".provider").forEach((b) => {
    const yes = b.dataset.provider === provider;
    b.classList.toggle("active", yes);
    b.setAttribute("aria-pressed", String(yes));
  });
  $("voicePresetFields").hidden = provider !== "vieneu";
  $("voicePiperFields").hidden = provider !== "piper";
  $("voiceSilentFields").hidden = provider !== "silent";
  $("voiceCloneFields").hidden = provider !== "voice_studio";
  $("elevenFields").hidden = provider !== "elevenlabs";
  updateSummary();
}
function dimensions() {
  const [a, b] = state.ratio.split(":").map(Number),
    n = $("resolution").value === "720p" ? 720 : 1080,
    scale = n / Math.min(a, b);
  return [Math.round((a * scale) / 2) * 2, Math.round((b * scale) / 2) * 2];
}
function updateSummary() {
  const [w, h] = dimensions(),
    f = $("fps").value;
  $("dimensionText").textContent = w + " × " + h;
  $("dimensionLabel").textContent =
    state.ratio + " · " + f + " fps · " + (state.provider === "silent" ? "H.264 · im lặng" : "H.264 / AAC");
  const shape = $("shapePreview"),
    max = 44;
  shape.style.width = (max * w) / Math.max(w, h) + "px";
  shape.style.height = (max * h) / Math.max(w, h) + "px";
  $("submitSummary").textContent =
    state.ratio +
    " · " +
    $("resolution").value +
    " · " +
    f +
    " fps · " +
    styleName();
  $("submitNote").textContent = state.ready
    ? "Sẵn sàng · " +
      (state.provider === "vieneu"
        ? "VieNeu offline"
        : state.provider === "piper"
          ? "Piper Lite offline"
          : state.provider === "voice_studio"
            ? "Voice Studio local"
            : state.provider === "silent" ? "Bản nháp không âm thanh" : "ElevenLabs")
    : "Kết nối worker để bắt đầu dựng video.";
  $("duration").disabled = $("autoDuration").checked;
  $("submitBtn").disabled = state.submitting;
}
// Keep equivalent to story_lite.spoken_text; the server remains authoritative.
function spokenText(raw) {
  return raw.replace(/\[(?:Chuyển sang giọng nhân vật|Quay lại giọng kể)[^\]]*\]/gi, "")
    .replace(/<\/?(?:CHAR|NARRATOR|VOICE)(?:\s[^>]*)?>/gi, "")
    .split(/\r?\n/).map(v=>v.trim().replace(/\*\*/g,""))
    .filter(v=>v&&!/^(?:#|\[\d+:\d+|[*(\s]*(?:SFX|BGM|MUSIC|SCENE|CẢNH|HÌNH ẢNH)\s*:)/i.test(v))
    .map(v=>v.replace(/^\s*(?:NGƯỜI KỂ|NARRATOR|CHAR|LỜI THOẠI)\s*:\s*/i,""))
    .join(" ").trim();
}
function spokenCount(raw) { const t=spokenText(raw); return t ? t.split(/\s+/).length : 0; }
function scriptStats() {
  const t = $("script").value;
  const n=spokenCount(t), limit=state.config?.profile==="lite"?" / 90":"";
  $("scriptStats").textContent=n+limit+" từ lời đọc · "+t.length+" ký tự";
  $("scriptStats").classList.toggle("over-limit",state.config?.profile==="lite"&&n>90);
}
function invalidatePlan() {
  state.planVersion++;
  $("shotGrid").replaceChildren();
  $("planStatus").textContent=state.config?.storyboard?"Kịch bản hoặc phong cách đã đổi. Xem phân cảnh mới để cập nhật.":"Kết nối worker Lite để xem bảng phân cảnh và khung hình thật.";
}
async function plan() {
  const script=$("script").value;
  if (!state.config?.storyboard) { $("connectionPanel").hidden=false;return; }
  const n=spokenCount(script);
  if (n<1||n>90) { $("planStatus").textContent="Cần 1–90 từ lời đọc (không tính chỉ dẫn).";return; }
  const version=++state.planVersion, btn=$("planBtn");
  btn.disabled=true;$("planStatus").textContent="Đang chia nhịp và dựng khung hình thử…";$("shotGrid").replaceChildren();
  try {
    const result=await api("/api/storyboard",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({script, style:state.style,ratio:state.ratio})});
    if (version!==state.planVersion) return;
    $("planStatus").textContent=`${result.shots.length} cảnh · ${result.preview_count} khung hình thử · Phân cảnh theo luật nội dung, chưa phải thời gian khớp lời đọc.`;
    result.shots.forEach((shot,i)=>{
      const card=el("article","shot-card"), visual=el("div","shot-image"), body=el("div");
      if(typeof shot.image==="string"&&shot.image.startsWith("data:image/jpeg;base64,")){const img=el("img");img.alt=shot.note;img.src=shot.image;visual.append(img);}else visual.append(el("span","","✧"));
      body.append(el("small","shot-index",`CẢNH ${String(i+1).padStart(2,"0")}`),el("b","",shot.note),el("p","",shot.text));card.append(visual,body);$("shotGrid").append(card);
    });
  }catch(e){if(version===state.planVersion) $("planStatus").textContent=e.message;}finally{btn.disabled=!state.config?.storyboard;}
}
async function scriptFile() {
  const f = $("scriptFile").files[0];
  if (!f) return;
  if (f.size > 200000) {
    formError("Kịch bản quá dài.");
    return;
  }
  try {
    $("script").value = await f.text();
    if (!$("title").value) $("title").value = f.name.replace(/\.[^.]+$/, "");
    scriptStats();
    invalidatePlan();
    formError("");
  } catch {
    formError("Không đọc được file");
  }
  $("scriptFile").value = "";
}
function settings() {
  let duration = $("autoDuration").checked ? null : Number($("duration").value);
  return {
    title: $("title").value.trim(),
    duration,
    ratio: state.ratio,
    resolution: $("resolution").value,
    fps: Number($("fps").value),
    quality: $("quality").value,
    style: state.style,
    voice_provider: state.provider,
    voice: $("voicePreset").value,
    voice_consent: $("voiceConsent").checked,
    eleven_voice_id: $("elevenVoice").value.trim(),
    eleven_model: $("elevenModel").value,
    external_voice_approved: $("elevenConsent").checked,
    captions: $("captions").checked,
    music: state.config?.profile==="lite" ? "none" : $("music").value,
    sound_effects: state.config?.profile==="lite" ? false : $("sfx").checked,
    background_level: Number($("backgroundLevel").value) / 100,
  };
}
async function submit(event) {
  event.preventDefault();
  formError("");
  if (!state.connected || !state.ready) {
    $("connectionPanel").hidden = false;
    $("connectionPanel").scrollIntoView({ behavior: "smooth", block: "start" });
    formError("Kết nối worker có đủ công cụ trước khi render.");
    return;
  }
  const x = settings(),
    script = $("script").value.trim();
  if (!x.title || !script) {
    formError("Nhập tên dự án và kịch bản.");
    return;
  }
  if (
    x.duration !== null &&
    (!Number.isFinite(x.duration) ||
      x.duration < 3 ||
      x.duration > (state.config?.max_seconds || 600))
  ) {
    formError("Thời lượng 3–" + (state.config?.max_seconds || 600) + " giây.");
    return;
  }
  if (state.config.profile === "lite" && (spokenCount(script) < 1 || spokenCount(script) > 90)) {
    formError("Worker Lite cần 1–90 từ lời đọc, không tính chỉ dẫn.");
    return;
  }
  if (
    state.provider === "voice_studio" &&
    (!$("voiceFile").files[0] || !x.voice_consent)
  ) {
    formError("Tải giọng mẫu và xác nhận quyền sử dụng.");
    return;
  }
  if (
    state.provider === "elevenlabs" &&
    (!state.config.providers.elevenlabs ||
      !x.eleven_voice_id ||
      !x.external_voice_approved)
  ) {
    formError(
      "ElevenLabs cần worker đã bật, Voice ID và sự đồng ý sử dụng credits.",
    );
    return;
  }
  const form = new FormData();
  form.set("settings", JSON.stringify(x));
  form.set("script", script);
  if (state.provider === "voice_studio")
    form.set("voice_file", $("voiceFile").files[0]);
  state.submitting = true;
  updateSummary();
  try {
    const job = await api("/api/jobs", { method: "POST", body: form });
    toast("Đã tạo job: " + job.title);
    await refreshJobs();
    schedulePoll();
    $("queue").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    formError(e.message);
  } finally {
    state.submitting = false;
    updateSummary();
  }
}
const labels = {
  queued: "Đang chờ",
  running: "Đang dựng",
  cancelling: "Đang huỷ",
  complete: "Hoàn tất",
  failed: "Lỗi",
  cancelled: "Đã huỷ",
};
function schedulePoll() {
  clearTimeout(state.poll);state.poll=null;
  if(state.connected&&state.jobs.some(j=>["running","queued","cancelling"].includes(j.status)))
    state.poll=setTimeout(()=>refreshJobs(true),2800);
}
async function refreshJobs(silent = false) {
  if (!state.connected || state.refreshing) return;
  state.refreshing = true;
  try {
    const r = await api("/api/jobs");
    if (!state.connected) return;
    state.jobs = r.jobs || [];
    renderJobs();
  } catch (e) {
    if (!silent) toast(e.message);
  } finally {
    state.refreshing=false;schedulePoll();
  }
}
function renderJobs() {
  const list = $("jobList");
  list.replaceChildren();
  $("navCount").textContent = state.jobs.filter((x) =>
    ["queued", "running", "cancelling"].includes(x.status),
  ).length;
  if (!state.jobs.length) {
    let e = el("div", "empty");
    e.append(
      el("span", "", "◇"),
      el("strong", "", "Chưa có job"),
      el(
        "p",
        "",
        state.connected
          ? "Tạo video đầu tiên từ kịch bản."
          : "Kết nối worker để xem hàng đợi.",
      ),
    );
    list.append(e);
    return;
  }
  for (const j of state.jobs) {
    const row = el("article", "job");
    row.dataset.jobId = j.id;
    const left = el("div"),
      top = el("div", "job-title");
    top.append(
      el("strong", "", j.title),
      el(
        "span",
        "badge " +
          (j.status === "complete"
            ? "done"
            : j.status === "failed"
              ? "failed"
              : j.status === "running"
                ? "running"
                : ""),
        labels[j.status] || j.status,
      ),
    );
    left.append(top);
    const s = j.settings,
      qa = j.qa;
    const details = qa
      ? qa.width +
        "×" +
        qa.height +
        " · " +
        qa.fps +
        " fps · " +
        Number(qa.seconds ?? qa.duration).toFixed(1) +
        "s · " +
        (Number(qa.size ?? qa.size_bytes) / 1048576).toFixed(1) +
        " MB"
      : s.ratio + " · " + s.resolution + " · " + s.fps + " fps";
    left.append(el("p", "", details + " · " + (j.error || j.detail || "")));
    if (["running", "queued", "cancelling"].includes(j.status)) {
      const pb = el("div", "progress");
      pb.setAttribute("role", "progressbar");
      pb.setAttribute("aria-valuenow", String(j.progress));
      const fill = el("span");
      fill.style.width = Math.max(0, Math.min(100, j.progress)) + "%";
      pb.append(fill);
      left.append(pb);
    }
    const actions = el("div", "job-actions");
    const action = (txt, cls, fn) => {
      const b = el("button", "btn secondary " + cls, txt);
      b.type = "button";
      b.addEventListener("click", fn);
      actions.append(b);
    };
    if (j.status === "complete") {
      action("▶ Xem", "", () => preview(j));
      action("↓ MP4", "", () => download(j, "video"));
      action("↓ SRT", "", () => download(j, "captions"));
    }
    if (j.status === "queued" || j.status === "running")
      action("Huỷ", "delete", async () => {
        try {
          await api("/api/jobs/" + j.id + "/cancel", { method: "POST" });
          await refreshJobs();
        } catch (e) {
          toast(e.message);
        }
      });
    if (["complete", "failed", "cancelled"].includes(j.status))
      action("Xoá", "delete", async () => {
        if (!confirm("Xoá job và file riêng này trên worker?")) return;
        try {
          await api("/api/jobs/" + j.id, { method: "DELETE" });
          await refreshJobs();
        } catch (e) {
          toast(e.message);
        }
      });
    row.append(left, actions);
    list.append(row);
  }
}
function safeName(s) {
  return s.replace(/[\\/:*?"<>|]/g, "_").slice(0, 80) || "video";
}
async function download(j, kind) {
  try {
    toast("Đang tải " + (kind === "video" ? "MP4" : "phụ đề") + "…");
    const b = await api("/api/jobs/" + j.id + "/download/" + kind, {
      blob: true,
    });
    const u = URL.createObjectURL(b),
      a = el("a");
    a.href = u;
    a.download = safeName(j.title) + (kind === "video" ? ".mp4" : ".srt");
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(u), 30000);
  } catch (e) {
    toast(e.message);
  }
}
function clearPreview() {
  const v = $("previewVideo");
  v.pause();
  v.removeAttribute("src");
  v.load();
  if (state.previewURL) URL.revokeObjectURL(state.previewURL);
  state.previewURL = null;
  $("previewArea").hidden = true;
}
async function preview(j) {
  clearPreview();
  try {
    toast("Đang tải phiên bản xem trước…");
    const b = await api("/api/jobs/" + j.id + "/download/video", {
      blob: true,
    });
    state.previewURL = URL.createObjectURL(b);
    $("previewVideo").src = state.previewURL;
    $("previewTitle").textContent = j.title;
    $("previewArea").hidden = false;
    $("previewArea").scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (e) {
    toast(e.message);
  }
}
async function initialize() {
  $("workerUrl").value =
    location.origin === "https://video-creator-studio-hienanhdo.onrender.com"
      ? "https://video-creator-worker-hienanhdo.onrender.com"
      : "http://127.0.0.1:8765";
  try {
    const r = await fetch("catalog.json", { cache: "force-cache" });
    if (r.ok) {
      const c = await r.json();
      if (Array.isArray(c.styles) && !state.connected) {
        state.styles = c.styles;
        state.staticStyles = c.styles;
        catalogCategories(c.styles);
        $("catalogCount").textContent =
          c.count + " mẫu · " + c.local_count + " local";
      }
    }
  } catch {}
  try {
    let r = await fetch("/api/health", { cache: "no-store" });
    if (r.ok) {
      const z = await r.json();
      if (z.worker === "online") $("workerUrl").value = location.origin;
    }
  } catch {}
  $("connectionToggle").onclick = () =>
    ($("connectionPanel").hidden = !$("connectionPanel").hidden);
  $("connectionForm").onsubmit = connect;
  $("disconnectBtn").onclick = () => disconnect();
  $("jobForm").onsubmit = submit;
  $("script").addEventListener("input", ()=>{scriptStats(); invalidatePlan();});
  $("planBtn").onclick=plan;
  $("planBtn").disabled=true;
  $("scriptFile").onchange = scriptFile;
  $("exampleBtn").onclick = () => {
    $("title").value = "Tiếng gõ cửa lúc nửa đêm";
    $("script").value = "Ở một ngôi làng nhỏ, người già dặn rằng nếu nghe ba tiếng gõ cửa lúc nửa đêm, đừng lên tiếng.\n\nNam nghe tiếng mẹ gọi ngoài cửa. Nhưng cậu quay sang, thấy mẹ vẫn đang ngủ.\n\nBỗng từ dưới gầm giường, giọng nói lại vang lên: <CHAR>Con không mở cửa cho mẹ sao?</CHAR>";
    $("duration").value = 26;
    $("autoDuration").checked = false;
    scriptStats();
    invalidatePlan();
    updateSummary();
    formError("");
  };
  document.querySelectorAll(".ratio").forEach(
    (b) =>
      (b.onclick = () => {
        state.ratio = b.dataset.ratio;
        document.querySelectorAll(".ratio").forEach((x) => {
          x.classList.toggle("active", x === b);
          x.setAttribute("aria-pressed", String(x === b));
        });
        updateSummary();
        invalidatePlan();
      }),
  );
  for (const id of [
    "resolution",
    "fps",
    "duration",
    "autoDuration",
    "quality",
    "music",
    "captions",
    "sfx",
  ])
    $(id).addEventListener("change", updateSummary);
  $("backgroundLevel").oninput = () =>
    ($("levelText").textContent = $("backgroundLevel").value + "%");
  document
    .querySelectorAll(".provider")
    .forEach((b) => (b.onclick = () => selectProvider(b.dataset.provider)));
  for (const id of ["presetSearch", "presetCategory", "supportedOnly"])
    $(id).addEventListener(id === "presetSearch" ? "input" : "change", () => {
      state.maxCards = 12;
      renderPresets();
    });
  $("refreshBtn").onclick = () => refreshJobs();
  window.addEventListener("focus",()=>{if(state.jobs.some(x=>["queued","running","cancelling"].includes(x.status)))refreshJobs(true);});
  $("closePreview").onclick = clearPreview;
  renderPresets();
  updateSummary();
  scriptStats();
}
initialize();
