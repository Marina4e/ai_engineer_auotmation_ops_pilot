(() => {
  document.querySelectorAll("[data-file-picker]").forEach((picker) => {
    const input = picker.querySelector('input[type="file"]');
    const label = picker.querySelector("[data-file-name]");

    if (!input || !label) {
      return;
    }

    const defaultLabel = label.dataset.defaultLabel || label.textContent.trim();
    input.addEventListener("change", () => {
      const selectedFile = input.files?.[0];
      label.textContent = selectedFile?.name || defaultLabel;
      label.title = selectedFile?.name || "";
      picker.classList.toggle("has-file", Boolean(selectedFile));
    });
  });

  document.querySelectorAll("[data-ai-form]").forEach((form) => {
    const documentSelect = form.querySelector("#document_id");
    const question = form.querySelector("#question");
    const exampleText = form.querySelector("[data-example-text]");
    const useExample = form.querySelector("[data-use-example]");

    const selectedExample = () =>
      documentSelect?.selectedOptions?.[0]?.dataset.example || "";

    const refreshExample = () => {
      const example = selectedExample();
      if (exampleText) {
        exampleText.textContent = example || "Select a document to see an example.";
      }
      if (useExample) {
        useExample.disabled = !example;
      }
    };

    documentSelect?.addEventListener("change", refreshExample);
    useExample?.addEventListener("click", () => {
      const example = selectedExample();
      if (question && example) {
        question.value = example;
        question.focus();
      }
    });
    refreshExample();

    form.addEventListener("submit", () => {
      const submit = form.querySelector("[data-ai-submit]");
      if (submit) {
        submit.disabled = true;
        submit.textContent = "AI is thinking…";
      }
    });
  });

  document.querySelectorAll("[data-copy-ai]").forEach((button) => {
    button.addEventListener("click", () => {
      const textarea = document.querySelector("[data-reply-textarea]");
      if (textarea) {
        textarea.value = button.dataset.aiDraft || "";
        textarea.focus();
      }
    });
  });
})();
