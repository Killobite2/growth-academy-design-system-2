(function () {
  document.querySelectorAll(".dropzone[data-upload-url]").forEach((zone) => {
    const input = zone.querySelector("input[type=file]");
    const noteInput = zone.dataset.noteInput ? document.getElementById(zone.dataset.noteInput) : null;
    const uploadUrl = zone.dataset.uploadUrl;
    const kind = zone.dataset.kind || "";
    if (!input) return;

    function uploadFiles(files) {
      const note = noteInput ? noteInput.value : "";
      [...files].forEach((file) => {
        const body = new FormData();
        body.append("file", file);
        body.append("note", note);
        if (kind) body.append("kind", kind);
        fetch(uploadUrl, { method: "POST", body })
          .then((res) => res.json())
          .then(() => window.location.reload())
          .catch((err) => alert("Upload failed: " + err));
      });
    }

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
  });
})();
