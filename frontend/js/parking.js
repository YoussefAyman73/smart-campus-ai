/**
 * Smart Campus AI - Smart Parking Module Frontend
 * Connects to /api/parking/lots, /api/parking/find, /api/parking/toggle, and /api/parking/reset.
 */
(function () {
  "use strict";

  const SPOT_TYPE_LABELS = {
    standard: "Standard",
    ev: "EV",
    accessible: "Accessible",
    faculty: "Faculty",
  };

  const form = document.getElementById("parking-form");
  const destinationSelect = document.getElementById("parking-destination-select");
  const spotTypeSelect = document.getElementById("parking-spot-type-select");
  const preferenceSelect = document.getElementById("parking-preference-select");
  const autoReserveCheckbox = document.getElementById("parking-auto-reserve");
  const resetBtn = document.getElementById("parking-reset-btn");

  const errorBanner = document.getElementById("parking-error");
  const recommendationCard = document.getElementById("parking-recommendation");
  const algorithmBadge = document.getElementById("parking-algorithm");
  const recLotEl = document.getElementById("parking-rec-lot");
  const recZoneEl = document.getElementById("parking-rec-zone");
  const assignedSpotEl = document.getElementById("parking-assigned-spot");
  const recDistanceEl = document.getElementById("parking-rec-distance");
  const recAvailableEl = document.getElementById("parking-rec-available");
  const recScoreEl = document.getElementById("parking-rec-score");
  const recMetaEl = document.getElementById("parking-rec-meta");
  const scoreBreakdownEl = document.getElementById("parking-score-breakdown");
  const reserveBtn = document.getElementById("parking-reserve-btn");
  const reservedStatusEl = document.getElementById("parking-reserved-status");
  const alternativesList = document.getElementById("parking-alternatives-list");

  const lotsGrid = document.getElementById("parking-lots-grid");
  const summaryTotalsEl = document.getElementById("parking-summary-totals");

  let currentLots = [];
  let lastRecommendation = null;

  function showError(message) {
    errorBanner.textContent = message;
    errorBanner.classList.remove("hidden");
    recommendationCard.classList.add("hidden");
  }

  function clearError() {
    errorBanner.textContent = "";
    errorBanner.classList.add("hidden");
  }

  function getOccupancyStatus(lot) {
    if (lot.available_spots === 0) {
      return { key: "full", label: "Full" };
    }
    if (lot.occupancy_rate >= 0.75) {
      return { key: "busy", label: "Busy" };
    }
    return { key: "open", label: "Open" };
  }

  function renderLotsGrid() {
    lotsGrid.innerHTML = "";

    const totalSpots = currentLots.reduce((acc, lot) => acc + lot.total_spots, 0);
    const totalAvailable = currentLots.reduce((acc, lot) => acc + lot.available_spots, 0);
    summaryTotalsEl.textContent = `${totalAvailable} of ${totalSpots} spots available across ${currentLots.length} lots`;

    const recommendedId =
      lastRecommendation && lastRecommendation.found && lastRecommendation.recommended_lot
        ? lastRecommendation.recommended_lot.id
        : null;

    currentLots.forEach((lot) => {
      const status = getOccupancyStatus(lot);
      const pct = lot.total_spots > 0 ? Math.round(lot.occupancy_rate * 100) : 100;
      const isRecommended = lot.id === recommendedId;

      const card = document.createElement("article");
      card.className = `lot-card${isRecommended ? " lot-card-recommended" : ""}`;

      // Header row
      const header = document.createElement("div");
      header.className = "lot-card-header";

      const titleWrap = document.createElement("div");
      const title = document.createElement("h4");
      title.className = "lot-card-title";
      title.textContent = lot.name;

      const subtitle = document.createElement("p");
      subtitle.className = "lot-card-subtitle";
      subtitle.textContent = `${lot.zone} · $${lot.hourly_rate.toFixed(2)}/hr · ${
        lot.covered ? "Covered" : "Surface"
      }`;
      titleWrap.appendChild(title);
      titleWrap.appendChild(subtitle);

      const statusBadge = document.createElement("span");
      statusBadge.className = `lot-status-pill lot-status-${status.key}`;
      statusBadge.textContent = isRecommended ? `Best Match · ${status.label}` : status.label;

      header.appendChild(titleWrap);
      header.appendChild(statusBadge);
      card.appendChild(header);

      // Occupancy bar
      const occRow = document.createElement("div");
      occRow.className = "lot-occupancy-row";
      const occLabel = document.createElement("span");
      occLabel.textContent = `${lot.available_spots} / ${lot.total_spots} spots free`;
      const occPct = document.createElement("span");
      occPct.textContent = `${pct}% occupied`;
      occRow.appendChild(occLabel);
      occRow.appendChild(occPct);

      const barTrack = document.createElement("div");
      barTrack.className = "occupancy-track";
      const barFill = document.createElement("div");
      barFill.className = `occupancy-fill occupancy-${status.key}`;
      barFill.style.width = `${pct}%`;
      barTrack.appendChild(barFill);

      card.appendChild(occRow);
      card.appendChild(barTrack);

      // Spot type pills
      const typesRow = document.createElement("div");
      typesRow.className = "spot-types-row";
      Object.entries(SPOT_TYPE_LABELS).forEach(([key, label]) => {
        const counts = (lot.spot_types && lot.spot_types[key]) || { total: 0, available: 0 };
        const pill = document.createElement("span");
        pill.className = `spot-type-pill${counts.available === 0 ? " spot-type-empty" : ""}`;
        pill.textContent = `${label}: ${counts.available}/${counts.total}`;
        typesRow.appendChild(pill);
      });
      card.appendChild(typesRow);

      // Simulation demo controls
      const actions = document.createElement("div");
      actions.className = "lot-card-actions";

      const occupyBtn = document.createElement("button");
      occupyBtn.type = "button";
      occupyBtn.className = "btn-secondary btn-compact";
      occupyBtn.textContent = "+ Occupy 1";
      occupyBtn.disabled = lot.available_spots === 0;
      occupyBtn.addEventListener("click", () => simulateLotChange(lot.id, "occupy"));

      const releaseBtn = document.createElement("button");
      releaseBtn.type = "button";
      releaseBtn.className = "btn-secondary btn-compact";
      releaseBtn.textContent = "- Release 1";
      releaseBtn.disabled = lot.occupied_spots === 0;
      releaseBtn.addEventListener("click", () => simulateLotChange(lot.id, "release"));

      const fillBtn = document.createElement("button");
      fillBtn.type = "button";
      fillBtn.className = "btn-secondary btn-compact";
      fillBtn.textContent = lot.available_spots === 0 ? "Clear Lot" : "Fill Lot";
      fillBtn.addEventListener("click", () =>
        simulateLotChange(lot.id, lot.available_spots === 0 ? "clear" : "fill")
      );

      actions.appendChild(occupyBtn);
      actions.appendChild(releaseBtn);
      actions.appendChild(fillBtn);
      card.appendChild(actions);

      lotsGrid.appendChild(card);
    });
  }

  function renderRecommendation(data) {
    const lot = data.recommended_lot;
    const spot = data.assigned_spot;
    const breakdown = data.score_breakdown;

    algorithmBadge.textContent = data.algorithm;
    recLotEl.textContent = lot.name;
    recZoneEl.textContent = `${lot.zone} · Nearest to ${lot.nearest_building_name || data.destination_name}`;
    assignedSpotEl.textContent = spot.id;

    recDistanceEl.textContent = `${lot.walking_distance} m`;
    recAvailableEl.textContent = `${data.available_spots} matching (${lot.available_spots} total)`;
    recScoreEl.textContent = `${data.score} / 100 (cost ${data.cost})`;

    const spotLabel = SPOT_TYPE_LABELS[spot.type] || spot.type;
    recMetaEl.textContent = `${spotLabel} · $${lot.hourly_rate.toFixed(2)}/hr`;

    if (breakdown && breakdown.weights) {
      const distPct = Math.round(breakdown.weights.distance * 100);
      const occPct = Math.round(breakdown.weights.occupancy * 100);
      scoreBreakdownEl.textContent = `Greedy weights: ${distPct}% walking distance (${breakdown.walking_distance_m} m) + ${occPct}% occupancy (${Math.round(
        breakdown.occupancy_rate * 100
      )}%).`;
    } else {
      scoreBreakdownEl.textContent = "";
    }

    if (data.reserved) {
      reserveBtn.classList.add("hidden");
      reservedStatusEl.classList.remove("hidden");
    } else {
      reserveBtn.classList.remove("hidden");
      reserveBtn.disabled = false;
      reservedStatusEl.classList.add("hidden");
    }

    alternativesList.innerHTML = "";
    if (!data.ranked_alternatives || data.ranked_alternatives.length === 0) {
      const emptyLi = document.createElement("li");
      emptyLi.className = "alt-empty";
      emptyLi.textContent = "No other eligible lots match the current filter.";
      alternativesList.appendChild(emptyLi);
    } else {
      data.ranked_alternatives.forEach((alt) => {
        const li = document.createElement("li");
        li.className = "alt-item";

        const topRow = document.createElement("div");
        topRow.className = "alt-top-row";
        const nameSpan = document.createElement("span");
        nameSpan.className = "alt-name";
        nameSpan.textContent = `#${alt.rank} ${alt.name}`;
        const scoreSpan = document.createElement("span");
        scoreSpan.className = "alt-score";
        scoreSpan.textContent = `Score ${alt.score}`;
        topRow.appendChild(nameSpan);
        topRow.appendChild(scoreSpan);

        const metaRow = document.createElement("div");
        metaRow.className = "alt-meta";
        metaRow.textContent = `${alt.walking_distance} m walk · ${alt.matching_available_spots} matching free · Spot ${alt.candidate_spot_id}`;

        li.appendChild(topRow);
        li.appendChild(metaRow);
        alternativesList.appendChild(li);
      });
    }

    recommendationCard.classList.remove("hidden");
  }

  async function refreshLots() {
    const response = await fetch("/api/parking/lots");
    if (!response.ok) {
      throw new Error("Failed to load parking lot status.");
    }
    const data = await response.json();
    currentLots = data.lots || [];
    renderLotsGrid();
    return data;
  }

  async function runParkingSearch(options = {}) {
    clearError();
    const destinationId = destinationSelect.value;
    if (!destinationId) {
      if (!options.silentIfEmpty) {
        showError("Please select a target campus building.");
      }
      return;
    }

    const reserve =
      typeof options.reserve === "boolean" ? options.reserve : autoReserveCheckbox.checked;

    try {
      const response = await fetch("/api/parking/find", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          destination: destinationId,
          spot_type: spotTypeSelect.value,
          preference: preferenceSelect.value,
          reserve,
        }),
      });

      const result = await response.json();
      if (!response.ok || !result.found) {
        lastRecommendation = null;
        renderLotsGrid();
        showError(result.error || "No suitable parking lot could be found.");
        return;
      }

      lastRecommendation = result;
      renderRecommendation(result);
      await refreshLots();
    } catch (err) {
      showError("Failed to communicate with the Smart Parking backend.");
    }
  }

  async function simulateLotChange(lotId, action) {
    clearError();
    try {
      const response = await fetch("/api/parking/toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lot_id: lotId,
          action,
          spot_type: spotTypeSelect.value || "any",
        }),
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        if (data.lots) {
          currentLots = data.lots;
          renderLotsGrid();
        }
        showError(data.error || "Unable to update lot occupancy.");
        return;
      }

      currentLots = data.lots || currentLots;
      if (destinationSelect.value) {
        await runParkingSearch({ reserve: false, silentIfEmpty: true });
      } else {
        renderLotsGrid();
      }
    } catch (err) {
      showError("Failed to update simulated lot occupancy.");
    }
  }

  reserveBtn.addEventListener("click", async () => {
    if (!lastRecommendation || !lastRecommendation.assigned_spot) return;
    const spot = lastRecommendation.assigned_spot;
    clearError();
    try {
      const response = await fetch("/api/parking/toggle", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          lot_id: spot.lot_id,
          action: "reserve",
          spot_id: spot.id,
        }),
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        showError(data.error || "Unable to reserve the assigned spot.");
        return;
      }

      currentLots = data.lots || currentLots;
      lastRecommendation.reserved = true;
      lastRecommendation.assigned_spot.reserved = true;
      lastRecommendation.available_spots = Math.max(0, lastRecommendation.available_spots - 1);
      if (lastRecommendation.recommended_lot) {
        lastRecommendation.recommended_lot.available_spots = Math.max(
          0,
          lastRecommendation.recommended_lot.available_spots - 1
        );
      }
      renderRecommendation(lastRecommendation);
      renderLotsGrid();
    } catch (err) {
      showError("Failed to reserve the assigned parking spot.");
    }
  });

  resetBtn.addEventListener("click", async () => {
    clearError();
    try {
      const response = await fetch("/api/parking/reset", { method: "POST" });
      if (!response.ok) {
        throw new Error("Failed to reset parking lots.");
      }
      const data = await response.json();
      currentLots = data.lots || [];
      if (destinationSelect.value) {
        await runParkingSearch({ reserve: false, silentIfEmpty: true });
      } else {
        lastRecommendation = null;
        recommendationCard.classList.add("hidden");
        renderLotsGrid();
      }
    } catch (err) {
      showError(err.message || "Unable to reset parking lots.");
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runParkingSearch();
  });

  async function initParking() {
    try {
      const data = await refreshLots();
      const destinations = data.destinations || [];
      destinations.forEach((dest) => {
        const opt = document.createElement("option");
        opt.value = dest.id;
        opt.textContent = dest.name;
        destinationSelect.appendChild(opt);
      });
    } catch (err) {
      showError(err.message || "Unable to initialize Smart Parking data.");
    }
  }

  initParking();
})();
