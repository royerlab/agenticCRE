#!/usr/bin/env python3
"""
Create Task-to-Celltype Mapping

Maps Decima's 304 task indices to (celltype_name, timepoint) pairs.
This mapping enables similarity-weighted loss to find similar celltypes.

Input:
    data/decima_all_tasks.csv - Decima task metadata

Output:
    data/task_to_celltype_mapping.json - JSON mapping
    data/celltype_to_task_mapping.json - Reverse mapping (for lookups)
"""

import json
import sys
from pathlib import Path

import pandas as pd

print("=" * 70)
print("TASK-TO-CELLTYPE MAPPING CREATION")
print("=" * 70)
print()

# ==============================================================================
# Configuration
# ==============================================================================

project_root = Path(__file__).resolve().parent.parent
DATA_DIR = project_root / "data"

DECIMA_TASKS_PATH = DATA_DIR / "decima_all_tasks.csv"
TASK_TO_CELLTYPE_PATH = DATA_DIR / "task_to_celltype_mapping.json"
CELLTYPE_TO_TASK_PATH = DATA_DIR / "celltype_to_task_mapping.json"

print(f"Input: {DECIMA_TASKS_PATH}")
print(f"Output: {TASK_TO_CELLTYPE_PATH}")
print(f"Output: {CELLTYPE_TO_TASK_PATH}")
print()

# ==============================================================================
# Step 1: Load Decima Tasks
# ==============================================================================

print("Step 1: Loading Decima task metadata...")
print("-" * 70)

try:
    decima_tasks = pd.read_csv(DECIMA_TASKS_PATH)
    print(f"✓ Loaded {len(decima_tasks)} Decima tasks")
    print()

    # Show structure
    print("Columns:")
    for col in decima_tasks.columns:
        print(f"  - {col}")
    print()

    # Show sample
    print("Sample tasks:")
    print(decima_tasks[['index', 'timepoint', 'zebrafish_anatomy_ontology_class_fine', 'n_cells']].head(10))
    print()

except Exception as e:
    print(f"✗ Failed to load Decima tasks: {e}")
    sys.exit(1)

# ==============================================================================
# Step 2: Create Task-to-Celltype Mapping
# ==============================================================================

print("Step 2: Creating task-to-celltype mapping...")
print("-" * 70)

# Forward mapping: task_idx → (celltype, timepoint)
task_to_celltype = {}

for _, row in decima_tasks.iterrows():
    task_idx = int(row['index'])
    celltype_name = row['zebrafish_anatomy_ontology_class_fine']
    timepoint = row['timepoint']
    n_cells = int(row['n_cells'])

    task_to_celltype[task_idx] = {
        "celltype": celltype_name,
        "timepoint": timepoint,
        "celltype_timepoint": f"{celltype_name}_{timepoint}",
        "n_cells": n_cells
    }

print(f"✓ Created mapping for {len(task_to_celltype)} tasks")
print()

# Show examples
print("Example mappings:")
for task_idx in [0, 72, 60, 61]:
    if task_idx in task_to_celltype:
        info = task_to_celltype[task_idx]
        print(f"  Task {task_idx}: {info['celltype']} at {info['timepoint']} ({info['n_cells']} cells)")
print()

# ==============================================================================
# Step 3: Create Reverse Mapping
# ==============================================================================

print("Step 3: Creating reverse mapping (celltype → tasks)...")
print("-" * 70)

# Reverse mapping: celltype_timepoint → list of task indices
celltype_to_task = {}

for task_idx, info in task_to_celltype.items():
    celltype_timepoint = info['celltype_timepoint']

    if celltype_timepoint not in celltype_to_task:
        celltype_to_task[celltype_timepoint] = []

    celltype_to_task[celltype_timepoint].append(task_idx)

# Also create by celltype only (all timepoints)
celltype_only_to_task = {}

for task_idx, info in task_to_celltype.items():
    celltype = info['celltype']

    if celltype not in celltype_only_to_task:
        celltype_only_to_task[celltype] = []

    celltype_only_to_task[celltype].append(task_idx)

print(f"✓ Created reverse mapping:")
print(f"  Unique celltype+timepoint combinations: {len(celltype_to_task)}")
print(f"  Unique celltypes (across all timepoints): {len(celltype_only_to_task)}")
print()

# Show examples
print("Example reverse mappings:")
if "myotome_16hpf" in celltype_to_task:
    tasks = celltype_to_task["myotome_16hpf"]
    print(f"  myotome_16hpf → tasks: {tasks}")

if "myotome" in celltype_only_to_task:
    tasks = celltype_only_to_task["myotome"]
    print(f"  myotome (all timepoints) → tasks: {tasks}")

print()

# ==============================================================================
# Step 4: Compute Statistics
# ==============================================================================

print("Step 4: Computing statistics...")
print("-" * 70)

# Timepoint distribution
timepoint_counts = decima_tasks['timepoint'].value_counts().sort_index()
print("Tasks per timepoint:")
for tp, count in timepoint_counts.items():
    print(f"  {tp}: {count} tasks")
print()

# Top celltypes by number of tasks
celltype_counts = pd.Series({
    ct: len(tasks) for ct, tasks in celltype_only_to_task.items()
}).sort_values(ascending=False)

print(f"Top 10 celltypes by task count:")
for ct, count in celltype_counts.head(10).items():
    print(f"  {ct}: {count} tasks (across timepoints)")
print()

# Cells per celltype
if 'n_cells' in decima_tasks.columns:
    print("Cell count distribution:")
    print(f"  Total cells: {decima_tasks['n_cells'].sum():,}")
    print(f"  Mean cells/task: {decima_tasks['n_cells'].mean():.1f}")
    print(f"  Median cells/task: {decima_tasks['n_cells'].median():.1f}")
    print(f"  Min cells/task: {decima_tasks['n_cells'].min()}")
    print(f"  Max cells/task: {decima_tasks['n_cells'].max()}")
    print()

# ==============================================================================
# Step 5: Save Mappings
# ==============================================================================

print("Step 5: Saving mappings...")
print("-" * 70)

# Save forward mapping
with open(TASK_TO_CELLTYPE_PATH, 'w') as f:
    json.dump(task_to_celltype, f, indent=2)
print(f"✓ Saved task→celltype mapping: {TASK_TO_CELLTYPE_PATH}")

# Save reverse mapping
reverse_mapping = {
    "celltype_timepoint_to_task": celltype_to_task,
    "celltype_to_task_all_timepoints": celltype_only_to_task
}

with open(CELLTYPE_TO_TASK_PATH, 'w') as f:
    json.dump(reverse_mapping, f, indent=2)
print(f"✓ Saved celltype→task mapping: {CELLTYPE_TO_TASK_PATH}")
print()

# ==============================================================================
# Step 6: Validation Examples
# ==============================================================================

print("Step 6: Validation examples...")
print("-" * 70)

print("Example queries you can now do:")
print()

print("1. Given task index, find celltype:")
print("   task_idx = 72")
if 72 in task_to_celltype:
    info = task_to_celltype[72]
    print(f"   → celltype: {info['celltype']}")
    print(f"   → timepoint: {info['timepoint']}")
    print(f"   → full name: {info['celltype_timepoint']}")
print()

print("2. Given celltype, find all task indices:")
print("   celltype = 'myotome'")
if 'myotome' in celltype_only_to_task:
    tasks = celltype_only_to_task['myotome']
    print(f"   → tasks: {tasks}")
    print(f"   → count: {len(tasks)}")
print()

print("3. Given celltype+timepoint, find specific task:")
print("   celltype_timepoint = 'myotome_16hpf'")
if 'myotome_16hpf' in celltype_to_task:
    tasks = celltype_to_task['myotome_16hpf']
    print(f"   → tasks: {tasks}")
print()

# ==============================================================================
# Step 7: Save Metadata
# ==============================================================================

print("Step 7: Saving metadata...")
print("-" * 70)

metadata = {
    "n_tasks": len(task_to_celltype),
    "n_unique_celltype_timepoint": len(celltype_to_task),
    "n_unique_celltypes": len(celltype_only_to_task),
    "timepoints": list(timepoint_counts.index),
    "tasks_per_timepoint": {tp: int(count) for tp, count in timepoint_counts.items()},
    "top_celltypes": {ct: int(count) for ct, count in celltype_counts.head(20).items()},
    "source_file": str(DECIMA_TASKS_PATH),
    "output_files": {
        "task_to_celltype": str(TASK_TO_CELLTYPE_PATH),
        "celltype_to_task": str(CELLTYPE_TO_TASK_PATH)
    }
}

metadata_path = DATA_DIR / "task_celltype_mapping_metadata.json"
with open(metadata_path, 'w') as f:
    json.dump(metadata, f, indent=2)

print(f"✓ Saved metadata: {metadata_path}")
print()

# ==============================================================================
# Summary
# ==============================================================================

print("=" * 70)
print("TASK-CELLTYPE MAPPING COMPLETE")
print("=" * 70)
print()
print("Generated files:")
print(f"  1. {TASK_TO_CELLTYPE_PATH}")
print(f"     → Forward mapping: task_idx → celltype info")
print(f"  2. {CELLTYPE_TO_TASK_PATH}")
print(f"     → Reverse mapping: celltype → task indices")
print(f"  3. {metadata_path}")
print(f"     → Statistics and metadata")
print()
print("Usage in similarity-weighted loss:")
print("  1. Get target celltype from task index")
print("  2. Look up similar celltypes in similarity matrix")
print("  3. Find their task indices")
print("  4. Weight off-target penalties by similarity")
print()
print("Ready for Phase 3! 🚀")
