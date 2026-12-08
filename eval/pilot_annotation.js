(function (root) {
  "use strict";
  const CLASSES = ["car", "bus", "truck", "motorcycle", "bicycle"];
  function validAnnotation(a, w, h) {
    if (!a || !CLASSES.includes(a.class) || typeof a.object_id !== "string" ||
        !a.object_id.trim() || a.object_id !== a.object_id.trim() || a.identity_verified !== true) return false;
    const b = a.bbox;
    return Array.isArray(b) && b.length === 4 && b.every(Number.isFinite) &&
      0 <= b[0] && b[0] < b[2] && b[2] <= w &&
      0 <= b[1] && b[1] < b[3] && b[3] <= h;
  }
  function canComplete(frame, reviewer, loaded) {
    return !!frame && !frame.excluded && !!loaded && loaded.frame_id === frame.id &&
      loaded.width === frame.width && loaded.height === frame.height &&
      (!frame.ignored_regions?.length || frame.ignored_regions_reviewed === true) &&
      typeof reviewer === "string" && !!reviewer.trim() &&
      frame.group_reviewed === true && ["train", "val"].includes(frame.split) &&
      Array.isArray(frame.annotations) &&
      frame.annotations.every((a) => validAnnotation(a, frame.width, frame.height)) &&
      new Set(frame.annotations.map((a) => a.object_id)).size === frame.annotations.length;
  }
  function invalidate(frame) { frame.reviewed = false; frame.complete = false; frame.reviewer = ""; frame.ignored_regions_reviewed = false; }
  function completeFrame(frame, reviewer, loaded) {
    if (!canComplete(frame, reviewer, loaded)) return false;
    frame.reviewed = true; frame.complete = true; frame.reviewer = reviewer.trim();
    frame.excluded = false; frame.exclusion_reason = ""; return true;
  }
  function migrateData(input) {
    const data = JSON.parse(JSON.stringify(input));
    if (!Array.isArray(data.classes) || JSON.stringify(data.classes) !== JSON.stringify(CLASSES)) {
      if (Array.isArray(data.classes) &&
          JSON.stringify(data.classes) !== JSON.stringify(CLASSES.slice(0, 4))) {
        throw Error("Desteklenmeyen sınıf listesi");
      }
      data.frames.forEach((f) => {
        if (f.reviewed || f.complete) {
          f.previous_review = {reviewer:f.reviewer, reviewed:f.reviewed, complete:f.complete,
            reason:"Bisiklet kapsamı eklenmeden önceki inceleme"};
        }
        invalidate(f);
      });
      data.migration_note = "Etiketler korundu. Önceki karelerde bisikletleri de kontrol edip yeniden onayla.";
    }
    data.classes = [...CLASSES]; data.class_policy_version = 2;
    return data;
  }
  function restoreData(original, saved) {
    if (!saved || saved.dataset_id !== original.dataset_id ||
        !Array.isArray(saved.frames) || saved.frames.length !== original.frames.length ||
        saved.frames.some((f, i) => f.id !== original.frames[i].id ||
          f.sha256 !== original.frames[i].sha256 || f.image !== original.frames[i].image ||
          f.width !== original.frames[i].width || f.height !== original.frames[i].height ||
          ["sequence_id","source_id","camera_group","split","group_reviewed","frame"].some(
            (key) => f[key] !== original.frames[i][key]) ||
          JSON.stringify(f.ignored_regions) !== JSON.stringify(original.frames[i].ignored_regions))) {
      throw Error("JSON bu görüntü paketiyle eşleşmiyor");
    }
    saved.frames.forEach((f) => {
      if (!Array.isArray(f.annotations) || f.annotations.some((a) =>
          !a || typeof a.object_id !== "string" || !a.object_id.trim() ||
          (a.class !== null && !CLASSES.includes(a.class)) ||
          !Array.isArray(a.bbox) || a.bbox.length !== 4 || !a.bbox.every(Number.isFinite) ||
          !(0 <= a.bbox[0] && a.bbox[0] < a.bbox[2] && a.bbox[2] <= f.width &&
            0 <= a.bbox[1] && a.bbox[1] < a.bbox[3] && a.bbox[3] <= f.height))) {
        throw Error("JSON kutu verisi geçersiz");
      }
    });
    const restored = migrateData(saved);
    restored.frames.forEach((f) => {
      if ((f.reviewed || f.complete) &&
          !canComplete(f, f.reviewer, {frame_id:f.id,width:f.width,height:f.height})) {
        throw Error("JSON inceleme kaydı geçersiz");
      }
    });
    return restored;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { validAnnotation, canComplete, invalidate, completeFrame, migrateData, restoreData }; return;
  }
  const original = root.PILOT_DATA;
  if (!original || !Array.isArray(original.frames)) return;
  const storageKey = "visionflow-pilot-" + original.dataset_id;
  let data = migrateData(original), loadFailed = false, preservationWarning = "";
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || "null");
    if (saved) {
      data = restoreData(original, saved);
      try {
        if (saved.classes?.length === 4 && !localStorage.getItem(storageKey + "-four-class-backup")) {
          localStorage.setItem(storageKey + "-four-class-backup", JSON.stringify(saved));
        }
      } catch (_) { preservationWarning = "Ek tarayıcı yedeği oluşturulamadı; mevcut etiketler bellekte korundu. JSON indir. "; }
    }
  } catch (_) {
    loadFailed = true;
    preservationWarning = "Mevcut kayıt açılamadı; üzerine yazma engellendi. JSON yedeğini yükle. ";
  }
  let index = 0, selected = -1, drag = null, loaded = null, loadToken = 0, saveFailed = false;
  const $ = (id) => document.getElementById(id);
  const canvas = $("canvas"), ctx = canvas.getContext("2d");
  let image = new Image();
  const labels = { car: "Otomobil", bus: "Otobüs", truck: "Kamyon", motorcycle: "Motosiklet", bicycle: "Bisiklet" };
  const frame = () => data.frames[index];
  $("reviewer").value = data.last_reviewer || "";
  function message(text) {
    $("message").textContent = preservationWarning + (saveFailed ?
      "Tarayıcıya kayıt yapılamadı. Etiketlerini JSON olarak indirip yedekle. " + text : text);
  }
  function autosave() {
    if (loadFailed) { saveFailed = true; message(""); return; }
    data.last_reviewer = $("reviewer").value;
    try { localStorage.setItem(storageKey, JSON.stringify(data)); saveFailed = false; }
    catch (_) { saveFailed = true; message(""); }
  }
  function exportJSON() {
    autosave();
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = data.dataset_id + "_etiketler.json"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function progress() {
    const done = data.frames.filter((f) => f.reviewed && f.complete && !f.excluded).length;
    const excluded = data.frames.filter((f) => f.excluded).length;
    $("progress").textContent = "Tamamlanan: " + done + " / " + data.frames.length +
      " · Dışlanan: " + excluded + " · Bu kare: " +
      (frame().excluded ? "Dışlandı" : frame().complete ? "Tamamlandı" : "İnceleme bekliyor");
    $("complete").disabled = !$("ack").checked || !canComplete(frame(), $("reviewer").value, loaded);
  }
  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!loaded) return;
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    (frame().ignored_regions || []).forEach((r) => {
      ctx.fillStyle = "rgba(192,132,252,.14)"; ctx.fillRect(...r);
      ctx.strokeStyle = "#c084fc"; ctx.lineWidth = 2; ctx.setLineDash([8,5]);
      ctx.strokeRect(...r); ctx.setLineDash([]);
    });
    frame().annotations.forEach((a, i) => {
      const b = a.bbox;
      ctx.strokeStyle = i === selected ? "#67e8f9" : a.class ? "#facc15" : "#f87171";
      ctx.lineWidth = i === selected ? 4 : 2;
      ctx.strokeRect(b[0], b[1], b[2] - b[0], b[3] - b[1]);
      ctx.fillStyle = "#101720"; ctx.fillRect(b[0], Math.max(0, b[1] - 20), 155, 20);
      ctx.fillStyle = "white"; ctx.font = "14px sans-serif";
      ctx.fillText((i + 1) + " " + (labels[a.class] || "Sınıfı seç"), b[0] + 3, Math.max(15, b[1] - 5));
    });
  }
  function edited() {
    invalidate(frame()); $("ack").checked = false;
    autosave(); renderRows(); draw(); progress();
    message("Değişiklik kaydedildi. Kontrolün bitince kareyi tamamlandı olarak işaretle.");
  }
  function renderRows() {
    $("boxes").replaceChildren();
    frame().annotations.forEach((a, i) => {
      const row = document.createElement("tr"); if (i === selected) row.className = "selected";
      function cell(child) { const td = document.createElement("td"); td.append(child); row.append(td); }
      const select = document.createElement("button"); select.textContent = String(i + 1) + " · Seç";
      select.onclick = () => { selected = i; renderRows(); draw(); }; cell(select);
      const cls = document.createElement("select");
      for (const key of ["", ...CLASSES]) {
        const option = document.createElement("option"); option.value = key;
        option.textContent = labels[key] || "Sınıf seç"; cls.append(option);
      }
      cls.value = a.class || "";
      cls.onchange = () => { a.class = cls.value || null; edited(); }; cell(cls);
      const oid = document.createElement("input"); oid.value = a.object_id;
      oid.onchange = () => { a.object_id = oid.value.trim(); a.identity_verified = false; edited(); };
      cell(oid);
      const confirmed = document.createElement("input"); confirmed.type = "checkbox";
      confirmed.checked = a.identity_verified === true;
      confirmed.onchange = () => { a.identity_verified = confirmed.checked; edited(); }; cell(confirmed);
      const remove = document.createElement("button"); remove.textContent = "Kutuyu sil";
      remove.onclick = () => { frame().annotations.splice(i, 1); selected = -1; edited(); }; cell(remove);
      if (!loaded || frame().excluded) row.querySelectorAll("input,select,button").forEach((e) => { e.disabled = true; });
      $("boxes").append(row);
    });
  }
  function loadFrame() {
    selected = -1; drag = null; loaded = null; $("ack").checked = false; $("frameSelect").value = String(index);
    const f = frame();
    $("title").textContent = (index + 1) + " / " + data.frames.length + " · " + f.sequence_id +
      " · Kare " + f.frame + " · " + (f.split === "train" ? "Eğitim adayı" : "Doğrulama adayı");
    canvas.width = f.width; canvas.height = f.height;
    const token = ++loadToken, current = new Image(); image = current;
    current.onload = () => {
      if (token !== loadToken) return;
      if (current.naturalWidth !== f.width || current.naturalHeight !== f.height) {
        loaded = null; message("Görüntü boyutu manifest ile uyuşmuyor."); progress(); return;
      }
      loaded = {frame_id:f.id, width:current.naturalWidth, height:current.naturalHeight};
      renderRows(); draw(); progress();
    };
    current.onerror = () => {
      if (token !== loadToken) return;
      loaded = null; renderRows(); draw(); progress();
      message("Görüntü açılamadı. images klasörünü kontrol et.");
    };
    current.src = f.image; renderRows(); draw(); progress();
    $("previous").disabled = index === 0; $("next").disabled = index + 1 === data.frames.length;
    message("Bütün hedef araçları kontrol et. Eksik araç varsa kutu çizip sınıfını seç.");
  }
  function point(event) {
    const r = canvas.getBoundingClientRect();
    return [Math.max(0, Math.min(canvas.width, (event.clientX - r.left) * canvas.width / r.width)),
      Math.max(0, Math.min(canvas.height, (event.clientY - r.top) * canvas.height / r.height))];
  }
  canvas.addEventListener("pointerdown", (event) => {
    if (!loaded || frame().excluded) return;
    drag = point(event); canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!drag) return;
    draw(); const p = point(event); ctx.strokeStyle = "#67e8f9"; ctx.lineWidth = 2;
    ctx.strokeRect(drag[0], drag[1], p[0] - drag[0], p[1] - drag[1]);
  });
  canvas.addEventListener("pointerup", (event) => {
    if (!drag) return;
    const p = point(event), start = drag; drag = null;
    if (Math.abs(p[0] - start[0]) >= 3 && Math.abs(p[1] - start[1]) >= 3) {
      frame().annotations.push({
        object_id: frame().sequence_id + ":manual-" + Date.now().toString(36),
        class: null, identity_verified: false,
        bbox: [Math.min(start[0], p[0]), Math.min(start[1], p[1]),
          Math.max(start[0], p[0]), Math.max(start[1], p[1])],
      });
      selected = frame().annotations.length - 1; edited();
    } else {
      selected = -1;
      frame().annotations.forEach((a, i) => {
        if (a.bbox[0] <= p[0] && p[0] <= a.bbox[2] &&
            a.bbox[1] <= p[1] && p[1] <= a.bbox[3]) selected = i;
      });
      renderRows(); draw();
    }
  });
  $("previous").onclick = () => { autosave(); index--; loadFrame(); };
  $("next").onclick = () => { autosave(); index++; loadFrame(); };
  $("frameSelect").onchange = () => { autosave(); index = Number($("frameSelect").value); loadFrame(); };
  data.frames.forEach((f, i) => {
    const option = document.createElement("option"); option.value = String(i);
    option.textContent = (i + 1) + " · " + f.sequence_id + " / " + f.frame;
    $("frameSelect").append(option);
  });
  $("reviewer").oninput = () => { autosave(); progress(); };
  $("ack").onchange = () => {
    frame().ignored_regions_reviewed = $("ack").checked && !!loaded && !frame().excluded;
    progress();
  };
  $("complete").onclick = () => {
    if ($("ack").checked && completeFrame(frame(), $("reviewer").value, loaded)) {
      autosave(); progress(); message("Kare tamamlandı ve tarayıcıya kaydedildi. Dosya indirilmedi.");
    }
  };
  $("exclude").onclick = () => {
    const reason = prompt("Bu kareyi neden dışlıyorsun? Örnek: tipi belirsiz araç / ağır örtüşme");
    if (!reason || !reason.trim()) return;
    invalidate(frame()); frame().excluded = true; frame().exclusion_reason = reason.trim();
    $("ack").checked = false; autosave(); renderRows(); progress(); message("Kare dışlandı; eğitim verisine alınmayacak.");
  };
  $("reopen").onclick = () => { frame().excluded = false; frame().exclusion_reason = ""; edited(); };
  document.getElementById("export").addEventListener("click", exportJSON);
  $("import").onchange = async (event) => {
    const file = event.target.files[0]; if (!file) return;
    try {
      const restored = restoreData(original, JSON.parse(await file.text()));
      // Preserve current work before replacing it with the explicitly selected backup.
      localStorage.setItem(storageKey + "-before-import-" + Date.now(), JSON.stringify(data));
      data = restored; loadFailed = false; preservationWarning = ""; index = 0; autosave(); loadFrame();
      message(data.migration_note || "JSON yedeği yüklendi.");
    } catch (error) { message("Yedek yüklenemedi: " + error.message); }
    event.target.value = "";
  };
  if (data.frames.length) { loadFrame();
    if (data.migration_note) message(data.migration_note);
  }
})(typeof window === "undefined" ? globalThis : window);
