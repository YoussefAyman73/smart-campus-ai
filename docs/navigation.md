# Campus Navigation Module Documentation

## 1. Overview

The **Campus Navigation** module finds the optimal walking route between two locations on the university campus using the **A\* (A-Star) Search Algorithm** over a weighted graph of campus roads, intersections, gates, and building entrances.

It is designed as an independent, reusable Python package (`modules/navigation/`) connected to the shared **Smart Campus AI** web application (`main.py` and `frontend/`).

---

## 2. Campus Graph Representation

The campus road network is stored separately from the algorithm in `data/campus_map.json` and loaded into `CampusGraph` (`modules/navigation/graph.py`) using an **adjacency-list representation**:

- **Nodes (`nodes`)**: Each node has an `id`, human-readable `name`, `type` (`"building"` or `"intersection"`), `category`, and `(x, y)` pixel coordinates matching the `1024 × 710` campus map image (`frontend/assets/campus_map.jpg`).
- **Edges (`edges`)**: Each edge connects two adjacent nodes along an actual road or pedestrian path, with a non-negative `weight` in **meters** (`1 pixel ≈ 1.43 meters`, derived from the map's scale bar).
- **Adjacency List (`graph.adjacency`)**: Maps each `node_id` to a list of `(neighbor_id, weight)` tuples.

---

## 3. How A* Search Works

A\* (`modules/navigation/astar.py`) finds the minimum-cost path by prioritizing nodes using:

$$f(n) = g(n) + h(n)$$

Where:
- **$g(n)$**: The actual accumulated path distance (in meters) from the starting node to node $n$.
- **$h(n)$**: The **Euclidean-distance heuristic**, estimating the straight-line remaining distance from node $n$ to the goal node:
  $$h(n) = \sqrt{(x_n - x_{\text{goal}})^2 + (y_n - y_{\text{goal}})^2} \times \text{meters\_per\_pixel}$$
- **$f(n)$**: The estimated total cost of the cheapest path passing through node $n$.

### Why the Heuristic Is Admissible
Every edge weight in `data/campus_map.json` is greater than or equal to the scaled straight-line Euclidean distance between its two endpoints. By the triangle inequality, $h(n)$ never overestimates the true remaining road distance to the destination, which guarantees that A\* returns an optimal route.

---

## 4. Running the Application & Tests

### Prerequisites
- Python 3.10 or later (no external pip packages required for Navigation).

### Install Dependencies (optional virtual environment)
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### Run Unit Tests
```bash
python -m unittest discover -s tests -v
```

### Run the Web Application
```bash
python main.py
```
Then open `http://127.0.0.1:8000` in your browser.

---

## 5. Backend Integration Guide

Other backend modules (such as `main.py` or future services) can call Navigation directly without depending on any frontend code:

```python
from modules.navigation import find_route

result = find_route("science_center", "lowell_house")
```

### Entry Point
- **Function**: `modules.navigation.find_route(start_id: str, destination_id: str, map_path: str | Path | None = None) -> dict`
- **Inputs**:
  - `start_id`: Node ID of the starting location (e.g., `"science_center"`).
  - `destination_id`: Node ID of the destination (e.g., `"lowell_house"`).
- **Return Value** (JSON-serializable dictionary):
  ```json
  {
    "found": true,
    "algorithm": "A*",
    "start_id": "science_center",
    "destination_id": "lowell_house",
    "path": ["science_center", "ix_yard_west_gate", "..."],
    "route": [{"id": "science_center", "name": "Science Center (The Plaza)", "x": 332.0, "y": 230.0, "type": "building", "category": "Academic"}],
    "segments": [{"from": "science_center", "to": "ix_yard_west_gate", "weight": 34.0}],
    "total_distance": 661.0,
    "distance_unit": "meters",
    "explored_nodes": ["science_center", "..."],
    "explored_count": 21,
    "error": null
  }
  ```
  If the start/destination ID is invalid or no path exists, `"found"` is `false` and `"error"` contains a descriptive message.

---

## 6. Frontend Communication & Adding Other Modules

### Frontend–Backend API
- `GET /api/locations`: Returns selectable campus buildings and node coordinates.
- `POST /api/navigate` (JSON body `{"start": "...", "destination": "..."}`): Runs `find_route` and returns the A\* route result.

### Adding Classroom Scheduling & Smart Parking
1. **Backend (`main.py`)**: Import your module (e.g., `modules/scheduling/` or `modules/parking/`) and add API endpoints inside `SmartCampusRequestHandler.do_GET` / `do_POST`.
2. **Frontend (`frontend/index.html`)**: Replace the placeholder content inside `<section id="module-scheduling">` or `<section id="module-parking">` with your module's UI.
3. **Frontend Scripts (`frontend/js/`)**: Add `scheduling.js` or `parking.js` and include it in `index.html`. Module tab switching is already handled by `frontend/js/app.js`.
