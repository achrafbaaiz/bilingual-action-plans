(() => {
  const body = document.body;
  const sidebarToggle = document.querySelector("[data-sidebar-toggle]");
  const sidebarClosers = document.querySelectorAll("[data-sidebar-close]");

  const setSidebarOpen = (open) => {
    body.classList.toggle("sidebar-open", open);
    sidebarToggle?.setAttribute("aria-expanded", String(open));
  };

  sidebarToggle?.addEventListener("click", () => setSidebarOpen(true));
  sidebarClosers.forEach((button) => {
    button.addEventListener("click", () => setSidebarOpen(false));
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setSidebarOpen(false);
  });

  document.querySelectorAll("[data-dismiss-message]").forEach((button) => {
    button.addEventListener("click", () => button.closest(".message")?.remove());
  });

  document.querySelectorAll("select[data-auto-submit]").forEach((select) => {
    select.addEventListener("change", () => select.form?.requestSubmit());
  });

  const confirmationDialog = document.getElementById("confirmation-dialog");
  const confirmationMessage = document.getElementById("confirmation-message");
  const confirmationAccept = confirmationDialog?.querySelector("[data-confirm-accept]");
  const confirmationCancel = confirmationDialog?.querySelector("[data-confirm-cancel]");
  const defaultConfirmationLabel = confirmationAccept?.textContent || "";
  let pendingSubmission = null;

  const closeConfirmation = () => {
    if (!confirmationDialog) return;
    if (typeof confirmationDialog.close === "function") confirmationDialog.close();
    else confirmationDialog.removeAttribute("open");
  };

  const openConfirmation = (form, submitter) => {
    if (!confirmationDialog || !confirmationMessage || !confirmationAccept) return false;
    pendingSubmission = { form, submitter };
    confirmationMessage.textContent = submitter.dataset.confirm;
    confirmationAccept.textContent =
      submitter.dataset.confirmLabel || defaultConfirmationLabel;
    const isDangerous = submitter.classList.contains("button--danger");
    confirmationAccept.classList.toggle("button--danger", isDangerous);
    confirmationAccept.classList.toggle("button--primary", !isDangerous);
    if (typeof confirmationDialog.showModal === "function") confirmationDialog.showModal();
    else confirmationDialog.setAttribute("open", "");
    confirmationCancel?.focus();
    return true;
  };

  confirmationCancel?.addEventListener("click", () => {
    pendingSubmission = null;
    closeConfirmation();
  });
  confirmationDialog?.addEventListener("cancel", () => {
    pendingSubmission = null;
  });
  confirmationAccept?.addEventListener("click", () => {
    const submission = pendingSubmission;
    pendingSubmission = null;
    closeConfirmation();
    if (!submission) return;
    submission.submitter.dataset.confirmed = "true";
    submission.form.requestSubmit(submission.submitter);
  });

  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const submitter = event.submitter;
      const requiredTargetId = submitter?.dataset.requireTarget || "";
      form.querySelectorAll("[data-conditionally-required]").forEach((target) => {
        const required = target.id === requiredTargetId;
        target.required = required;
        target.closest(".field")?.classList.toggle("is-required", required);
      });
      const requiredTarget = document.getElementById(
        requiredTargetId
      );
      if (requiredTarget && !requiredTarget.value.trim()) {
        event.preventDefault();
        requiredTarget.required = true;
        requiredTarget.focus();
        requiredTarget.reportValidity();
        return;
      }
      const message = submitter?.dataset.confirm;
      if (message && submitter.dataset.confirmed !== "true" && openConfirmation(form, submitter)) {
        event.preventDefault();
        return;
      }
      if (submitter?.dataset.confirmed === "true") delete submitter.dataset.confirmed;
      if (submitter?.dataset.loadingLabel) {
        submitter.classList.add("is-loading");
        submitter.setAttribute("aria-disabled", "true");
        submitter.textContent = submitter.dataset.loadingLabel;
      }
    });
  });

  const updateDecisionRequirement = (select) => {
    const target = document.getElementById(select.dataset.reasonTarget || "");
    if (!target) return;
    const requiredValue = select.dataset.reasonValue;
    target.required = select.value === requiredValue;
    target.closest(".review-field")?.classList.toggle("is-required", target.required);
  };
  document.querySelectorAll("select[data-reason-target]").forEach((select) => {
    select.addEventListener("change", () => updateDecisionRequirement(select));
    updateDecisionRequirement(select);
  });

  const periodInputs = document.querySelectorAll('input[name="plan_type"]');
  const updatePeriodFields = () => {
    const selected = document.querySelector('input[name="plan_type"]:checked')?.value;
    document.querySelectorAll("[data-show-for]").forEach((field) => {
      field.hidden = !field.dataset.showFor.split(" ").includes(selected || "");
    });
  };
  periodInputs.forEach((input) => input.addEventListener("change", updatePeriodFields));
  updatePeriodFields();
})();
