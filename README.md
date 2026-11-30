# 🎓 Smart Campus

### AI-Powered University Management System

Smart Campus is an AI-based university management system designed to improve campus operations through intelligent decision-making, search algorithms, and optimization techniques.

The project applies fundamental Artificial Intelligence concepts inspired by **CS 188 – Introduction to Artificial Intelligence**, using Python and traditional AI algorithms to solve practical university management problems.

Rather than relying on complex Machine Learning or Deep Learning models, Smart Campus focuses on implementing understandable, classical AI techniques and demonstrating how they can be applied to real-world scenarios.

---

## 🎯 Project Objectives

- Apply fundamental AI concepts to practical problems.
- Demonstrate how search algorithms can solve navigation problems.
- Use Constraint Satisfaction Problems (CSP) to manage classroom scheduling.
- Apply optimization techniques to improve campus resource utilization.
- Build an interactive system that visualizes AI-based decisions.

---

## 🚀 Main Features

The project consists of five main modules:

### 1. 🗺️ Campus Navigation System

Helps students and visitors find optimal routes between different campus locations.

**AI Concepts & Algorithms:**

- Graph Representation
- Breadth-First Search (BFS)
- Uniform Cost Search (UCS)
- A\* Search Algorithm

**Goal:** Find suitable paths between buildings while considering distance and travel costs.

### 2. 🏫 Classroom Scheduling System

Automatically assigns lectures to available classrooms while satisfying scheduling constraints.

**AI Concepts & Algorithms:**

- Constraint Satisfaction Problems (CSP)
- Backtracking Search
- Constraint Checking

**Goal:** Prevent scheduling conflicts and make efficient use of available classrooms.

### 3. 🚗 Smart Parking System

Helps drivers find suitable available parking spaces within the campus.

**AI Concepts & Algorithms:**

- Greedy Algorithm
- Basic Optimization

**Goal:** Assign available parking spaces based on predefined selection criteria.

### 4. 👥 Crowd Analysis System

Analyzes campus occupancy patterns and provides basic predictions about crowded areas.

**AI Concepts:**

- Probability
- Basic Statistical Analysis
- Simple Prediction Techniques

**Goal:** Identify potentially crowded locations and help users make better decisions about when and where to move.

### 5. ⚡ Energy Management System

Uses predefined rules and optimization strategies to improve energy consumption across campus facilities.

**AI Concepts:**

- Rule-Based Systems
- Basic Optimization

**Goal:** Reduce unnecessary energy consumption while maintaining suitable operating conditions.

---

## 🧠 AI Concepts Covered

This project demonstrates several fundamental Artificial Intelligence topics:

| AI Topic                | Application          |
| ----------------------- | -------------------- |
| Uninformed Search       | Campus Navigation    |
| Informed Search         | A\* Navigation       |
| Cost-Based Search       | Uniform Cost Search  |
| Constraint Satisfaction | Classroom Scheduling |
| Backtracking            | Scheduling Solutions |
| Greedy Search           | Smart Parking        |
| Probability             | Crowd Analysis       |
| Rule-Based Reasoning    | Energy Management    |
| Optimization            | Resource Management  |

---

## 🛠️ Technology Stack

- **Programming Language:** Python
- **AI Techniques:** Classical AI Algorithms
- **Data Structures:** Graphs, Lists, Dictionaries, Queues
- **Visualization:** Interactive Visual Simulation
- **Version Control:** Git & GitHub

The implementation aims to prioritize fundamental Python concepts and clear algorithmic implementations.

---

## 📁 Project Structure

```text
smart-campus-ai/
│
├── README.md
├── requirements.txt
├── main.py
│
├── docs/
│   └── project-documentation.md
│
├── data/
│   ├── campus_map.json
│   ├── classrooms.json
│   └── parking.json
│
├── modules/
│   ├── navigation/
│   │   ├── bfs.py
│   │   ├── ucs.py
│   │   └── astar.py
│   │
│   ├── scheduling/
│   │   └── backtracking.py
│   │
│   ├── parking/
│   │   └── greedy.py
│   │
│   ├── crowd_analysis/
│   │   └── analysis.py
│   │
│   └── energy_management/
│       └── optimization.py
│
├── frontend/
│   └── ...
│
└── tests/
    └── ...
```

*Note: The structure represents the intended organization of the project and may evolve during development.*

---

## ⚙️ Getting Started

### Prerequisites

- Python 3.10 or later
- Git

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/YoussefAyman73/smart-campus-ai.git
```

**2. Navigate to the project directory**

```bash
cd smart-campus-ai
```

**3. Create a virtual environment**

```bash
python -m venv venv
```

**4. Activate the environment**

Windows:

```bash
venv\Scripts\activate
```

**5. Install dependencies**

```bash
pip install -r requirements.txt
```

**6. Run the application**
 
```bash 
python main.py 
``` 
 
---

## 📚 Learning Resources

The project is inspired by fundamental AI concepts covered in:

- [CS 188 – Introduction to Artificial Intelligence](https://inst.eecs.berkeley.edu/~cs188/)
- [Berkeley AI Materials](https://ai.berkeley.edu/)

---

## 🎓 Academic Context

This project is developed as part of the **Artificial Intelligence course** for Computer Science students.

Its primary purpose is educational: understanding, implementing, and demonstrating classical AI algorithms through a practical university campus scenario.

---

## 📌 Project Status

**Status:** In Development 🚧

Features and modules will be implemented incrementally, tested independently, and integrated into the final application.

---

## 👨‍💻 Contributors

Developed as an academic project by Computer Science students.

---

*Smart Campus – Making University Life Smarter Through Artificial Intelligence.*
