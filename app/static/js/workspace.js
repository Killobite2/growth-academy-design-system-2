(function () {
  const zone = document.getElementById("dropzone");
  const input = document.getElementById("file-input");
  const grid = document.getElementById("file-grid");

  // -- upload (generalized from dropzone.js) --------------------------------

  function uploadFiles(files) {
    [...files].forEach((file) => {
      const body = new FormData();
      body.append("file", file);
      fetch(window.WORKSPACE_UPLOAD_URL, { method: "POST", body })
        .then((res) => res.json())
        .then(() => window.location.reload())
        .catch((err) => alert("Upload failed: " + err));
    });
  }

  if (zone) {
    zone.addEventListener("click", () => input.click());
    input.addEventListener("change", (e) => uploadFiles(e.target.files));

    ["dragenter", "dragover"].forEach((evt) =>
      zone.addEventListener(evt, (e) => {
        e.preventDefault();
        zone.classList.add("dragover");
      })
    );
    ["dragleave", "drop"].forEach((evt) =>
      zone.addEventListener(evt, (e) => {
        e.preventDefault();
        zone.classList.remove("dragover");
      })
    );
    zone.addEventListener("drop", (e) => {
      if (e.dataTransfer.files.length) uploadFiles(e.dataTransfer.files);
    });
  }

  // -- search/filter ---------------------------------------------------------

  const searchForm = document.getElementById("search-form");
  let debounceTimer = null;

  function runSearch() {
    const q = document.getElementById("search-q").value;
    const type = document.getElementById("search-type").value;
    const tag = document.getElementById("search-tag").value;
    const params = new URLSearchParams({ q, type, tag, partial: "1" });

    fetch(window.WORKSPACE_CATEGORY_URL + "?" + params.toString(), {
      headers: { "X-Requested-With": "XMLHttpRequest" },
    })
      .then((res) => res.text())
      .then((html) => {
        document.getElementById("file-grid").outerHTML = html;
        bindFileGridEvents();
      })
      .catch((err) => alert("Search failed: " + err));
  }

  if (searchForm) {
    searchForm.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runSearch, 300);
    });
    searchForm.addEventListener("submit", (e) => e.preventDefault());
  }

  // -- tags + delete (delegated, since the grid gets replaced by search) ----

  function bindFileGridEvents() {
    document.querySelectorAll(".file-tag-form").forEach((form) => {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const fileId = form.dataset.fileId;
        const name = form.querySelector(".tag-input").value.trim();
        if (!name) return;
        fetch(window.WORKSPACE_URLS.addTag.replace("__FILE__", fileId), {
          method: "POST",
          body: new URLSearchParams({ name }),
        })
          .then((res) => res.json())
          .then(() => runSearch())
          .catch((err) => alert("Failed to add tag: " + err));
      });
    });

    document.querySelectorAll(".tag-remove").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fileId = btn.dataset.fileId;
        const tagId = btn.dataset.tagId;
        const url = window.WORKSPACE_URLS.removeTag
          .replace("__FILE__", fileId)
          .replace(/\/tags\/\d+\/delete$/, `/tags/${tagId}/delete`);
        fetch(url, { method: "POST" })
          .then(() => runSearch())
          .catch((err) => alert("Failed to remove tag: " + err));
      });
    });

    document.querySelectorAll(".file-delete").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!confirm("Move this file to Drive trash?")) return;
        const fileId = btn.dataset.fileId;
        fetch(window.WORKSPACE_URLS.deleteFile.replace("__FILE__", fileId), { method: "POST" })
          .then(() => runSearch())
          .catch((err) => alert("Failed to delete file: " + err));
      });
    });
  }

  if (grid) bindFileGridEvents();
})();
