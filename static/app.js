(() => {
  const DEFAULT_BACKEND = "http://127.0.0.1:8000";
  // Auto-detect if opened via file:// or a static server (e.g. VS Code Live Server on :5500)
  let API_ORIGIN =
    window.location.protocol === "file:" ||
    ["5500", "5501", "5502", "5173", "3000", "8080"].includes(window.location.port)
      ? DEFAULT_BACKEND
      : "";
  let API = `${API_ORIGIN}/api/v1`;
  let lang = "ar";
  let accessToken = null;
  let currentRole = null;
  let currentSessionId = null;
  let pendingPin = null;
  let pendingAttachmentIds = [];
  let latestDraft = null;
  let mapReports = [];

  const $ = (id) => document.getElementById(id);

  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.remove("show"), 3200);
  }

  // Bilingual AR / EN Toggle
  $("langToggle").addEventListener("click", () => {
    lang = lang === "ar" ? "en" : "ar";
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    $("langToggle").textContent = lang === "ar" ? "EN" : "عربي";
    document.querySelectorAll("[data-ar]").forEach((node) => {
      node.textContent = node.dataset[lang];
    });
  });

  // Scroll Reveal
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) e.target.classList.add("visible");
      });
    },
    { threshold: 0.12 }
  );
  document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));

  // Architecture Pipeline Steps
  const pipeSteps = [
    {
      title: "1. المواطن (Citizen Client)",
      desc: "يكتب المواطن وصف الخطر باللهجة المصرية، ويمكنه إرفاق إحداثيات الموقع أو صورة، ويؤكد المسودة قبل إنشاء البلاغ الرسمي.",
      code: "POST /api/v1/chat/sessions/{id}/messages",
    },
    {
      title: "2. بوابة FastAPI + Middleware",
      desc: "يتم إضافة X-Request-ID لكل طلب، وتطبيق Rate Limiting لحماية الـ auth والشات ورفع الملفات، مع CORS وتسجيل آمن بدون أسرار.",
      code: "Request-ID • Sliding-Window Rate Limiter",
    },
    {
      title: "3. الأمان والتحقق (JWT + Pydantic)",
      desc: "تشفير كلمات المرور بـ Argon2id، والتحقق من JWT قصير العمر مع Rotation لـ Refresh Token، وفحص الصلاحيات (RBAC) والملكية.",
      code: "Bearer JWT • Argon2id • Strict Pydantic v2",
    },
    {
      title: "4. محرك الذكاء الاصطناعي (AI Engine)",
      desc: "كشف النية واستخلاص JSON موثّق بـ Pydantic + حماية من Prompt Injection + تحذير فوري للخطر الحرج + RAG من وثائق المشروع + تحليل مساعد للصور.",
      code: "LLM Adapter • Vision Analyzer • RAG • Safety Rules",
    },
    {
      title: "5. القرب الجغرافي وكشف التكرار",
      desc: "حساب المسافة بـ Haversine (وPostGIS في الإنتاج) مع تشابه دلالي للـ Embeddings (وpgvector في الإنتاج) لاقتراح المرشحين بدون دمج تلقائي.",
      code: "POST /api/v1/reports/check-duplicates",
    },
    {
      title: "6. قاعدة البيانات وسجل المراجعة (Audit Trail)",
      desc: "حفظ البلاغات برقم مرجعي عام (TR-000xxx) وUUID داخلي، وحفظ الصور خارج المجلد العام، وتسجيل كل تغيير حالة في report_events.",
      code: "SQLAlchemy 2.0 • Alembic • report_events",
    },
  ];

  document.querySelectorAll(".pipe-node").forEach((node) => {
    node.addEventListener("click", () => {
      document.querySelectorAll(".pipe-node").forEach((n) => n.classList.remove("active"));
      node.classList.add("active");
      const info = pipeSteps[Number(node.dataset.step)];
      $("pipeTitle").textContent = info.title;
      $("pipeDesc").textContent = info.desc;
      $("pipeCode").textContent = info.code;
    });
  });

  // Report Lifecycle State Machine
  const lifecycle = {
    submitted: { next: ["ai_processing", "pending_review", "cancelled"], role: "Citizen / System", desc: "أُنشئ البلاغ مبدئياً بواسطة المواطن." },
    ai_processing: { next: ["pending_review", "cancelled"], role: "System", desc: "جاري تشغيل التحليل المساعد للذكاء الاصطناعي." },
    pending_review: { next: ["verified", "rejected", "duplicate", "assigned", "cancelled"], role: "Reviewer / Admin", desc: "في انتظار المراجعة البشرية — المواطن لا يمكنه التوثيق أو الإغلاق." },
    verified: { next: ["assigned", "in_progress", "resolved", "duplicate", "rejected"], role: "Reviewer / Admin", desc: "أكد المراجع صحة بيانات البلاغ." },
    assigned: { next: ["in_progress", "verified", "resolved", "rejected", "duplicate"], role: "Admin / Reviewer", desc: "تم إسناد البلاغ إلى مراجع أو فريق داخلي في النموذج الأولي." },
    in_progress: { next: ["resolved", "rejected", "assigned"], role: "Reviewer / Admin", desc: "جاري تسجيل العمل على البلاغ داخل النموذج الأولي." },
    resolved: { next: [], role: "Terminal State", desc: "تم تسجيل الحل والتحقق منه حسب السياسة." },
    rejected: { next: ["pending_review"], role: "Reviewer / Admin", desc: "تم رفض البلاغ مع تسجيل السبب في سجل الأحداث." },
    duplicate: { next: [], role: "Terminal State", desc: "تم ربط البلاغ ببلاغ آخر كمكرر بعد مراجعة بشرية." },
    cancelled: { next: [], role: "Citizen (Owner)", desc: "أُلغي البلاغ بواسطة صاحبه ضمن الحالات المسموح بها." },
  };

  function renderLifecycle(activeKey = "pending_review") {
    const grid = $("lifecycleGrid");
    grid.innerHTML = "";
    const activeInfo = lifecycle[activeKey];
    Object.keys(lifecycle).forEach((key) => {
      const btn = document.createElement("button");
      btn.className = "state-pill";
      if (key === activeKey) btn.classList.add("active");
      else if (activeInfo.next.includes(key)) btn.classList.add("allowed");
      btn.textContent = key;
      btn.onclick = () => renderLifecycle(key);
      grid.appendChild(btn);
    });
    $("lcTitle").textContent = activeKey;
    $("lcDesc").textContent = `${activeInfo.desc} — الانتقالات المسموحة: ${activeInfo.next.length ? activeInfo.next.join("، ") : "لا توجد (حالة نهائية)"}`;
    $("lcRole").textContent = `Actor: ${activeInfo.role}`;
  }
  renderLifecycle("pending_review");

  // Full 33 Endpoints Catalog
  const endpoints = [
    ["POST", "/api/v1/auth/register", "Auth", "إنشاء حساب مواطن جديد", "Public"],
    ["POST", "/api/v1/auth/login", "Auth", "تسجيل الدخول والحصول على JWT", "Public"],
    ["POST", "/api/v1/auth/refresh", "Auth", "تجديد الـ access token مع rotation", "Refresh token"],
    ["GET", "/api/v1/auth/me", "Auth", "بيانات المستخدم الحالي الآمنة", "Authenticated"],
    ["POST", "/api/v1/chat/sessions", "Chat", "إنشاء جلسة محادثة جديدة", "Citizen"],
    ["GET", "/api/v1/chat/sessions", "Chat", "قائمة جلسات المستخدم", "Citizen"],
    ["GET", "/api/v1/chat/sessions/{session_id}", "Chat", "تفاصيل جلسة محادثة", "Owner/Admin"],
    ["POST", "/api/v1/chat/sessions/{session_id}/messages", "Chat", "إرسال رسالة ومعالجتها بالـ AI", "Owner"],
    ["GET", "/api/v1/chat/sessions/{session_id}/messages", "Chat", "سجل رسائل الجلسة", "Owner/Admin"],
    ["DELETE", "/api/v1/chat/sessions/{session_id}", "Chat", "أرشفة الجلسة", "Owner"],
    ["POST", "/api/v1/reports", "Reports", "إنشاء بلاغ رسمي بعد التأكيد", "Citizen"],
    ["GET", "/api/v1/reports", "Reports", "عرض بلاغات المستخدم مع pagination", "Citizen"],
    ["GET", "/api/v1/reports/{report_id}", "Reports", "تفاصيل بلاغ محدد", "Owner/Staff"],
    ["PATCH", "/api/v1/reports/{report_id}", "Reports", "تعديل الحقول قبل قفل المراجعة", "Owner"],
    ["POST", "/api/v1/reports/{report_id}/attachments", "Reports", "إرفاق صورة مرفوعة مسبقاً", "Owner"],
    ["GET", "/api/v1/reports/{report_id}/timeline", "Reports", "سجل تغيرات الحالة (Audit)", "Owner/Staff"],
    ["POST", "/api/v1/reports/{report_id}/comments", "Reports", "إضافة تعليق أو ملاحظة", "Owner/Staff"],
    ["POST", "/api/v1/reports/{report_id}/cancel", "Reports", "طلب إلغاء البلاغ حسب السياسة", "Owner"],
    ["POST", "/api/v1/media/upload", "Media", "رفع صورة والتحقق منها (Pillow)", "Authenticated"],
    ["GET", "/api/v1/media/{media_id}", "Media", "بيانات الصورة بدون كشف المسار الداخلي", "Owner/Staff"],
    ["POST", "/api/v1/ai/analyze-image", "AI", "تحليل بصري مساعد للصورة المرفوعة", "Authenticated"],
    ["GET", "/api/v1/ai/analyses/{analysis_id}", "AI", "استرجاع نتيجة تحليل محفوظة", "Owner/Staff"],
    ["POST", "/api/v1/locations/validate", "Geo", "التحقق من الإحداثيات والمنطقة", "Authenticated"],
    ["GET", "/api/v1/locations/nearby-reports", "Geo", "البلاغات القريبة ضمن نطاق محدد", "Authenticated"],
    ["POST", "/api/v1/reports/check-duplicates", "Geo", "كشف التكرارات الجغرافية والدلالية", "Authenticated"],
    ["GET", "/api/v1/reports/map", "Geo", "ملخصات خريطة آمنة للخصوصية", "Public-safe"],
    ["GET", "/api/v1/admin/dashboard/summary", "Admin", "إحصائيات لوحة الإدارة المجمعة", "Admin"],
    ["GET", "/api/v1/admin/reports", "Admin", "بحث وتصفية كل البلاغات", "Reviewer/Admin"],
    ["PATCH", "/api/v1/admin/reports/{report_id}/status", "Admin", "تغيير حالة البلاغ وتسجيل audit", "Reviewer/Admin"],
    ["PATCH", "/api/v1/admin/reports/{report_id}/severity", "Admin", "تحديث درجة الخطورة بعد المراجعة", "Reviewer/Admin"],
    ["POST", "/api/v1/admin/reports/{report_id}/assign", "Admin", "إسناد البلاغ لمراجع", "Admin"],
    ["GET", "/api/v1/admin/analytics/hazards", "Admin", "تجميع البلاغات حسب نوع الخطر", "Admin"],
    ["GET", "/api/v1/admin/analytics/areas", "Admin", "تجميع البلاغات حسب المنطقة", "Admin"],
  ];

  function renderEndpoints() {
    const q = $("epSearch").value.trim().toLowerCase();
    const grp = $("epGroup").value;
    const list = $("epList");
    const filtered = endpoints.filter(([m, path, g, desc]) => {
      if (grp !== "all" && g !== grp) return false;
      if (!q) return true;
      return `${m} ${path} ${g} ${desc}`.toLowerCase().includes(q);
    });
    list.innerHTML = filtered
      .map(
        ([m, path, g, desc, access]) => `
        <div class="ep-card">
          <div class="ep-top">
            <span class="method m-${m}">${m}</span>
            <span class="ep-path mono">${path}</span>
          </div>
          <div class="ep-meta">${desc} • <span style="color:var(--amber)">${access}</span></div>
        </div>`
      )
      .join("");
  }
  $("epSearch").addEventListener("input", renderEndpoints);
  $("epGroup").addEventListener("change", renderEndpoints);
  renderEndpoints();

  // Helpers for real API calls
  async function apiFetch(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    let res = await fetch(path, Object.assign({}, options, { headers }));
    // If served behind a static-only host returning 405 for API POSTs, retry against local FastAPI
    if (res.status === 405 && API_ORIGIN === "" && path.startsWith("/api/v1")) {
      API_ORIGIN = DEFAULT_BACKEND;
      API = `${API_ORIGIN}/api/v1`;
      res = await fetch(`${API_ORIGIN}${path}`, Object.assign({}, options, { headers }));
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data?.error?.message || `HTTP ${res.status}`;
      throw new Error(msg);
    }
    return data;
  }

  function addBubble(text, cls = "assistant") {
    const win = $("chatWindow");
    const div = document.createElement("div");
    div.className = `bubble ${cls}`;
    div.textContent = text;
    win.appendChild(div);
    win.scrollTop = win.scrollHeight;
  }

  async function loginDemo(email, password, label, rethrow = false) {
    try {
      const res = await apiFetch(`${API}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      // Reset user-scoped state when switching accounts so ownership checks stay aligned
      accessToken = res.data.access_token;
      currentSessionId = null;
      pendingAttachmentIds = [];
      latestDraft = null;
      $("btnCreateDraftReport").disabled = true;
      $("sessionLabel").textContent = "جاري إنشاء جلسة جديدة...";

      const me = await apiFetch(`${API}/auth/me`);
      currentRole = me.data.role;
      $("authStatus").className = "status-badge badge-ok";
      $("authStatus").textContent = `${label} (${currentRole})`;
      toast(`تم تسجيل الدخول بنجاح كـ ${me.data.full_name}`);
      await ensureSession();
      if (currentRole === "admin" || currentRole === "system_admin") {
        loadAdminAnalytics();
      }
    } catch (err) {
      toast(`خطأ تسجيل الدخول: ${err.message}`);
      if (rethrow) throw err;
    }
  }

  async function ensureSession() {
    if (!accessToken) {
      await loginDemo("ahmed@example.com", "StrongPassword123", "مواطن", true);
    }
    if (!currentSessionId) {
      if (!accessToken) throw new Error("تعذر تسجيل الدخول إلى السيرفر. تأكد أن FastAPI يعمل على http://127.0.0.1:8000");
      const res = await apiFetch(`${API}/chat/sessions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: "Interactive Web Demo Session" }),
      });
      currentSessionId = res.data.session_id;
      $("sessionLabel").textContent = `session: ${currentSessionId}`;
    }
  }

  $("btnDemoCitizen").addEventListener("click", () => loginDemo("ahmed@example.com", "StrongPassword123", "مواطن"));
  $("btnDemoAdmin").addEventListener("click", () => loginDemo("admin@taree2ak.example.com", "AdminPass123!", "أدمن"));

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      $("chatInput").value = chip.dataset.msg;
      sendMessage();
    });
  });

  $("btnAttachPin").addEventListener("click", () => {
    pendingPin = { latitude: 29.987, longitude: 31.145, address: "El Haram Street near El Talbeya station, Giza" };
    $("btnAttachPin").classList.add("btn-emerald");
    $("btnAttachPin").textContent = "✅ تم إرفاق موقع الطالبية";
    toast("سيتم إرسال إحداثيات شارع الهرم مع الرسالة القادمة");
  });

  async function sendMessage() {
    const text = $("chatInput").value.trim();
    if (!text) return;
    $("chatInput").value = "";
    addBubble(text, "citizen");

    try {
      await ensureSession();
      const body = {
        message: text,
        attachment_ids: pendingAttachmentIds,
        location: pendingPin,
      };
      const res = await apiFetch(`${API}/chat/sessions/${currentSessionId}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const d = res.data;
      addBubble(d.reply, d.safety_notice ? "danger" : "assistant");

      $("inspIntent").textContent = `intent: ${d.intent}`;
      $("inspSeverity").textContent = `severity: ${d.extracted?.suggested_severity || "unassessed"}`;
      $("inspMode").textContent = `mode: ${d.ai_mode}`;
      $("jsonInspector").textContent = JSON.stringify(d, null, 2);

      if (d.draft_summary) {
        latestDraft = d.draft_summary;
        $("btnCreateDraftReport").disabled = false;
      }

      if (d.possible_duplicates && d.possible_duplicates.length) {
        $("dupBox").style.display = "block";
        $("dupItems").innerHTML = d.possible_duplicates
          .map(
            (c) => `<div style="background:#0a101d;border:1px solid rgba(245,165,36,.3);border-radius:10px;padding:0.5rem 0.7rem;font-size:0.8rem;">
              <strong style="color:var(--amber)">${c.report_id}</strong> • ${c.distance_meters}m • sim: ${c.similarity_score}<br/>
              <span style="color:var(--muted)">${c.reason}</span>
            </div>`
          )
          .join("");
      } else {
        $("dupBox").style.display = "none";
      }
    } catch (err) {
      addBubble(`حدث خطأ: ${err.message}`, "danger");
    }
  }

  $("btnSend").addEventListener("click", sendMessage);
  $("chatInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendMessage();
  });

  // Real Image Upload & Assistive Vision Analysis
  $("imageInput").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      await ensureSession();
      const fd = new FormData();
      fd.append("file", file);
      fd.append("purpose", "hazard_report");
      const uploadRes = await apiFetch(`${API}/media/upload`, { method: "POST", body: fd });
      const mediaId = uploadRes.data.media_id;
      pendingAttachmentIds.push(mediaId);
      addBubble(`🖼️ تم رفع الصورة بنجاح (${mediaId}) — جاري التحليل المساعد...`, "citizen");

      const anaRes = await apiFetch(`${API}/ai/analyze-image`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ media_id: mediaId, context: latestDraft?.description || "Road hazard photo" }),
      });
      $("visionBox").style.display = "block";
      $("visionSummary").textContent = anaRes.data.summary;
      $("jsonInspector").textContent = JSON.stringify(anaRes.data, null, 2);
      addBubble(`تم تحليل الصورة بشكل مساعد (يتطلب مراجعة بشرية):\n${anaRes.data.summary}`, "assistant");
      toast("تم رفع الصورة وتحليلها بنجاح");
    } catch (err) {
      toast(`خطأ رفع الصورة: ${err.message}`);
    } finally {
      e.target.value = "";
    }
  });

  // Real Report Creation from Chat Draft
  $("btnCreateDraftReport").addEventListener("click", async () => {
    if (!latestDraft) return;
    const loc = latestDraft.location || pendingPin || { latitude: 29.987, longitude: 31.145, address: latestDraft.location_text || "Giza, Egypt" };
    try {
      await ensureSession();
      const res = await apiFetch(`${API}/reports`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: (latestDraft.description || "Road hazard report").slice(0, 80),
          description: latestDraft.description || "Submitted via Taree2ak AI interactive chat",
          hazard_type: latestDraft.hazard_type || "other",
          location: {
            latitude: loc.latitude,
            longitude: loc.longitude,
            address: loc.address || latestDraft.location_text || "Greater Cairo",
          },
          attachment_ids: pendingAttachmentIds,
        }),
      });
      $("jsonInspector").textContent = JSON.stringify(res.data, null, 2);
      addBubble(`✅ تم إنشاء البلاغ رسمياً داخل النموذج الأولي!\nالرقم المرجعي: ${res.data.id}\nالحالة: ${res.data.status}\nالخطورة الرسمية: ${res.data.severity} (مبدئية مقترحة: ${res.data.suggested_severity})`, "assistant");
      toast(`تم إنشاء البلاغ ${res.data.id}`);
      pendingAttachmentIds = [];
      await loadMapAndStats();
      if (currentRole === "admin") await loadAdminAnalytics();
    } catch (err) {
      toast(`تعذّر إنشاء البلاغ: ${err.message}`);
    }
  });

  // Load Health + Map Reports (auto-fallback to http://127.0.0.1:8000 if served from a static server)
  async function loadMapAndStats() {
    let healthy = false;
    try {
      const h = await fetch(`${API_ORIGIN}/health`).then((r) => (r.ok ? r.json() : null));
      if (h && h.success) {
        healthy = true;
        $("statAiMode").textContent = "OK";
        $("statAiSub").textContent = h.data.ai_mode === "local_arabic_en_adapter" ? "Local Arabic/EN AI" : "External LLM API";
      }
    } catch {}
    if (!healthy && API_ORIGIN === "") {
      try {
        const h2 = await fetch(`${DEFAULT_BACKEND}/health`).then((r) => (r.ok ? r.json() : null));
        if (h2 && h2.success) {
          API_ORIGIN = DEFAULT_BACKEND;
          API = `${API_ORIGIN}/api/v1`;
          $("statAiMode").textContent = "OK";
          $("statAiSub").textContent = h2.data.ai_mode === "local_arabic_en_adapter" ? "Local Arabic/EN AI" : "External LLM API";
        }
      } catch {}
    }
    try {
      const res = await fetch(`${API}/reports/map`).then((r) => r.json());
      mapReports = res.data?.items || [];
      $("statReports").textContent = mapReports.length;
      $("radarLegend").textContent = `${mapReports.length} بلاغات معروضة بإحداثيات تقريبية لحماية الخصوصية (GET /api/v1/reports/map)`;
    } catch {
      $("radarLegend").textContent = "تعذر تحميل بيانات الخريطة — تأكد أن FastAPI يعمل على http://127.0.0.1:8000";
    }
  }

  // Animated Radar Canvas
  let angle = 0;
  function drawRadar() {
    const canvas = $("radarCanvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    const cx = w / 2;
    const cy = h / 2;
    const r = w * 0.44;

    ctx.clearRect(0, 0, w, h);

    // Rings
    ctx.strokeStyle = "rgba(16, 185, 129, 0.2)";
    ctx.lineWidth = 1;
    [0.25, 0.5, 0.75, 1].forEach((f) => {
      ctx.beginPath();
      ctx.arc(cx, cy, r * f, 0, Math.PI * 2);
      ctx.stroke();
    });
    // Crosshair
    ctx.beginPath();
    ctx.moveTo(cx - r, cy);
    ctx.lineTo(cx + r, cy);
    ctx.moveTo(cx, cy - r);
    ctx.lineTo(cx, cy + r);
    ctx.stroke();

    // Sweeping beam
    const grad = ctx.createConicGradient ? ctx.createConicGradient(angle, cx, cy) : null;
    if (grad) {
      grad.addColorStop(0, "rgba(16, 185, 129, 0.32)");
      grad.addColorStop(0.18, "rgba(16, 185, 129, 0)");
      grad.addColorStop(1, "rgba(16, 185, 129, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.strokeStyle = "rgba(16, 185, 129, 0.85)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(angle) * r, cy + Math.sin(angle) * r);
    ctx.stroke();

    // Plot reports around Greater Cairo center (30.02, 31.22)
    mapReports.forEach((rep, idx) => {
      const lat = rep.approximate_location?.latitude ?? 30.02;
      const lng = rep.approximate_location?.longitude ?? 31.22;
      const dx = Math.max(-0.88, Math.min(0.88, (lng - 31.22) * 5.2));
      const dy = Math.max(-0.88, Math.min(0.88, -(lat - 30.02) * 7.2));
      const px = cx + dx * r;
      const py = cy + dy * r;
      const color =
        rep.severity === "critical" ? "#ef4444" :
        rep.severity === "high" ? "#f5a524" :
        rep.status === "resolved" ? "#10b981" : "#22d3ee";

      const pulse = 5 + Math.sin(Date.now() / 320 + idx) * 2;
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.25;
      ctx.beginPath();
      ctx.arc(px, py, pulse + 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.arc(px, py, 5, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#e2e8f0";
      ctx.font = "600 11px JetBrains Mono, monospace";
      ctx.fillText(rep.id, px + 9, py + 4);
    });

    angle += 0.018;
    requestAnimationFrame(drawRadar);
  }

  // Live Admin Analytics
  async function loadAdminAnalytics() {
    const box = $("analyticsContainer");
    if (!accessToken || (currentRole !== "admin" && currentRole !== "system_admin")) {
      box.innerHTML = `<p style="color:var(--muted);font-size:0.9rem;">تحتاج صلاحية <strong>admin</strong> لقراءة <code class="mono">/admin/dashboard/summary</code> و<code class="mono">/admin/analytics/*</code>. اضغط زر «دخول كأدمن (Demo)» بالأعلى!</p>`;
      return;
    }
    try {
      const [sum, haz, area] = await Promise.all([
        apiFetch(`${API}/admin/dashboard/summary`),
        apiFetch(`${API}/admin/analytics/hazards`),
        apiFetch(`${API}/admin/analytics/areas`),
      ]);
      const total = Math.max(sum.data.total_reports, 1);
      const hazBars = haz.data.items
        .map(
          (item) => `<div class="bar-row">
            <div class="bar-label"><span>${item.label_ar}</span><strong>${item.count}</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.round((item.count / total) * 100)}%"></div></div>
          </div>`
        )
        .join("");
      const areaBars = area.data.items
        .map(
          (item) => `<div class="bar-row">
            <div class="bar-label"><span>${item.area}</span><strong>${item.count}</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width:${Math.round((item.count / total) * 100)}%;background:linear-gradient(90deg,#10b981,#22d3ee)"></div></div>
          </div>`
        )
        .join("");
      box.innerHTML = `
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0.6rem;margin-bottom:1.1rem;">
          <div class="metric-chip"><div class="num">${sum.data.total_reports}</div><div class="lbl">الإجمالي</div></div>
          <div class="metric-chip"><div class="num" style="color:var(--cyan)">${sum.data.pending_review}</div><div class="lbl">قيد المراجعة</div></div>
          <div class="metric-chip"><div class="num" style="color:var(--emerald)">${sum.data.resolved}</div><div class="lbl">تم حلها</div></div>
        </div>
        <div style="font-weight:800;font-size:0.9rem;margin-bottom:0.5rem;">حسب نوع الخطر:</div>
        ${hazBars}
        <div style="font-weight:800;font-size:0.9rem;margin:0.9rem 0 0.5rem;">حسب المنطقة:</div>
        ${areaBars}
      `;
    } catch (err) {
      box.innerHTML = `<p style="color:#fca5a5;">${err.message}</p>`;
    }
  }
  $("btnRefreshAnalytics").addEventListener("click", async () => {
    await loadMapAndStats();
    await loadAdminAnalytics();
  });

  loadMapAndStats();
  drawRadar();
})();
