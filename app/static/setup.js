/* Setup screen: picks the .numbers/.xlsx path via pywebview's native file
 * dialog (never a hand-typed path in the packaged app - hard requirement
 * 2), then POSTs it to /api/config and reloads into the dashboard.
 *
 * The native dialog only exists when this page is running inside the
 * packaged pywebview window (it's bridged through `window.pywebview.api`,
 * set up by desktop.py's `Api` class). When there's no pywebview bridge -
 * i.e. this page loaded in a plain browser during local development -
 * there is no way for a web page to learn a real absolute filesystem
 * path (browsers deliberately don't expose one), so a manual path field
 * is shown instead, clearly labeled as a dev-only fallback.
 */
(function () {
  const chooseBtn = document.getElementById("choose-file-btn");
  const continueBtn = document.getElementById("continue-btn");
  const fileLabel = document.getElementById("file-chosen-label");
  const devNote = document.getElementById("dev-mode-note");
  const devInput = document.getElementById("dev-path-input");
  const errorBanner = document.getElementById("error-banner");
  const nameInput = document.getElementById("display-name");

  let selectedPath = null;

  function showError(message) {
    errorBanner.textContent = message;
    errorBanner.classList.add("visible");
  }

  function clearError() {
    errorBanner.classList.remove("visible");
    errorBanner.textContent = "";
  }

  function setSelectedPath(path) {
    selectedPath = path;
    if (path) {
      fileLabel.textContent = "Selected: " + path;
      fileLabel.classList.add("has-file");
      continueBtn.disabled = false;
    } else {
      continueBtn.disabled = !devHasPath();
    }
  }

  function devHasPath() {
    return devNote.style.display !== "none" && devInput.value.trim().length > 0;
  }

  function hasNativeApi() {
    return !!(window.pywebview && window.pywebview.api && window.pywebview.api.choose_numbers_file);
  }

  function enableDevFallback() {
    devNote.style.display = "block";
    chooseBtn.style.display = "none";
    continueBtn.disabled = !devHasPath();
  }

  chooseBtn.addEventListener("click", async () => {
    if (!hasNativeApi()) {
      enableDevFallback();
      return;
    }
    clearError();
    try {
      const path = await window.pywebview.api.choose_numbers_file();
      if (path) {
        setSelectedPath(path);
      }
    } catch (err) {
      showError("Could not open the file picker: " + err);
    }
  });

  devInput.addEventListener("input", () => {
    continueBtn.disabled = !devHasPath() && !selectedPath;
  });

  continueBtn.addEventListener("click", async () => {
    clearError();
    const path = selectedPath || (devHasPath() ? devInput.value.trim() : null);
    if (!path) {
      showError("Choose a file first.");
      return;
    }
    continueBtn.disabled = true;
    continueBtn.textContent = "Saving\u2026";
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          numbers_path: path,
          display_name: nameInput.value.trim(),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        showError(data.error || "Something went wrong saving that file.");
        continueBtn.disabled = false;
        continueBtn.textContent = "Continue";
        return;
      }
      window.location.href = "/";
    } catch (err) {
      showError("Could not reach the app: " + err);
      continueBtn.disabled = false;
      continueBtn.textContent = "Continue";
    }
  });

  // Give pywebview's injected bridge a moment to attach; if it never
  // shows up, this is a plain-browser dev session, so fall back.
  setTimeout(() => {
    if (!hasNativeApi()) {
      enableDevFallback();
    }
  }, 400);
})();
