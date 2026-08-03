function applyColorSuggestion(role, hex) {
  const input = document.getElementById("color-input-" + role);
  if (!input) return;
  input.value = hex;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

function applyFontSuggestion(role, name) {
  const input = document.getElementById("font-input-" + role);
  if (!input) return;
  input.value = name;
}

(function () {
  const form = document.getElementById("logo-upload-form");
  const input = document.getElementById("logo-upload-input");
  if (!form || !input) return;

  form.addEventListener("dragover", (e) => {
    e.preventDefault();
    form.classList.add("dragover");
  });
  form.addEventListener("dragleave", () => form.classList.remove("dragover"));
  form.addEventListener("drop", (e) => {
    e.preventDefault();
    form.classList.remove("dragover");
    if (e.dataTransfer.files.length) {
      input.files = e.dataTransfer.files;
    }
  });
})();
