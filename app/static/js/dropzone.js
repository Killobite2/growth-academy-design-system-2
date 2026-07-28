(function () {
  const zone = document.getElementById("dropzone");
  const input = document.getElementById("file-input");
  const noteInput = document.getElementById("note-input");
  if (!zone) return;

  function uploadFiles(files) {
    const note = noteInput ? noteInput.value : "";
    [...files].forEach((file) => {
      const body = new FormData();
      body.append("file", file);
      body.append("note", note);
      fetch(window.SAMPLE_UPLOAD_URL, { method: "POST", body })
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
})();
