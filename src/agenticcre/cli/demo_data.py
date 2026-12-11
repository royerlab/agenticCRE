"""
Demo data loading module for AgenticCRE demo mode.

Loads pre-computed optimization results from session directories:
- optimization_history.csv: ISM trajectory data
- session_*/metadata.json: Session metadata (goal, session_id)
- session_*/tool_calls.jsonl: Structured tool calls with reasoning
- chain_of_thought_*.log: Human-readable log
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from agenticcre.data import paths


@dataclass
class ReasoningInfo:
    """Structured reasoning information from a tool call."""
    step_number: int
    task_category: str
    specific_goal: str
    chosen_tool: str
    tool_rationale: str
    alternatives_considered: List[Dict[str, str]]
    confidence: str
    success_criteria: str
    fallback_plan: str
    is_deviation: bool
    outcome: Optional[str] = None
    outcome_details: Optional[str] = None


@dataclass
class ToolCallInfo:
    """Structured information about a tool call."""
    timestamp: datetime
    tool_name: str
    tool_input: Dict[str, Any]
    tool_output: Dict[str, Any]
    success: bool
    duration_ms: float
    reasoning: Optional[ReasoningInfo] = None


@dataclass
class PrerunData:
    """Container for all pre-run demo data."""
    # Core data
    optimization_history: pd.DataFrame
    tool_calls: List[ToolCallInfo]
    session_metadata: Dict[str, Any]
    chain_of_thought_log: List[str]

    # Extracted info
    target_celltype: str = ""
    timepoint: str = ""
    goal: str = ""
    session_id: str = ""

    # Final results
    final_sequence: str = ""
    final_specificity: float = 0.0
    total_rounds: int = 0


class DemoDataValidationError(Exception):
    """Raised when demo data validation fails."""
    pass


def parse_reasoning_info(reasoning_dict: Dict[str, Any]) -> ReasoningInfo:
    """Parse reasoning dictionary into ReasoningInfo dataclass."""
    alternatives = reasoning_dict.get('alternatives_considered', [])
    if isinstance(alternatives, list):
        # Convert to list of dicts if it's a list of tool names
        alternatives = [
            {'tool_name': alt, 'reason_not_chosen': ''}
            if isinstance(alt, str) else alt
            for alt in alternatives
        ]

    return ReasoningInfo(
        step_number=reasoning_dict.get('step_number', 0),
        task_category=reasoning_dict.get('task_category', ''),
        specific_goal=reasoning_dict.get('specific_goal', ''),
        chosen_tool=reasoning_dict.get('chosen_tool', ''),
        tool_rationale=reasoning_dict.get('tool_rationale', ''),
        alternatives_considered=alternatives,
        confidence=reasoning_dict.get('confidence', 'MEDIUM'),
        success_criteria=reasoning_dict.get('success_criteria', ''),
        fallback_plan=reasoning_dict.get('fallback_plan', ''),
        is_deviation=reasoning_dict.get('is_deviation', False),
        outcome=reasoning_dict.get('outcome'),
        outcome_details=reasoning_dict.get('outcome_details'),
    )


def parse_tool_calls_jsonl(jsonl_path: Path) -> List[ToolCallInfo]:
    """
    Parse tool_calls.jsonl into list of ToolCallInfo objects.

    Format per line:
    {"timestamp": "...", "tool_name": "...", "tool_input": {...},
     "tool_output": {...}, "success": true, "duration_ms": ...,
     "reasoning": {...}}
    """
    tool_calls = []

    if not jsonl_path.exists():
        return tool_calls

    with open(jsonl_path, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue

            try:
                data = json.loads(line)

                # Parse timestamp
                timestamp_str = data.get('timestamp', '')
                try:
                    timestamp = datetime.fromisoformat(timestamp_str)
                except (ValueError, TypeError):
                    timestamp = datetime.now()

                # Parse reasoning if present
                reasoning = None
                if 'reasoning' in data and data['reasoning']:
                    reasoning = parse_reasoning_info(data['reasoning'])

                tool_call = ToolCallInfo(
                    timestamp=timestamp,
                    tool_name=data.get('tool_name', ''),
                    tool_input=data.get('tool_input', {}),
                    tool_output=data.get('tool_output', {}),
                    success=data.get('success', True),
                    duration_ms=data.get('duration_ms', 0.0),
                    reasoning=reasoning,
                )
                tool_calls.append(tool_call)

            except json.JSONDecodeError as e:
                print(f"Warning: Failed to parse line {line_num} in {jsonl_path}: {e}")
                continue

    return tool_calls


def find_latest_session(data_dir: Path) -> Optional[Path]:
    """
    Find most recent session_* directory in the data directory.

    Session directories are named like: session_20260211_130909_a4633459
    (format: session_YYYYMMDD_HHMMSS_<short_id>)
    """
    session_dirs = list(data_dir.glob("session_*"))

    if not session_dirs:
        return None

    # Sort by name (which includes timestamp) in descending order
    session_dirs.sort(key=lambda x: x.name, reverse=True)

    return session_dirs[0]


def load_optimization_history(csv_path: Path) -> pd.DataFrame:
    """
    Load and validate optimization_history.csv.

    Required columns:
    - round: Optimization round number
    - position: Position being mutated
    - base: New base at position
    - loss: Loss value
    - specificity: Specificity score
    - target_mean: Mean activity in target cells
    - background_mean: Mean activity in background cells
    - sequence: Current sequence
    - time_elapsed: Time elapsed in seconds
    - converged: Whether optimization has converged
    """
    if not csv_path.exists():
        raise DemoDataValidationError(f"Optimization history not found: {csv_path}")

    df = pd.read_csv(csv_path)

    required_columns = [
        'round', 'position', 'base', 'loss', 'specificity',
        'target_mean', 'background_mean', 'sequence'
    ]

    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise DemoDataValidationError(
            f"Missing required columns in optimization history: {missing}"
        )

    return df


def load_session_metadata(metadata_path: Path) -> Dict[str, Any]:
    """Load session metadata from metadata.json."""
    if not metadata_path.exists():
        return {}

    with open(metadata_path, 'r') as f:
        return json.load(f)


def load_chain_of_thought_log(log_path: Path) -> List[str]:
    """Load chain-of-thought log file as list of lines."""
    if not log_path.exists():
        return []

    with open(log_path, 'r') as f:
        return f.readlines()


def find_chain_of_thought_log(data_dir: Path) -> Optional[Path]:
    """Find the most recent chain_of_thought_*.log file."""
    log_files = list(data_dir.glob("chain_of_thought_*.log"))

    if not log_files:
        return None

    # Sort by name (includes timestamp) in descending order
    log_files.sort(key=lambda x: x.name, reverse=True)

    return log_files[0]


def extract_celltype_from_goal(goal: str) -> str:
    """Extract target celltype from goal string."""
    goal_lower = goal.lower()

    # Common celltype patterns
    celltypes = [
        'myotome', 'muscle', 'neural_crest', 'neural crest',
        'eye', 'retina', 'heart', 'blood', 'endothelium',
        'notochord', 'somite', 'brain', 'spinal cord'
    ]

    for ct in celltypes:
        if ct in goal_lower:
            return ct.replace(' ', '_')

    return "unknown"


def extract_timepoint_from_goal(goal: str) -> str:
    """Extract timepoint from goal string."""
    import re

    # Pattern: NNhpf (e.g., 16hpf, 24hpf)
    match = re.search(r'(\d+)\s*hpf', goal.lower())
    if match:
        return f"{match.group(1)}hpf"

    return "unknown"


def load_prerun_results(data_dir: Path) -> PrerunData:
    """
    Load all pre-run results from a data directory.

    Expected directory structure:
        data_dir/
        ├── optimization_history.csv
        ├── chain_of_thought_*.log
        └── session_*/
            ├── metadata.json
            └── tool_calls.jsonl

    Parameters
    ----------
    data_dir : Path
        Directory containing pre-run results

    Returns
    -------
    PrerunData
        All loaded data in a structured container

    Raises
    ------
    DemoDataValidationError
        If required data files are missing or invalid
    """
    data_dir = Path(data_dir)

    if not data_dir.exists():
        raise DemoDataValidationError(f"Data directory not found: {data_dir}")

    # Load optimization history
    history_path = data_dir / "optimization_history.csv"
    optimization_history = load_optimization_history(history_path)

    # Find and load session data
    session_dir = find_latest_session(data_dir)

    session_metadata = {}
    tool_calls = []

    if session_dir:
        metadata_path = session_dir / "metadata.json"
        session_metadata = load_session_metadata(metadata_path)

        tool_calls_path = session_dir / "tool_calls.jsonl"
        tool_calls = parse_tool_calls_jsonl(tool_calls_path)

    # Find and load chain-of-thought log
    log_path = find_chain_of_thought_log(data_dir)
    chain_of_thought_log = load_chain_of_thought_log(log_path) if log_path else []

    # Extract metadata
    goal = session_metadata.get('goal', '')
    session_id = session_metadata.get('session_id', '')

    # Extract celltype and timepoint from goal
    target_celltype = extract_celltype_from_goal(goal)
    timepoint = extract_timepoint_from_goal(goal)

    # Get final results from optimization history
    final_row = optimization_history.iloc[-1] if len(optimization_history) > 0 else None
    final_sequence = final_row['sequence'] if final_row is not None else ""
    final_specificity = final_row['specificity'] if final_row is not None else 0.0
    total_rounds = len(optimization_history)

    return PrerunData(
        optimization_history=optimization_history,
        tool_calls=tool_calls,
        session_metadata=session_metadata,
        chain_of_thought_log=chain_of_thought_log,
        target_celltype=target_celltype,
        timepoint=timepoint,
        goal=goal,
        session_id=session_id,
        final_sequence=final_sequence,
        final_specificity=final_specificity,
        total_rounds=total_rounds,
    )


def get_default_demo_data_dir() -> Path:
    """Get the default demo data directory.

    ``results/`` is a run-output tree, not a packaged resource, so an installed
    user points at it with ``$AGENTICCRE_REPO_ROOT``. Resolving through the
    central resolver keeps that one override working for every data read.
    The ``results/`` directory is gitignored and absent in a fresh clone.
    """
    return paths.repo_path("results", "muscle-enhancer-test")


def validate_demo_data(data: PrerunData) -> List[str]:
    """
    Validate loaded demo data and return list of warnings.

    Returns empty list if data is valid.
    """
    warnings = []

    if len(data.optimization_history) == 0:
        warnings.append("No optimization history data")

    if not data.goal:
        warnings.append("No goal found in session metadata")

    if not data.target_celltype or data.target_celltype == "unknown":
        warnings.append("Could not extract target celltype from goal")

    if not data.timepoint or data.timepoint == "unknown":
        warnings.append("Could not extract timepoint from goal")

    if len(data.tool_calls) == 0:
        warnings.append("No tool calls found in session data")

    if len(data.chain_of_thought_log) == 0:
        warnings.append("No chain-of-thought log found")

    return warnings
