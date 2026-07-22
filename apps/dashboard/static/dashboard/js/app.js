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
  document.querySelectorAll("#app-sidebar a").forEach((link) => {
    link.addEventListener("click", () => setSidebarOpen(false));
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

  document.querySelectorAll("[data-print-report]").forEach((button) => {
    button.addEventListener("click", () => window.print());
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
  const referenceYear = document.getElementById("id_reference_year");
  const updatePlanLockNotice = () => {
    const notice = document.querySelector("[data-plan-lock-notice]");
    if (!notice) return;
    const selected = document.querySelector('input[name="plan_type"]:checked')?.value;
    notice.hidden = !(
      selected === notice.dataset.planType
      && referenceYear?.value === notice.dataset.referenceYear
    );
  };
  const updatePeriodFields = () => {
    const selected = document.querySelector('input[name="plan_type"]:checked')?.value;
    document.querySelectorAll("[data-show-for]").forEach((field) => {
      const isVisible = field.dataset.showFor.split(" ").includes(selected || "");
      field.hidden = !isVisible;
      if (!field.dataset.requiredFor) return;
      const isRequired = isVisible && field.dataset.requiredFor.split(" ").includes(selected || "");
      const control = field.querySelector("input, select, textarea");
      if (control) control.required = isRequired;
      const marker = field.querySelector("[data-period-required-marker]");
      if (marker) marker.hidden = !isRequired;
    });
  };
  periodInputs.forEach((input) => input.addEventListener("change", () => {
    updatePeriodFields();
    updatePlanLockNotice();
  }));
  updatePeriodFields();

  const updatePeriodYears = () => {
    const year = Number(referenceYear?.value);
    if (!Number.isFinite(year)) return;
    document.querySelectorAll("[data-period-offset]").forEach((node) => {
      node.textContent = year + Number(node.dataset.periodOffset);
    });
  };
  referenceYear?.addEventListener("input", () => {
    updatePeriodYears();
    updatePlanLockNotice();
  });
  updatePeriodYears();
  updatePlanLockNotice();

  document.querySelectorAll("[data-measures]").forEach((editor) => {
    const list = editor.querySelector("[data-measure-list]");
    const template = editor.querySelector("[data-measure-template]");
    const addButton = editor.querySelector("[data-measure-add]");
    const totalForms = editor.querySelector('[name="measures-TOTAL_FORMS"]');
    if (!list || !template || !addButton || !totalForms) return;

    const activeRows = () =>
      [...list.querySelectorAll("[data-measure-row]")].filter((row) => !row.hidden);

    const normalizeOrder = () => {
      const rows = activeRows();
      rows.forEach((row, index) => {
        const orderInput = row.querySelector('[name$="-ORDER"]');
        const number = row.querySelector("[data-measure-number]");
        const up = row.querySelector("[data-measure-up]");
        const down = row.querySelector("[data-measure-down]");
        const remove = row.querySelector("[data-measure-remove]");
        if (orderInput) orderInput.value = String(index + 1);
        if (number) number.textContent = String(index + 1);
        if (up) up.disabled = index === 0;
        if (down) down.disabled = index === rows.length - 1;
        if (remove) remove.disabled = rows.length === 1;
      });
    };

    const removeRow = (row) => {
      if (activeRows().length === 1) return;
      const idInput = row.querySelector('[name$="-id"]');
      const deleteInput = row.querySelector('[name$="-DELETE"]');
      if (idInput?.value && deleteInput) {
        deleteInput.value = "on";
        row.hidden = true;
      } else {
        row.remove();
      }
      normalizeOrder();
    };

    list.addEventListener("click", (event) => {
      const button = event.target.closest("button");
      const row = button?.closest("[data-measure-row]");
      if (!button || !row) return;
      if (button.matches("[data-measure-remove]")) removeRow(row);
      const rows = activeRows();
      const index = rows.indexOf(row);
      if (button.matches("[data-measure-up]") && index > 0) {
        list.insertBefore(row, rows[index - 1]);
      }
      if (
        button.matches("[data-measure-down]")
        && index >= 0
        && index < rows.length - 1
      ) {
        list.insertBefore(rows[index + 1], row);
      }
      normalizeOrder();
    });

    addButton.addEventListener("click", () => {
      const index = Number(totalForms.value);
      const wrapper = document.createElement("div");
      wrapper.innerHTML = template.innerHTML.replaceAll("__prefix__", String(index)).trim();
      const row = wrapper.firstElementChild;
      if (!row) return;
      list.append(row);
      totalForms.value = String(index + 1);
      normalizeOrder();
      row.querySelector("textarea, input")?.focus();
    });

    list.querySelectorAll('[name$="-DELETE"]').forEach((input) => {
      if (["1", "on", "true"].includes(input.value.toLowerCase())) {
        input.closest("[data-measure-row]").hidden = true;
      }
    });
    normalizeOrder();
  });

  document.querySelectorAll("[data-extra-fields]").forEach((editor) => {
    const list = editor.querySelector("[data-extra-field-list]");
    const template = editor.querySelector("[data-extra-field-template]");
    const addButton = editor.querySelector("[data-extra-field-add]");
    const totalForms = editor.querySelector('[name$="-TOTAL_FORMS"]');
    if (!list || !template || !addButton || !totalForms) return;

    const activeRows = () =>
      [...list.querySelectorAll("[data-extra-field-row]")].filter((row) => !row.hidden);

    const normalizeOrder = () => {
      const rows = activeRows();
      rows.forEach((row, index) => {
        const orderInput = row.querySelector('[name$="-ORDER"]');
        const number = row.querySelector("[data-extra-field-number]");
        const up = row.querySelector("[data-extra-field-up]");
        const down = row.querySelector("[data-extra-field-down]");
        if (orderInput) orderInput.value = String(index + 1);
        if (number) number.textContent = String(index + 1);
        if (up) up.disabled = index === 0;
        if (down) down.disabled = index === rows.length - 1;
      });
    };

    const removeRow = (row) => {
      const idInput = row.querySelector('[name$="-id"]');
      const deleteInput = row.querySelector('[name$="-DELETE"]');
      if (idInput?.value && deleteInput) {
        deleteInput.value = "on";
        row.hidden = true;
      } else {
        row.remove();
      }
      normalizeOrder();
    };

    list.addEventListener("click", (event) => {
      const button = event.target.closest("button");
      const row = button?.closest("[data-extra-field-row]");
      if (!button || !row) return;
      if (button.matches("[data-extra-field-remove]")) removeRow(row);
      const rows = activeRows();
      const index = rows.indexOf(row);
      if (button.matches("[data-extra-field-up]")) {
        if (index > 0) list.insertBefore(row, rows[index - 1]);
      }
      if (button.matches("[data-extra-field-down]")) {
        if (index >= 0 && index < rows.length - 1) {
          list.insertBefore(rows[index + 1], row);
        }
      }
      normalizeOrder();
    });

    addButton.addEventListener("click", () => {
      const index = Number(totalForms.value);
      const wrapper = document.createElement("div");
      wrapper.innerHTML = template.innerHTML.replaceAll("__prefix__", String(index)).trim();
      const row = wrapper.firstElementChild;
      if (!row) return;
      list.append(row);
      totalForms.value = String(index + 1);
      normalizeOrder();
      row.querySelector("input, textarea")?.focus();
    });

    list.querySelectorAll('[name$="-DELETE"]').forEach((input) => {
      if (["1", "on", "true"].includes(input.value.toLowerCase())) {
        input.closest("[data-extra-field-row]").hidden = true;
      }
    });
    normalizeOrder();
  });

  document.querySelectorAll(".field").forEach((field) => {
    const control = field.querySelector("input, select, textarea");
    if (!control) return;
    const isInvalid = field.matches(".field--error, .field--attention");
    if (isInvalid) control.setAttribute("aria-invalid", "true");
    const errorIds = [...field.querySelectorAll(".field-error[id]")]
      .map((error) => error.id);
    const helpIds = [...field.querySelectorAll("small[id]")]
      .map((help) => help.id);
    const describedBy = [
      control.getAttribute("aria-describedby"),
      ...helpIds,
      ...errorIds,
    ]
      .filter(Boolean)
      .join(" ");
    if (describedBy) control.setAttribute("aria-describedby", describedBy);
  });

  document.querySelectorAll(".field--attention").forEach((field) => {
    const control = field.querySelector("input, select, textarea");
    control?.addEventListener("input", () => {
      if (!control.value.trim()) return;
      field.classList.remove("field--attention");
      control.removeAttribute("aria-invalid");
    });
  });

  const errorSummary = document.querySelector("[data-form-error-summary]");
  const firstErrorLink = errorSummary?.querySelector('a[href^="#"]');
  const scrollBehavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ? "auto"
    : "smooth";
  if (firstErrorLink) {
    window.setTimeout(() => {
      const target = document.querySelector(firstErrorLink.getAttribute("href"));
      if (!target) return;
      target.scrollIntoView({ behavior: scrollBehavior, block: "center" });
      const focusTarget = target.matches("input, select, textarea, button")
        ? target
        : target.querySelector("input, select, textarea, button") || target;
      focusTarget.focus({ preventScroll: true });
    }, 100);
  } else {
    const attentionField = document.querySelector(".field--attention");
    const validationPanel = document.querySelector("[data-plan-validation-panel]");
    const target = attentionField || validationPanel;
    if (target) {
      window.setTimeout(() => {
        target.scrollIntoView({ behavior: scrollBehavior, block: "center" });
        const focusTarget = attentionField?.querySelector(
          "input, select, textarea, button"
        ) || target;
        focusTarget.focus({ preventScroll: true });
      }, 100);
    }
  }
})();
