/**
 * Smart Campus AI - Campus Navigation Module Frontend
 * Connects to /api/locations and /api/navigate (A* backend) and renders
 * the route over the attached campus map image.
 */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  const startSelect = document.getElementById("start-select");
  const destinationSelect = document.getElementById("destination-select");
  const swapBtn = document.getElementById("swap-locations-btn");
  const routeForm = document.getElementById("route-form");
  const routeError = document.getElementById("route-error");
  const routeSummary = document.getElementById("route-summary");

  const summaryAlgorithm = document.getElementById("summary-algorithm");
  const summaryStart = document.getElementById("summary-start");
  const summaryDestination = document.getElementById("summary-destination");
  const summaryDistance = document.getElementById("summary-distance");
  const summaryExplored = document.getElementById("summary-explored");
  const routeStepsList = document.getElementById("route-steps-list");

  const mapViewport = document.getElementById("map-viewport");
  const mapStage = document.getElementById("map-stage");
  const mapOverlay = document.getElementById("map-overlay");
  const mapTooltip = document.getElementById("map-tooltip");
  const togglePinsCheckbox = document.getElementById("toggle-pins-checkbox");
  const zoomInBtn = document.getElementById("zoom-in-btn");
  const zoomOutBtn = document.getElementById("zoom-out-btn");
  const zoomResetBtn = document.getElementById("zoom-reset-btn");

  let campusLocations = [];
  let currentRouteData = null;

  // Pan & Zoom state
  let scale = 1;
  let translateX = 0;
  let translateY = 0;
  let isDragging = false;
  let dragStartX = 0;
  let dragStartY = 0;

  function applyTransform() {
    mapStage.style.transform = `translate(${translateX}px, ${translateY}px) scale(${scale})`;
  }

  function clampScale(nextScale) {
    return Math.min(3.5, Math.max(1, nextScale));
  }

  function resetView() {
    scale = 1;
    translateX = 0;
    translateY = 0;
    applyTransform();
  }

  function zoomAt(factor, centerX, centerY) {
    const prevScale = scale;
    const nextScale = clampScale(prevScale * factor);
    if (nextScale === prevScale) return;

    const ratio = nextScale / prevScale;
    translateX = centerX - (centerX - translateX) * ratio;
    translateY = centerY - (centerY - translateY) * ratio;
    scale = nextScale;

    if (scale === 1) {
      translateX = 0;
      translateY = 0;
    }
    applyTransform();
  }

  zoomInBtn.addEventListener("click", () => {
    const rect = mapViewport.getBoundingClientRect();
    zoomAt(1.25, rect.width / 2, rect.height / 2);
  });

  zoomOutBtn.addEventListener("click", () => {
    const rect = mapViewport.getBoundingClientRect();
    zoomAt(0.8, rect.width / 2, rect.height / 2);
  });

  zoomResetBtn.addEventListener("click", resetView);

  mapViewport.addEventListener(
    "wheel",
    (event) => {
      event.preventDefault();
      const rect = mapViewport.getBoundingClientRect();
      const cx = event.clientX - rect.left;
      const cy = event.clientY - rect.top;
      const factor = event.deltaY < 0 ? 1.15 : 0.87;
      zoomAt(factor, cx, cy);
    },
    { passive: false }
  );

  mapViewport.addEventListener("mousedown", (event) => {
    if (event.button !== 0) return;
    isDragging = true;
    dragStartX = event.clientX - translateX;
    dragStartY = event.clientY - translateY;
    mapViewport.classList.add("dragging");
  });

  window.addEventListener("mousemove", (event) => {
    if (!isDragging) return;
    translateX = event.clientX - dragStartX;
    translateY = event.clientY - dragStartY;
    applyTransform();
  });

  window.addEventListener("mouseup", () => {
    if (!isDragging) return;
    isDragging = false;
    mapViewport.classList.remove("dragging");
  });

  function showError(message) {
    routeError.textContent = message;
    routeError.classList.remove("hidden");
    routeSummary.classList.add("hidden");
  }

  function clearError() {
    routeError.textContent = "";
    routeError.classList.add("hidden");
  }

  function createSvgElement(tag, attrs) {
    const el = document.createElementNS(SVG_NS, tag);
    Object.entries(attrs).forEach(([key, value]) => {
      el.setAttribute(key, String(value));
    });
    return el;
  }

  function showTooltip(text, clientX, clientY) {
    const rect = mapViewport.getBoundingClientRect();
    mapTooltip.textContent = text;
    mapTooltip.style.left = `${clientX - rect.left + 12}px`;
    mapTooltip.style.top = `${clientY - rect.top - 28}px`;
    mapTooltip.classList.remove("hidden");
  }

  function hideTooltip() {
    mapTooltip.classList.add("hidden");
  }

  function renderMapOverlay() {
    mapOverlay.innerHTML = "";

    const startId = currentRouteData ? currentRouteData.start_id : startSelect.value;
    const destId = currentRouteData ? currentRouteData.destination_id : destinationSelect.value;

    // 1. Optional clickable landmark pins
    if (togglePinsCheckbox.checked) {
      const pinsGroup = createSvgElement("g", { class: "landmark-pins" });
      campusLocations.forEach((loc) => {
        if (loc.id === startId || loc.id === destId) return;

        const pin = createSvgElement("circle", {
          cx: loc.x,
          cy: loc.y,
          r: 4.5,
          fill: "#0f172a",
          "fill-opacity": "0.75",
          stroke: "#ffffff",
          "stroke-width": "1.5",
          style: "cursor: pointer;",
        });

        pin.addEventListener("mouseenter", (e) => showTooltip(loc.name, e.clientX, e.clientY));
        pin.addEventListener("mousemove", (e) => showTooltip(loc.name, e.clientX, e.clientY));
        pin.addEventListener("mouseleave", hideTooltip);
        pin.addEventListener("click", (e) => {
          e.stopPropagation();
          if (!startSelect.value) {
            startSelect.value = loc.id;
          } else {
            destinationSelect.value = loc.id;
          }
        });

        pinsGroup.appendChild(pin);
      });
      mapOverlay.appendChild(pinsGroup);
    }

    // 2. Calculated A* Route Polyline
    if (currentRouteData && currentRouteData.found && currentRouteData.route.length > 0) {
      const route = currentRouteData.route;

      if (route.length > 1) {
        const pointsStr = route.map((n) => `${n.x},${n.y}`).join(" ");

        // White outer casing for contrast against map roads
        const casing = createSvgElement("polyline", {
          points: pointsStr,
          fill: "none",
          stroke: "#ffffff",
          "stroke-width": "7",
          "stroke-linecap": "round",
          "stroke-linejoin": "round",
          "stroke-opacity": "0.9",
        });

        const routeLine = createSvgElement("polyline", {
          points: pointsStr,
          fill: "none",
          stroke: "#2563eb",
          "stroke-width": "4",
          "stroke-linecap": "round",
          "stroke-linejoin": "round",
        });

        mapOverlay.appendChild(casing);
        mapOverlay.appendChild(routeLine);

        // Intermediate intersection / waypoint dots
        route.slice(1, -1).forEach((node) => {
          const wp = createSvgElement("circle", {
            cx: node.x,
            cy: node.y,
            r: 3.5,
            fill: "#ffffff",
            stroke: "#2563eb",
            "stroke-width": "2",
          });
          wp.addEventListener("mouseenter", (e) => showTooltip(node.name, e.clientX, e.clientY));
          wp.addEventListener("mouseleave", hideTooltip);
          mapOverlay.appendChild(wp);
        });
      }

      // Start Marker (Green)
      const startNode = route[0];
      const endNode = route[route.length - 1];

      if (startNode.id === endNode.id) {
        const sameMarker = createSvgElement("circle", {
          cx: startNode.x,
          cy: startNode.y,
          r: 9,
          fill: "#16a34a",
          stroke: "#ffffff",
          "stroke-width": "3",
        });
        sameMarker.addEventListener("mouseenter", (e) =>
          showTooltip(`Start & Destination: ${startNode.name}`, e.clientX, e.clientY)
        );
        sameMarker.addEventListener("mouseleave", hideTooltip);
        mapOverlay.appendChild(sameMarker);
      } else {
        const startHalo = createSvgElement("circle", {
          cx: startNode.x,
          cy: startNode.y,
          r: 12,
          fill: "#16a34a",
          "fill-opacity": "0.25",
        });
        const startMarker = createSvgElement("circle", {
          cx: startNode.x,
          cy: startNode.y,
          r: 7.5,
          fill: "#16a34a",
          stroke: "#ffffff",
          "stroke-width": "2.5",
        });
        startMarker.addEventListener("mouseenter", (e) =>
          showTooltip(`Start: ${startNode.name}`, e.clientX, e.clientY)
        );
        startMarker.addEventListener("mouseleave", hideTooltip);

        const endHalo = createSvgElement("circle", {
          cx: endNode.x,
          cy: endNode.y,
          r: 12,
          fill: "#dc2626",
          "fill-opacity": "0.25",
        });
        const endMarker = createSvgElement("circle", {
          cx: endNode.x,
          cy: endNode.y,
          r: 7.5,
          fill: "#dc2626",
          stroke: "#ffffff",
          "stroke-width": "2.5",
        });
        endMarker.addEventListener("mouseenter", (e) =>
          showTooltip(`Destination: ${endNode.name}`, e.clientX, e.clientY)
        );
        endMarker.addEventListener("mouseleave", hideTooltip);

        mapOverlay.appendChild(startHalo);
        mapOverlay.appendChild(startMarker);
        mapOverlay.appendChild(endHalo);
        mapOverlay.appendChild(endMarker);
      }
    }
  }

  function renderSummary(data) {
    const route = data.route;
    const startNode = route[0];
    const endNode = route[route.length - 1];

    summaryAlgorithm.textContent = data.algorithm;
    summaryStart.textContent = startNode ? startNode.name : "—";
    summaryDestination.textContent = endNode ? endNode.name : "—";
    summaryDistance.textContent = `${data.total_distance} m`;
    summaryExplored.textContent = `${data.explored_count} nodes`;

    routeStepsList.innerHTML = "";
    route.forEach((node, index) => {
      const li = document.createElement("li");
      const nameSpan = document.createElement("span");
      nameSpan.className = "step-name";
      nameSpan.textContent = node.name;

      const distSpan = document.createElement("span");
      distSpan.className = "step-dist";
      if (index === 0) {
        distSpan.textContent = "Start";
      } else {
        const segment = data.segments[index - 1];
        distSpan.textContent = segment ? `+${segment.weight} m` : "";
      }

      li.appendChild(nameSpan);
      li.appendChild(distSpan);
      routeStepsList.appendChild(li);
    });

    routeSummary.classList.remove("hidden");
  }

  async function loadLocations() {
    try {
      const response = await fetch("/api/locations");
      if (!response.ok) {
        throw new Error("Failed to load campus locations.");
      }
      const data = await response.json();
      campusLocations = data.locations || [];

      campusLocations.forEach((loc) => {
        const optStart = document.createElement("option");
        optStart.value = loc.id;
        optStart.textContent = loc.name;
        startSelect.appendChild(optStart);

        const optDest = document.createElement("option");
        optDest.value = loc.id;
        optDest.textContent = loc.name;
        destinationSelect.appendChild(optDest);
      });

      renderMapOverlay();
    } catch (err) {
      showError(err.message || "Unable to load campus map data.");
    }
  }

  routeForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const startId = startSelect.value;
    const destinationId = destinationSelect.value;

    if (!startId || !destinationId) {
      showError("Please select both a starting location and a destination.");
      return;
    }

    try {
      const response = await fetch("/api/navigate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ start: startId, destination: destinationId }),
      });

      const result = await response.json();
      if (!response.ok || !result.found) {
        currentRouteData = null;
        renderMapOverlay();
        showError(result.error || "No route could be found.");
        return;
      }

      currentRouteData = result;
      renderSummary(result);
      renderMapOverlay();
    } catch (err) {
      showError("Failed to communicate with the navigation backend.");
    }
  });

  swapBtn.addEventListener("click", () => {
    const temp = startSelect.value;
    startSelect.value = destinationSelect.value;
    destinationSelect.value = temp;
  });

  togglePinsCheckbox.addEventListener("change", renderMapOverlay);

  loadLocations();
})();
