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

  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const submitter = event.submitter;
      const requiredTarget = document.getElementById(
        submitter?.dataset.requireTarget || ""
      );
      if (requiredTarget && !requiredTarget.value.trim()) {
        event.preventDefault();
        requiredTarget.required = true;
        requiredTarget.focus();
        requiredTarget.reportValidity();
        return;
      }
      const message = submitter?.dataset.confirm;
      if (message && !window.confirm(message)) {
        event.preventDefault();
        return;
      }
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
