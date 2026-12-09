/* Admin panel: products, categories and settings management. */
(function () {
  "use strict";

  var CSRF = document.querySelector('meta[name="csrf-token"]').getAttribute("content");
  var PLACEHOLDER = "/static/img/placeholder.svg";
  var MAX_UPLOAD = 8 * 1024 * 1024;

  var state = { products: [], categories: [], settings: {}, username: "" };

  /* ------------------------------------------------------------------ helpers */

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  /** Build DOM safely (text is never parsed as HTML). */
  function el(tag, attrs) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      var value = attrs[key];
      if (value === null || value === undefined || value === false) return;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.slice(0, 2) === "on") node.addEventListener(key.slice(2), value);
      else if (value === true) node.setAttribute(key, "");
      else node.setAttribute(key, value);
    });
    for (var i = 2; i < arguments.length; i++) {
      var child = arguments[i];
      if (child === null || child === undefined || child === false) continue;
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
    return node;
  }

  function api(method, url, body) {
    var opts = { method: method, credentials: "same-origin", headers: { "X-CSRF-Token": CSRF, Accept: "application/json" } };
    if (body instanceof FormData) opts.body = body;
    else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers["Content-Type"] = "application/json"; }
    return fetch(url, opts).then(function (res) {
      if (res.status === 401) {
        toast("Sessiya muddati tugadi. Iltimos, qayta kiring.", "error");
        setTimeout(function () { window.location.href = "/admin/login"; }, 1200);
        throw new Error("Session expired");
      }
      return res.json().catch(function () { return { ok: false, error: "Serverdan kutilmagan javob (" + res.status + ")." }; })
        .then(function (data) {
          if (!res.ok || data.ok === false) {
            var err = new Error(data.error || "Xatolik yuz berdi. Qayta urinib koʻring.");
            err.status = res.status; err.data = data;
            throw err;
          }
          return data;
        });
    }, function () { throw new Error("Serverga ulanib boʻlmadi. Internetni tekshirib, qayta urinib koʻring."); });
  }

  function toast(message, type) {
    var box = $("#toasts");
    var t = el("div", { class: "toast toast-" + (type || "success"), role: type === "error" ? "alert" : "status", text: message });
    box.appendChild(t);
    setTimeout(function () {
      t.classList.add("is-leaving");
      setTimeout(function () { t.remove(); }, 300);
    }, type === "error" ? 5000 : 2800);
  }

  function formatPrice(cents) {
    var s = state.settings;
    var value = cents / 100;
    var num = cents % 100 === 0
      ? value.toLocaleString("en-US", { maximumFractionDigits: 0 })
      : value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    num = num.replace(/,/g, " ");
    var sym = s.currency_symbol || "";
    return s.currency_position === "after" ? (num + " " + sym).trim() : sym + num;
  }

  function busy(button, on, label) {
    if (!button) return;
    if (on) { button.dataset.label = button.textContent; button.textContent = label || "Saqlanmoqda…"; button.disabled = true; }
    else { button.textContent = button.dataset.label || button.textContent; button.disabled = false; }
  }

  /* ------------------------------------------------------------------ modals */

  var lastFocus = null;
  function openModal(modal) {
    lastFocus = document.activeElement;
    modal.hidden = false;
    document.body.classList.add("modal-open");
    var first = modal.querySelector("input:not([type=hidden]):not([type=file]), textarea, select, button.btn-danger");
    if (first) setTimeout(function () { first.focus(); }, 30);
  }
  function closeModal(modal) {
    modal.hidden = true;
    if ($all(".modal:not([hidden])").length === 0) document.body.classList.remove("modal-open");
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var confirmModal = $("#confirm-modal");
    if (!confirmModal.hidden) { $("[data-cancel]", confirmModal).click(); return; }
    var productModal = $("#product-modal");
    if (!productModal.hidden) closeModal(productModal);
  });

  /** Promise-based confirm dialog. Resolves true/false. */
  function confirmDialog(title, text, okLabel) {
    var modal = $("#confirm-modal");
    $("#confirm-title").textContent = title;
    $("#confirm-text").textContent = text;
    var ok = $("#confirm-ok");
    ok.textContent = okLabel || "Oʻchirish";
    openModal(modal);
    return new Promise(function (resolve) {
      function finish(result) {
        ok.removeEventListener("click", onOk);
        $all("[data-cancel]", modal).forEach(function (b) { b.removeEventListener("click", onCancel); });
        closeModal(modal);
        resolve(result);
      }
      function onOk() { finish(true); }
      function onCancel() { finish(false); }
      ok.addEventListener("click", onOk);
      $all("[data-cancel]", modal).forEach(function (b) { b.addEventListener("click", onCancel); });
    });
  }

  /* ------------------------------------------------------------------ tabs */

  function showView(name) {
    if (["products", "categories", "settings"].indexOf(name) === -1) name = "products";
    $all(".tab").forEach(function (tab) {
      var on = tab.dataset.view === name;
      tab.classList.toggle("is-active", on);
      tab.setAttribute("aria-selected", on ? "true" : "false");
    });
    $all(".view").forEach(function (v) { v.hidden = v.id !== "view-" + name; });
    if (window.location.hash !== "#" + name) history.replaceState(null, "", "#" + name);
    window.scrollTo(0, 0);
  }
  $all(".tab").forEach(function (tab) {
    tab.addEventListener("click", function () { showView(tab.dataset.view); });
  });

  /* ------------------------------------------------------------------ data loading */

  function loadAll() {
    $("#product-list").replaceChildren(el("div", { class: "skeleton" }), el("div", { class: "skeleton" }), el("div", { class: "skeleton" }));
    return Promise.all([
      api("GET", "/api/admin/categories"),
      api("GET", "/api/admin/products"),
      api("GET", "/api/admin/settings"),
    ]).then(function (res) {
      state.categories = res[0].categories;
      state.products = res[1].products;
      state.settings = res[2].settings;
      state.username = res[2].username;
      renderAll();
      fillSettingsForms();
    }).catch(function (err) {
      $("#product-list").replaceChildren(el("div", { class: "empty" }, el("strong", { text: "Menyuni yuklab boʻlmadi." }), err.message,
        el("br"), el("button", { type: "button", class: "btn btn-ghost", text: "Qayta urinish", onclick: loadAll })));
    });
  }

  function refreshCategories(list) {
    state.categories = list;
    renderAll();
  }

  function renderAll() {
    renderStats();
    renderCategoryOptions();
    renderProducts();
    renderCategories();
  }

  /* ------------------------------------------------------------------ products */

  function renderStats() {
    var total = state.products.length;
    var active = state.products.filter(function (p) { return p.is_active; }).length;
    var items = [
      [total, "Mahsulotlar", false], [active, "Menyuda koʻrinadi", true],
      [total - active, "Yashirin", false], [state.categories.length, "Kategoriyalar", false],
    ];
    $("#stats").replaceChildren.apply($("#stats"), items.map(function (it) {
      return el("div", { class: "stat" + (it[2] ? " is-accent" : "") }, el("b", { text: String(it[0]) }), el("span", { text: it[1] }));
    }));
  }

  function renderCategoryOptions() {
    var filter = $("#product-filter-category");
    var current = filter.value;
    filter.replaceChildren(el("option", { value: "", text: "Barcha kategoriyalar" }));
    state.categories.forEach(function (c) {
      filter.appendChild(el("option", { value: String(c.id), text: c.name + " (" + c.product_count + ")" }));
    });
    filter.value = state.categories.some(function (c) { return String(c.id) === current; }) ? current : "";

    var select = $('#form-product select[name="category_id"]');
    var chosen = select.value;
    select.replaceChildren(el("option", { value: "", text: "Kategoriyani tanlang…", disabled: true }));
    state.categories.forEach(function (c) { select.appendChild(el("option", { value: String(c.id), text: c.name })); });
    select.value = chosen;
  }

  function renderProducts() {
    var list = $("#product-list");
    var term = $("#product-search").value.trim().toLowerCase();
    var cat = $("#product-filter-category").value;
    var status = $("#product-filter-status").value;

    var items = state.products.filter(function (p) {
      if (cat && String(p.category_id) !== cat) return false;
      if (status === "active" && !p.is_active) return false;
      if (status === "hidden" && p.is_active) return false;
      if (term && (p.name + " " + p.description + " " + p.category_name).toLowerCase().indexOf(term) === -1) return false;
      return true;
    });

    if (!state.categories.length) {
      list.replaceChildren(el("div", { class: "empty" },
        el("strong", { text: "Avval kategoriya yarating" }),
        "Mahsulotlar “Burgerlar” yoki “Ichimliklar” kabi kategoriyalarga tegishli boʻladi.",
        el("br"),
        el("button", { type: "button", class: "btn btn-primary", text: "Kategoriyalarga oʻtish", onclick: function () { showView("categories"); } })));
      return;
    }
    if (!state.products.length) {
      list.replaceChildren(el("div", { class: "empty" },
        el("strong", { text: "Hali mahsulot yoʻq" }), "Menyuga birinchi mahsulotni qoʻshing.", el("br"),
        el("button", { type: "button", class: "btn btn-primary", text: "＋ Mahsulot qoʻshish", onclick: function () { openProductModal(null); } })));
      return;
    }
    if (!items.length) {
      list.replaceChildren(el("div", { class: "empty" }, el("strong", { text: "Filtrga mos mahsulot topilmadi" }),
        el("button", { type: "button", class: "btn btn-ghost", text: "Filtrlarni tozalash", onclick: function () {
          $("#product-search").value = ""; $("#product-filter-category").value = ""; $("#product-filter-status").value = ""; renderProducts();
        } })));
      return;
    }
    list.replaceChildren.apply(list, items.map(productCard));
  }

  function productCard(p) {
    var thumb = el("img", { class: "p-thumb", src: p.image_url, alt: "", loading: "lazy", width: "96", height: "96" });
    thumb.addEventListener("error", function () { if (thumb.src.indexOf(PLACEHOLDER) === -1) thumb.src = PLACEHOLDER; });

    var toggle = el("input", { type: "checkbox", "aria-label": "Menyuda koʻrinsin: " + p.name });
    toggle.checked = p.is_active;
    toggle.addEventListener("change", function () { toggleActive(p, toggle); });

    return el("article", { class: "p-card" + (p.is_active ? "" : " is-hidden"), "data-id": String(p.id) },
      thumb,
      el("div", { class: "p-info" },
        el("h3", { text: p.name }),
        el("div", { class: "p-meta" },
          el("span", { class: "p-price", text: formatPrice(p.price_cents) }),
          el("span", { class: "badge", text: p.category_name }),
          el("span", { class: "badge " + (p.is_active ? "badge-live" : "badge-hidden"), text: p.is_active ? "Koʻrinadi" : "Yashirin" })),
        p.description ? el("p", { class: "p-desc", text: p.description }) : null),
      el("div", { class: "p-actions" },
        el("label", { class: "mini-switch" }, toggle, el("span", { class: "switch", "aria-hidden": "true" }), el("span", { text: "Menyuda" })),
        el("span", { class: "spacer" }),
        el("button", { type: "button", class: "btn btn-ghost btn-sm", text: "✏️ Tahrirlash", onclick: function () { openProductModal(p); } }),
        el("button", { type: "button", class: "btn btn-ghost btn-sm btn-danger-text", text: "🗑 Oʻchirish", onclick: function () { deleteProduct(p); } })));
  }

  function replaceProduct(updated) {
    var idx = state.products.findIndex(function (x) { return x.id === updated.id; });
    if (idx === -1) state.products.push(updated); else state.products[idx] = updated;
  }

  function reloadCategoryCounts() {
    return api("GET", "/api/admin/categories").then(function (d) { refreshCategories(d.categories); });
  }

  function toggleActive(p, input) {
    input.disabled = true;
    api("PATCH", "/api/admin/products/" + p.id + "/active", { is_active: input.checked })
      .then(function (d) {
        replaceProduct(d.product);
        toast(d.product.is_active ? "“" + d.product.name + "” endi menyuda koʻrinadi." : "“" + d.product.name + "” menyudan yashirildi.");
        renderStats(); renderProducts();
      })
      .catch(function (err) { input.checked = !input.checked; input.disabled = false; toast(err.message, "error"); });
  }

  function deleteProduct(p) {
    confirmDialog("“" + p.name + "” oʻchirilsinmi?", "Bu mahsulot va uning rasmi butunlay oʻchiriladi. Vaqtincha yashirish uchun “Menyuda” tugmasidan foydalaning.", "Mahsulotni oʻchirish")
      .then(function (yes) {
        if (!yes) return;
        return api("DELETE", "/api/admin/products/" + p.id).then(function () {
          state.products = state.products.filter(function (x) { return x.id !== p.id; });
          toast("“" + p.name + "” oʻchirildi.");
          return reloadCategoryCounts();
        });
      })
      .catch(function (err) { toast(err.message, "error"); });
  }

  ["#product-search", "#product-filter-category", "#product-filter-status"].forEach(function (sel) {
    $(sel).addEventListener("input", renderProducts);
  });

  /* ------------------------------------------------------------------ product modal */

  var modal = $("#product-modal");
  var form = $("#form-product");
  var previewImg = $("#image-preview-img");
  var imageEmpty = $("#image-empty");
  var imageInput = $("#image-input");
  var removeImageBtn = $("#btn-remove-image");
  var formError = $("#product-form-error");
  var editing = null;      // product being edited (null = new)
  var pendingImage = null; // File chosen by the admin
  var removeImage = false;
  var previewUrl = null;

  function setPreview(src) {
    if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = null; }
    if (src) {
      previewImg.src = src; previewImg.hidden = false; imageEmpty.hidden = true;
      removeImageBtn.hidden = false; $("#image-btn-label").textContent = "Rasmni almashtirish";
    } else {
      previewImg.removeAttribute("src"); previewImg.hidden = true; imageEmpty.hidden = false;
      removeImageBtn.hidden = true; $("#image-btn-label").textContent = "Rasm yuklash";
    }
  }
  previewImg.addEventListener("error", function () { if (previewImg.src && previewImg.src.indexOf(PLACEHOLDER) === -1) previewImg.src = PLACEHOLDER; });

  function showFormError(msg) { formError.textContent = msg; formError.hidden = !msg; }

  function updateCounter() { $("#desc-counter").textContent = form.description.value.length + " / 400"; }
  form.description.addEventListener("input", updateCounter);

  function openProductModal(p) {
    if (!state.categories.length) {
      toast("Avval kategoriya yarating.", "error");
      showView("categories");
      return;
    }
    editing = p; pendingImage = null; removeImage = false;
    form.reset(); imageInput.value = ""; showFormError("");
    $all(".is-invalid", form).forEach(function (x) { x.classList.remove("is-invalid"); });
    $("#product-modal-title").textContent = p ? "Mahsulotni tahrirlash" : "Mahsulot qoʻshish";
    $("#btn-save-product").textContent = p ? "Saqlash" : "Qoʻshish";

    if (p) {
      form.elements["name"].value = p.name;
      form.description.value = p.description;
      form.price.value = (p.price_cents / 100).toFixed(p.price_cents % 100 === 0 ? 0 : 2);
      form.category_id.value = String(p.category_id);
      form.is_active.checked = p.is_active;
      setPreview(p.has_image ? p.image_url : null);
    } else {
      var filterCat = $("#product-filter-category").value;
      form.category_id.value = filterCat || "";
      form.is_active.checked = true;
      setPreview(null);
    }
    updateCounter();
    openModal(modal);
  }

  $all("[data-close]", modal).forEach(function (b) { b.addEventListener("click", function () { closeModal(modal); }); });
  $("#btn-add-product").addEventListener("click", function () { openProductModal(null); });

  /** Shrink big photos in the browser before upload so the public menu stays fast. */
  function prepareImage(file) {
    return new Promise(function (resolve) {
      if (!/^image\/(jpeg|png|webp)$/.test(file.type)) return resolve(file);
      var url = URL.createObjectURL(file);
      var img = new Image();
      img.onload = function () {
        var max = 1400, w = img.naturalWidth, h = img.naturalHeight;
        var scale = Math.min(1, max / Math.max(w, h));
        if (scale === 1 && file.size < 700 * 1024) { URL.revokeObjectURL(url); return resolve(file); }
        var canvas = document.createElement("canvas");
        canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale);
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        URL.revokeObjectURL(url);
        canvas.toBlob(function (blob) {
          if (!blob || blob.size >= file.size) return resolve(file);
          var ext = blob.type === "image/webp" ? "webp" : blob.type === "image/png" ? "png" : "jpg";
          resolve(new File([blob], "photo." + ext, { type: blob.type }));
        }, "image/webp", 0.85);
      };
      img.onerror = function () { URL.revokeObjectURL(url); resolve(file); };
      img.src = url;
    });
  }

  imageInput.addEventListener("change", function () {
    var file = imageInput.files && imageInput.files[0];
    if (!file) return;
    if (!/^image\/(jpeg|png|webp|gif)$/.test(file.type)) {
      toast("Iltimos, JPG, PNG, WEBP yoki GIF rasm tanlang.", "error");
      imageInput.value = "";
      return;
    }
    prepareImage(file).then(function (ready) {
      if (ready.size > MAX_UPLOAD) {
        toast("Rasm juda katta (maks. 8 MB). Kichikroq rasm tanlang.", "error");
        imageInput.value = "";
        return;
      }
      pendingImage = ready; removeImage = false;
      var url = URL.createObjectURL(ready);
      setPreview(url);   // revokes any earlier preview URL
      previewUrl = url;  // remember this one so it can be revoked later
    });
  });

  removeImageBtn.addEventListener("click", function () {
    pendingImage = null; imageInput.value = "";
    removeImage = !!(editing && editing.has_image);
    setPreview(null);
  });

  function validateProductForm() {
    var problems = [];
    $all(".is-invalid", form).forEach(function (x) { x.classList.remove("is-invalid"); });
    if (!form.elements["name"].value.trim()) { problems.push("Mahsulot nomini kiriting."); form.elements["name"].classList.add("is-invalid"); }
    var price = form.price.value.trim().replace(",", ".");
    if (!price || isNaN(Number(price)) || Number(price) < 0) { problems.push("Toʻgʻri narx kiriting, masalan 9.90"); form.price.classList.add("is-invalid"); }
    if (!form.category_id.value) { problems.push("Kategoriyani tanlang."); form.category_id.classList.add("is-invalid"); }
    return problems;
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var problems = validateProductForm();
    if (problems.length) { showFormError(problems.join(" ")); return; }
    showFormError("");

    var fd = new FormData();
    fd.append("name", form.elements["name"].value);
    fd.append("description", form.description.value);
    fd.append("price", form.price.value);
    fd.append("category_id", form.category_id.value);
    fd.append("is_active", form.is_active.checked ? "1" : "0");
    if (pendingImage) fd.append("image", pendingImage, pendingImage.name || "photo");
    if (removeImage) fd.append("remove_image", "1");

    var btn = $("#btn-save-product");
    busy(btn, true);
    var request = editing ? api("PUT", "/api/admin/products/" + editing.id, fd) : api("POST", "/api/admin/products", fd);
    request.then(function (d) {
      var wasEditing = !!editing;
      replaceProduct(d.product);
      closeModal(modal);
      toast(wasEditing ? "“" + d.product.name + "” saqlandi." : "“" + d.product.name + "” menyuga qoʻshildi.");
      return reloadCategoryCounts().then(function () {
        if (!wasEditing) return api("GET", "/api/admin/products").then(function (r) { state.products = r.products; renderProducts(); });
      });
    }).catch(function (err) {
      showFormError(err.message);
    }).then(function () { busy(btn, false); });
  });

  /* ------------------------------------------------------------------ categories */

  function renderCategories() {
    var list = $("#category-list");
    if (!state.categories.length) {
      list.replaceChildren(el("li", { class: "empty" }, el("strong", { text: "Hali kategoriya yoʻq" }), "Yuqorida birinchi kategoriyani qoʻshing, masalan “Burgerlar”."));
      return;
    }
    list.replaceChildren.apply(list, state.categories.map(function (c, i) {
      return categoryRow(c, i);
    }));
  }

  function categoryRow(c, index) {
    var last = state.categories.length - 1;
    var hiddenCount = c.product_count - c.active_count;
    var sub = c.product_count === 0 ? "Mahsulot yoʻq" :
      c.product_count + " ta mahsulot" + (hiddenCount ? " · " + hiddenCount + " ta yashirin" : "");

    var row = el("li", { class: "c-row", "data-id": String(c.id) });
    var main = el("div", { class: "c-main" }, el("div", { class: "c-name", text: c.name }), el("div", { class: "c-sub", text: sub }));
    var actions = el("div", { class: "c-actions" },
      el("button", { type: "button", class: "btn btn-ghost btn-sm", text: "✏️ Nomini oʻzgartirish", onclick: function () { startRename(row, c); } }),
      el("button", { type: "button", class: "btn btn-ghost btn-sm btn-danger-text", text: "🗑 Oʻchirish", onclick: function () { deleteCategory(c); } }));

    row.append(
      el("div", { class: "c-order" },
        el("button", { type: "button", class: "icon-btn", "aria-label": c.name + " — yuqoriga", text: "▲", disabled: index === 0, onclick: function () { moveCategory(index, -1); } }),
        el("button", { type: "button", class: "icon-btn", "aria-label": c.name + " — pastga", text: "▼", disabled: index === last, onclick: function () { moveCategory(index, 1); } })),
      main, actions);
    return row;
  }

  function startRename(row, c) {
    var input = el("input", { type: "text", maxlength: "50", value: c.name, "aria-label": c.name + " uchun yangi nom" });
    var save = el("button", { type: "button", class: "btn btn-primary btn-sm", text: "Saqlash" });
    var cancel = el("button", { type: "button", class: "btn btn-ghost btn-sm", text: "Bekor qilish", onclick: renderCategories });
    var editor = el("div", { class: "c-edit" }, input, save, cancel);
    $(".c-main", row).replaceWith(editor);
    $(".c-actions", row).hidden = true;
    input.focus(); input.select();

    function submit() {
      var name = input.value.trim();
      if (!name) { input.classList.add("is-invalid"); toast("Kategoriya nomini kiriting.", "error"); return; }
      if (name === c.name) { renderCategories(); return; }
      busy(save, true);
      api("PUT", "/api/admin/categories/" + c.id, { name: name })
        .then(function (d) {
          refreshCategories(d.categories);
          state.products.forEach(function (p) { if (p.category_id === c.id) p.category_name = name; });
          renderProducts();
          toast("Kategoriya nomi “" + name + "” ga oʻzgartirildi.");
        })
        .catch(function (err) { busy(save, false); toast(err.message, "error"); });
    }
    save.addEventListener("click", submit);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); submit(); }
      if (e.key === "Escape") { e.stopPropagation(); renderCategories(); }
    });
  }

  function moveCategory(index, delta) {
    var ids = state.categories.map(function (c) { return c.id; });
    var target = index + delta;
    if (target < 0 || target >= ids.length) return;
    var tmp = ids[index]; ids[index] = ids[target]; ids[target] = tmp;
    api("POST", "/api/admin/categories/reorder", { ids: ids })
      .then(function (d) { refreshCategories(d.categories); reloadProductsOnly(); })
      .catch(function (err) { toast(err.message, "error"); });
  }

  function reloadProductsOnly() {
    return api("GET", "/api/admin/products").then(function (r) { state.products = r.products; renderStats(); renderProducts(); });
  }

  function deleteCategory(c) {
    var text = c.product_count
      ? "“" + c.name + "” ichida " + c.product_count + " ta mahsulot bor. Kategoriya oʻchirilsa, ular ham butunlay oʻchiriladi. Saqlab qolish uchun avval ularni boshqa kategoriyaga oʻtkazing (Tahrirlash → Kategoriya)."
      : "Boʻsh “" + c.name + "” kategoriyasi oʻchiriladi.";
    confirmDialog("“" + c.name + "” kategoriyasi oʻchirilsinmi?", text, c.product_count ? "Kategoriya va mahsulotlarni oʻchirish" : "Kategoriyani oʻchirish")
      .then(function (yes) {
        if (!yes) return;
        var url = "/api/admin/categories/" + c.id + (c.product_count ? "?with_products=1" : "");
        return api("DELETE", url).then(function (d) {
          refreshCategories(d.categories);
          toast("“" + c.name + "” kategoriyasi oʻchirildi.");
          return reloadProductsOnly();
        });
      })
      .catch(function (err) {
        if (err.data && err.data.needs_confirm) { reloadCategoryCounts(); toast("Bu kategoriyada endi mahsulotlar bor. Qayta urinib koʻring.", "error"); }
        else toast(err.message, "error");
      });
  }

  $("#form-add-category").addEventListener("submit", function (e) {
    e.preventDefault();
    var input = this.elements["name"];
    var name = input.value.trim();
    if (!name) { input.classList.add("is-invalid"); return; }
    input.classList.remove("is-invalid");
    var btn = $("button[type=submit]", this);
    busy(btn, true, "Qoʻshilmoqda…");
    api("POST", "/api/admin/categories", { name: name })
      .then(function (d) { refreshCategories(d.categories); input.value = ""; toast("“" + name + "” kategoriyasi qoʻshildi."); })
      .catch(function (err) { toast(err.message, "error"); })
      .then(function () { busy(btn, false); });
  });

  /* ------------------------------------------------------------------ settings */

  function fillSettingsForms() {
    var f = $("#form-settings");
    ["restaurant_name", "tagline", "address", "phone", "hours", "currency_symbol", "currency_position"].forEach(function (k) {
      if (f.elements[k]) f.elements[k].value = state.settings[k] || "";
    });
    $("#form-account").username.value = state.username;
  }

  $("#form-settings").addEventListener("submit", function (e) {
    e.preventDefault();
    var f = this, payload = {};
    ["restaurant_name", "tagline", "address", "phone", "hours", "currency_symbol", "currency_position"].forEach(function (k) {
      payload[k] = f.elements[k].value;
    });
    if (!payload.restaurant_name.trim()) { f.restaurant_name.classList.add("is-invalid"); toast("Restoran nomi boʻsh boʻlishi mumkin emas.", "error"); return; }
    f.restaurant_name.classList.remove("is-invalid");
    var btn = $("button[type=submit]", f);
    busy(btn, true);
    api("PUT", "/api/admin/settings", payload)
      .then(function (d) {
        state.settings = d.settings;
        $("#brand-name").textContent = d.settings.restaurant_name;
        document.title = "Admin · " + d.settings.restaurant_name;
        renderProducts();
        toast("Restoran maʼlumotlari saqlandi.");
      })
      .catch(function (err) { toast(err.message, "error"); })
      .then(function () { busy(btn, false); });
  });

  $("#form-account").addEventListener("submit", function (e) {
    e.preventDefault();
    var f = this;
    if (f.new_password.value && f.new_password.value.length < 8) { toast("Yangi parol kamida 8 ta belgidan iborat boʻlishi kerak.", "error"); return; }
    if (f.new_password.value !== f.confirm_password.value) { toast("Ikkala yangi parol bir xil emas.", "error"); return; }
    if (!f.current_password.value) { toast("Saqlash uchun joriy parolni kiriting.", "error"); return; }
    var btn = $("button[type=submit]", f);
    busy(btn, true);
    api("PUT", "/api/admin/account", {
      username: f.username.value, new_password: f.new_password.value, current_password: f.current_password.value,
    })
      .then(function (d) {
        state.username = d.username;
        f.new_password.value = ""; f.confirm_password.value = ""; f.current_password.value = "";
        toast("Kirish maʼlumotlari yangilandi.");
      })
      .catch(function (err) { toast(err.message, "error"); })
      .then(function () { busy(btn, false); });
  });

  /* ------------------------------------------------------------------ start */

  showView((window.location.hash || "#products").slice(1));
  loadAll();
})();
