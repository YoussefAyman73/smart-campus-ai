/**
 * Smart Campus AI - Shared Application Shell
 * Manages module switching across Campus Navigation, Classroom Scheduling, and Smart Parking.
 */
(function () {
  "use strict";

  const navButtons = document.querySelectorAll(".nav-item[data-module]");
  const moduleViews = document.querySelectorAll(".module-view");

  function switchModule(moduleName) {
    navButtons.forEach((btn) => {
      const isActive = btn.dataset.module === moduleName;
      btn.classList.toggle("active", isActive);
      if (isActive) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    });

    moduleViews.forEach((view) => {
      const isActive = view.id === `module-${moduleName}`;
      view.classList.toggle("active", isActive);
    });
  }

  navButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      switchModule(btn.dataset.module);
    });
  });

  window.SmartCampusApp = { switchModule };
})();
