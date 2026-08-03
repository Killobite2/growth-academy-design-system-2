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

// Pre-fill the swatches/font fields with the top suggestion for each role as
// soon as the page loads, so a scan's findings are visible immediately instead
// of requiring a click per chip. Nothing is saved until "Save colors"/"Save
// fonts" is clicked -- this only changes what's shown in the form.
(function () {
  const dataEl = document.getElementById("brand-suggestions-data");
  if (!dataEl) return;
  let data;
  try {
    data = JSON.parse(dataEl.textContent);
  } catch (e) {
    return;
  }
  for (const [role, suggestions] of Object.entries(data.colors || {})) {
    if (suggestions && suggestions.length) applyColorSuggestion(role, suggestions[0].hex);
  }
  for (const [role, suggestions] of Object.entries(data.fonts || {})) {
    if (suggestions && suggestions.length) applyFontSuggestion(role, suggestions[0].name);
  }
})();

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
