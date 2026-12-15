/**
 * Smart Campus AI - Classroom Scheduling Module Frontend
 * Connects to /api/scheduling/data, /api/scheduling/solve, /api/scheduling/courses, and /api/scheduling/reset.
 */
(function () {
  "use strict";

  const ROOM_TYPE_LABELS = {
    lecture_hall: "Lecture Hall",
    computer_lab: "Computer Lab",
    seminar: "Seminar Room",
  };

  const EQUIPMENT_OPTIONS = [
    "projector",
    "recording",
    "mic",
    "whiteboard",
    "workstations",
    "gpu",
  ];

  const generateBtn = document.getElementById("sched-generate-btn");
  const resetBtn = document.getElementById("sched-reset-btn");
  const courseForm = document.getElementById("scheduling-course-form");

  const codeInput = document.getElementById("sched-course-code");
  const enrollmentInput = document.getElementById("sched-course-enrollment");
  const titleInput = document.getElementById("sched-course-title");
  const instructorInput = document.getElementById("sched-course-instructor");
  const typeSelect = document.getElementById("sched-course-type");
  const equipmentContainer = document.getElementById("sched-equipment-options");
  const slotsContainer = document.getElementById("sched-slots-options");

  const coursesCountEl = document.getElementById("sched-courses-count");
  const coursesListEl = document.getElementById("sched-courses-list");

  const errorBanner = document.getElementById("scheduling-error");
  const summaryCard = document.getElementById("scheduling-summary");
  const statsTextEl = document.getElementById("sched-stats-text");
  const algorithmBadge = document.getElementById("sched-algorithm-badge");
  const assignmentsTbody = document.getElementById("sched-assignments-tbody");

  const roomsCountEl = document.getElementById("sched-rooms-count");
  const classroomsGrid = document.getElementById("sched-classrooms-grid");

  let schedulingData = { time_slots: [], classrooms: [], courses: [] };
  let slotLabelMap = {};

  function showError(message) {
    errorBanner.textContent = message;
    errorBanner.classList.remove("hidden");
    summaryCard.classList.add("hidden");
  }

  function clearError() {
    errorBanner.textContent = "";
    errorBanner.classList.add("hidden");
  }

  function renderCheckboxes() {
    equipmentContainer.innerHTML = "";
    EQUIPMENT_OPTIONS.forEach((eq) => {
      const label = document.createElement("label");
      label.className = "sched-chip";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = eq;
      cb.name = "equipment";
      const span = document.createElement("span");
      span.textContent = eq;
      label.appendChild(cb);
      label.appendChild(span);
      equipmentContainer.appendChild(label);
    });

    slotsContainer.innerHTML = "";
    (schedulingData.time_slots || []).forEach((slot) => {
      const label = document.createElement("label");
      label.className = "sched-chip";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.value = slot.id;
      cb.name = "preferred_slots";
      const span = document.createElement("span");
      span.textContent = slot.label;
      label.appendChild(cb);
      label.appendChild(span);
      slotsContainer.appendChild(label);
    });
  }

  function renderCoursesList() {
    const courses = schedulingData.courses || [];
    coursesCountEl.textContent = `${courses.length} course${courses.length === 1 ? "" : "s"}`;
    coursesListEl.innerHTML = "";

    if (courses.length === 0) {
      const li = document.createElement("li");
      li.className = "alt-empty";
      li.textContent = "No courses in queue. Add a course above to test scheduling.";
      coursesListEl.appendChild(li);
      return;
    }

    courses.forEach((course) => {
      const li = document.createElement("li");
      li.className = "sched-course-item";

      const top = document.createElement("div");
      top.className = "sched-course-top";

      const titleWrap = document.createElement("div");
      const codeEl = document.createElement("strong");
      codeEl.textContent = `${course.code} — ${course.title}`;
      titleWrap.appendChild(codeEl);

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "btn-secondary btn-compact";
      removeBtn.textContent = "Remove";
      removeBtn.addEventListener("click", () => deleteCourse(course.code));

      top.appendChild(titleWrap);
      top.appendChild(removeBtn);

      const meta = document.createElement("div");
      meta.className = "sched-course-meta";
      const typeText = course.required_type
        ? ROOM_TYPE_LABELS[course.required_type] || course.required_type
        : "Any room";
      const eqText =
        course.required_equipment && course.required_equipment.length > 0
          ? ` · Needs: ${course.required_equipment.join(", ")}`
          : "";
      meta.textContent = `${course.instructor} · ${course.enrollment} students · ${typeText}${eqText}`;

      const slotsMeta = document.createElement("div");
      slotsMeta.className = "sched-course-slots";
      const slotLabels = (course.preferred_slots || []).map((sid) => slotLabelMap[sid] || sid);
      slotsMeta.textContent =
        slotLabels.length > 0 ? `Slots: ${slotLabels.join(" | ")}` : "Slots: Any available";

      li.appendChild(top);
      li.appendChild(meta);
      li.appendChild(slotsMeta);
      coursesListEl.appendChild(li);
    });
  }

  function renderClassroomsGrid() {
    const rooms = schedulingData.classrooms || [];
    roomsCountEl.textContent = `${rooms.length} classrooms configured`;
    classroomsGrid.innerHTML = "";

    rooms.forEach((room) => {
      const card = document.createElement("article");
      card.className = "lot-card";

      const header = document.createElement("div");
      header.className = "lot-card-header";

      const titleWrap = document.createElement("div");
      const title = document.createElement("h4");
      title.className = "lot-card-title";
      title.textContent = `${room.id} · ${room.name}`;
      const sub = document.createElement("p");
      sub.className = "lot-card-subtitle";
      sub.textContent = `${room.building} · ${ROOM_TYPE_LABELS[room.type] || room.type}`;
      titleWrap.appendChild(title);
      titleWrap.appendChild(sub);

      const capBadge = document.createElement("span");
      capBadge.className = "lot-status-pill lot-status-open";
      capBadge.textContent = `Cap ${room.capacity}`;

      header.appendChild(titleWrap);
      header.appendChild(capBadge);
      card.appendChild(header);

      const eqRow = document.createElement("div");
      eqRow.className = "spot-types-row";
      (room.equipment || []).forEach((eq) => {
        const pill = document.createElement("span");
        pill.className = "spot-type-pill";
        pill.textContent = eq;
        eqRow.appendChild(pill);
      });
      card.appendChild(eqRow);

      const avail = document.createElement("div");
      avail.className = "sched-room-slots";
      avail.textContent = `Open slots: ${room.available_slots.length} / ${
        (schedulingData.time_slots || []).length
      }`;
      card.appendChild(avail);

      classroomsGrid.appendChild(card);
    });
  }

  function renderScheduleResult(result) {
    if (!result.success) {
      showError(result.error || "No valid classroom schedule could be found.");
      return;
    }

    clearError();
    algorithmBadge.textContent = result.algorithm || "CSP Backtracking";

    const stats = result.stats || {};
    statsTextEl.textContent = `${stats.scheduled_count || 0}/${stats.total_courses || 0} courses scheduled · ${
      stats.nodes_explored || 0
    } nodes explored · ${stats.backtracks || 0} backtracks`;

    assignmentsTbody.innerHTML = "";
    if (!result.assignments || result.assignments.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 5;
      td.className = "alt-empty";
      td.textContent = "No courses to schedule.";
      tr.appendChild(td);
      assignmentsTbody.appendChild(tr);
    } else {
      result.assignments.forEach((item) => {
        const tr = document.createElement("tr");

        const tdCourse = document.createElement("td");
        tdCourse.innerHTML = `<strong>${escapeHtml(item.course_code)}</strong><div class="sched-cell-sub">${escapeHtml(
          item.course_title
        )}</div>`;

        const tdInst = document.createElement("td");
        tdInst.textContent = item.instructor;

        const tdRoom = document.createElement("td");
        tdRoom.innerHTML = `<strong>${escapeHtml(item.room_id)}</strong><div class="sched-cell-sub">${escapeHtml(
          item.room_name
        )}</div>`;

        const tdSlot = document.createElement("td");
        const slotPill = document.createElement("span");
        slotPill.className = "sched-slot-badge";
        slotPill.textContent = item.slot_label || item.slot_id;
        tdSlot.appendChild(slotPill);

        const tdCap = document.createElement("td");
        tdCap.textContent = `${item.enrollment} / ${item.room_capacity} (${item.utilization_pct}%)`;

        tr.appendChild(tdCourse);
        tr.appendChild(tdInst);
        tr.appendChild(tdRoom);
        tr.appendChild(tdSlot);
        tr.appendChild(tdCap);
        assignmentsTbody.appendChild(tr);
      });
    }

    summaryCard.classList.remove("hidden");
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function generateSchedule() {
    clearError();
    try {
      const response = await fetch("/api/scheduling/solve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const result = await response.json();
      renderScheduleResult(result);
    } catch (err) {
      showError("Failed to communicate with the Classroom Scheduling backend.");
    }
  }

  async function deleteCourse(code) {
    clearError();
    try {
      const response = await fetch("/api/scheduling/courses", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "delete", code }),
      });
      const res = await response.json();
      if (!response.ok || !res.success) {
        showError(res.error || "Unable to remove course.");
        return;
      }
      schedulingData = res.data || schedulingData;
      renderCoursesList();
      await generateSchedule();
    } catch (err) {
      showError("Failed to remove course.");
    }
  }

  courseForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const code = codeInput.value.trim();
    const title = titleInput.value.trim();
    const instructor = instructorInput.value.trim();
    const enrollment = Number(enrollmentInput.value);

    if (!code || !title || !instructor || !Number.isFinite(enrollment) || enrollment <= 0) {
      showError("Please enter a valid course code, title, instructor, and positive enrollment.");
      return;
    }

    const selectedEquipment = Array.from(
      equipmentContainer.querySelectorAll('input[type="checkbox"]:checked')
    ).map((cb) => cb.value);

    const selectedSlots = Array.from(
      slotsContainer.querySelectorAll('input[type="checkbox"]:checked')
    ).map((cb) => cb.value);

    try {
      const response = await fetch("/api/scheduling/courses", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "add",
          course: {
            code,
            title,
            instructor,
            enrollment,
            required_type: typeSelect.value || null,
            required_equipment: selectedEquipment,
            preferred_slots: selectedSlots,
          },
        }),
      });
      const res = await response.json();
      if (!response.ok || !res.success) {
        showError(res.error || "Unable to add course.");
        return;
      }

      schedulingData = res.data || schedulingData;
      renderCoursesList();
      courseForm.reset();
      enrollmentInput.value = "35";
      await generateSchedule();
    } catch (err) {
      showError("Failed to add course to scheduling queue.");
    }
  });

  generateBtn.addEventListener("click", generateSchedule);

  resetBtn.addEventListener("click", async () => {
    clearError();
    try {
      const response = await fetch("/api/scheduling/reset", { method: "POST" });
      const res = await response.json();
      if (!response.ok || !res.success) {
        throw new Error(res.error || "Unable to reset scheduling data.");
      }
      schedulingData = res.data || schedulingData;
      renderCoursesList();
      renderClassroomsGrid();
      await generateSchedule();
    } catch (err) {
      showError(err.message || "Failed to reset scheduling data.");
    }
  });

  async function initScheduling() {
    try {
      const response = await fetch("/api/scheduling/data");
      if (!response.ok) {
        throw new Error("Failed to load classroom scheduling data.");
      }
      schedulingData = await response.json();
      slotLabelMap = {};
      (schedulingData.time_slots || []).forEach((s) => {
        slotLabelMap[s.id] = s.label;
      });
      renderCheckboxes();
      renderCoursesList();
      renderClassroomsGrid();
    } catch (err) {
      showError(err.message || "Unable to initialize Classroom Scheduling.");
    }
  }

  initScheduling();
})();
