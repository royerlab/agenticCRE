"""
SLURM job executor for AgenticCRE.

This module handles submission and monitoring of SLURM jobs for GPU-intensive
tool calls. It provides a synchronous interface that:
1. Submits a SLURM job for the tool
2. Polls for completion
3. Returns results as if the tool ran locally

Usage:
    from agenticcre.sdk.slurm_executor import SLURMToolExecutor

    executor = SLURMToolExecutor(output_dir=Path("/tmp/slurm"))
    result = executor.execute("decima_optimize", {"target_celltype": "myotome"})
"""

import json
import math
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agenticcre.data import paths
from agenticcre.sdk.execution import SLURMStatusCallback


# Path keys that a job needs and that the coordinator may resolve from a config
# file. Each entry maps a key of ``agenticcre.data.paths`` to the environment
# variables the runner script reads for it, highest priority first. The runner
# reads only these variables, so a path that lives in ``configs/paths.yaml``
# reaches the job only if the submitter exports it.
_JOB_PATH_EXPORTS = (
    ("decima_checkpoint", ("DECIMA_CHECKPOINT_DIR", "AGENTICCRE_DECIMA_CHECKPOINT")),
    ("decima_src", ("DECIMA_SRC_DIR",)),
)


def job_environment() -> Dict[str, str]:
    """Return the environment for the ``sbatch`` process, with resolved paths.

    The coordinator resolves each path key through ``paths.resolve``: environment
    variable, then ``configs/paths.yaml``, then the shared config, then the
    fetch-data cache. The runner script reads only environment variables. This
    function exports what the coordinator resolved, so both sides use one path.

    A variable that the operator already set wins. The function skips a key when
    any variable the runner reads for it is non-empty. It never changes
    ``os.environ``.

    Every SLURM tool call receives both paths, not only a Decima call. The runner
    prepends ``DECIMA_SRC_DIR`` to ``PYTHONPATH`` when the directory exists, so a
    machine whose ``paths.yaml`` names a different source changes the path of every
    job. The runner already did this with its own hard-coded default, so the export
    moves the choice into ``paths.yaml`` rather than adding one.
    """
    env = dict(os.environ)
    for key, names in _JOB_PATH_EXPORTS:
        if any(env.get(name) for name in names):
            continue
        value = paths.resolve(key)
        if value:
            env[names[0]] = value
    return env


class JobStatus(Enum):
    """SLURM job status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"
    UNKNOWN = "unknown"


@dataclass
class JobState:
    """Tracks state of a SLURM job."""
    job_id: str
    tool_name: str
    status: JobStatus = JobStatus.PENDING
    submit_time: datetime = field(default_factory=datetime.now)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    exit_code: Optional[int] = None
    error_message: Optional[str] = None
    job_dir: Optional[Path] = None  # Set by _submit_job; used to avoid mtime race
    wait_timed_out: bool = False  # Observer deadline; the scheduler job may still run.

    @property
    def elapsed_seconds(self) -> float:
        """Get elapsed time since job started (or since submission if not started)."""
        if self.end_time:
            ref = self.start_time or self.submit_time
            return (self.end_time - ref).total_seconds()
        elif self.start_time:
            return (datetime.now() - self.start_time).total_seconds()
        else:
            return (datetime.now() - self.submit_time).total_seconds()

    @property
    def elapsed_formatted(self) -> str:
        """Get formatted elapsed time string."""
        seconds = self.elapsed_seconds
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            mins = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{mins}m {secs}s"
        else:
            hours = int(seconds // 3600)
            mins = int((seconds % 3600) // 60)
            return f"{hours}h {mins}m"


class SLURMToolExecutor:
    """
    Executes tools via SLURM job submission.

    Provides a synchronous interface that submits SLURM jobs and waits
    for their completion, returning results as if the tool ran locally.

    Example:
        executor = SLURMToolExecutor(output_dir=Path("/tmp/agenticcre"))
        result = executor.execute(
            "decima_optimize",
            {"target_celltype": "myotome"},
            slurm_config={"partition": "gpu", "gpus": 1}
        )
    """

    # Default SLURM script path (relative to package)
    DEFAULT_RUNNER_SCRIPT = "scripts/slurm_tool_runner.sh"

    def __init__(
        self,
        output_dir: Optional[Path] = None,
        poll_interval: float = 30.0,
        max_wait_time: Optional[float] = None,
        status_callback: Optional[SLURMStatusCallback] = None,
        runner_script: Optional[Path] = None,
        verbose: bool = False,
    ):
        """
        Initialize the SLURM executor.

        Args:
            output_dir: Directory for job files (input.json, output.json, logs)
            poll_interval: How often to check job status (seconds)
            max_wait_time: Optional observer deadline, including queue time (seconds).
                None follows the scheduler through its configured walltime. Expiry
                returns a resumable job reference; it does not cancel the job.
            status_callback: Optional callback for status updates
            runner_script: Path to SLURM runner script. Auto-detected if not specified.
            verbose: Print verbose output
        """
        self.output_dir = output_dir or Path("/tmp/agenticcre_slurm")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.poll_interval = poll_interval
        if max_wait_time is not None and (not math.isfinite(max_wait_time) or max_wait_time <= 0):
            raise ValueError("max_wait_time must be positive or None")
        self.max_wait_time = max_wait_time
        self.status_callback = status_callback or SLURMStatusCallback()
        self.verbose = verbose

        # Find runner script
        if runner_script:
            self.runner_script = runner_script
        else:
            self.runner_script = self._find_runner_script()

        # Track active jobs
        self._active_jobs: Dict[str, JobState] = {}

    def _find_runner_script(self) -> Path:
        """Find the SLURM runner script.

        ``scripts/`` is not part of the installed package, so an installed user
        must say where it is. Raise here with that instruction, rather than
        return a bare relative path and let ``sbatch`` fail on a file the user
        was told about but does not have.
        """
        candidates = [
            paths.repo_path("scripts", "slurm", "slurm_tool_runner.sh"),
            # Legacy flat path (pre-reorganization).
            paths.repo_path("scripts", "slurm_tool_runner.sh"),
            Path.cwd() / "scripts" / "slurm" / "slurm_tool_runner.sh",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate

        searched = ", ".join(str(candidate) for candidate in candidates)
        raise FileNotFoundError(
            "SLURM runner script not found. The scripts/ directory ships with "
            "the source checkout, not with the installed package. Pass "
            "runner_script= to SLURMToolExecutor, or point $AGENTICCRE_REPO_ROOT at "
            f"a checkout. Searched: {searched}."
        )

    def _generate_job_name(self, tool_name: str) -> str:
        """Generate a unique job name."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"agenticcre_{tool_name}_{timestamp}"

    def _create_job_dir(self, job_name: str) -> Path:
        """Create a directory for job files."""
        job_dir = self.output_dir / job_name
        job_dir.mkdir(parents=True, exist_ok=True)
        return job_dir

    def _write_input_file(self, job_dir: Path, tool_input: Dict[str, Any]) -> Path:
        """Write tool input to JSON file."""
        input_file = job_dir / "input.json"
        with open(input_file, "w") as f:
            json.dump(tool_input, f, indent=2)
        return input_file

    def _build_sbatch_command(
        self,
        tool_name: str,
        job_name: str,
        job_dir: Path,
        input_file: Path,
        output_file: Path,
        slurm_config: Dict[str, Any],
    ) -> List[str]:
        """Build the sbatch command with all options."""
        cmd = ["sbatch"]

        # Job name
        cmd.extend(["--job-name", job_name])

        # Output and error files
        cmd.extend(["--output", str(job_dir / "slurm_%j.out")])
        cmd.extend(["--error", str(job_dir / "slurm_%j.err")])

        # Resource requirements
        if "partition" in slurm_config:
            cmd.extend(["--partition", slurm_config["partition"]])

        if "gpus" in slurm_config:
            cmd.extend(["--gpus", str(slurm_config["gpus"])])

        if "memory" in slurm_config:
            cmd.extend(["--mem", slurm_config["memory"]])

        if "time" in slurm_config:
            cmd.extend(["--time", slurm_config["time"]])

        if "cpus_per_task" in slurm_config:
            cmd.extend(["--cpus-per-task", str(slurm_config["cpus_per_task"])])

        # Additional options
        if "account" in slurm_config:
            cmd.extend(["--account", slurm_config["account"]])

        if "qos" in slurm_config:
            cmd.extend(["--qos", slurm_config["qos"]])

        # GPU node targeting. Sourced from slurm_config or the environment so an
        # operator can steer jobs off incompatible GPUs (e.g. Blackwell pro6000
        # sm_120 nodes the gReLU PyTorch build cannot use) without code edits.
        constraint = slurm_config.get("constraint") or os.environ.get(
            "AGENTICCRE_SLURM_CONSTRAINT"
        )
        if constraint:
            cmd.extend(["--constraint", constraint])

        exclude = slurm_config.get("exclude") or os.environ.get(
            "AGENTICCRE_SLURM_EXCLUDE"
        )
        if exclude:
            cmd.extend(["--exclude", exclude])

        # Script with arguments
        cmd.append(str(self.runner_script))
        cmd.extend(["--tool", tool_name])
        cmd.extend(["--input", str(input_file)])
        cmd.extend(["--output", str(output_file)])

        return cmd

    def _submit_job(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        slurm_config: Dict[str, Any],
    ) -> JobState:
        """Submit a SLURM job for the tool."""
        import tempfile
        job_name = self._generate_job_name(tool_name)

        # Create a unique, stable directory for this job.  Do NOT rename this
        # directory after ``sbatch`` returns: the absolute input/output paths are
        # embedded in the submitted script arguments.  A previous implementation
        # staged files in ``agenticcre_<tool>_tmp_*`` and then renamed the
        # directory to ``agenticcre_<tool>_<job_id>`` after submission; queued jobs
        # still tried to read the now-missing tmp path and failed immediately with
        # "Input file not found".  Use the random suffix as the permanent working
        # directory and add an optional job-id symlink after submission for human
        # discoverability.
        job_dir = Path(tempfile.mkdtemp(
            prefix=f"agenticcre_{tool_name}_",
            dir=self.output_dir,
        ))

        # Write input
        input_file = self._write_input_file(job_dir, tool_input)
        output_file = job_dir / "output.json"

        # Build command using the stable paths that will exist for the lifetime
        # of the submitted job.
        cmd = self._build_sbatch_command(
            tool_name=tool_name,
            job_name=job_name,
            job_dir=job_dir,
            input_file=input_file,
            output_file=output_file,
            slurm_config=slurm_config,
        )

        if self.verbose:
            print(f"[SLURM] Submitting job: {' '.join(cmd)}")

        # Submit
        try:
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                timeout=60,
                env=job_environment(),
            )

            if result.returncode != 0:
                raise RuntimeError(f"sbatch failed: {result.stderr}")

            # Parse job ID from output like "Submitted batch job 12345678"
            match = re.search(r"Submitted batch job (\d+)", result.stdout)
            if not match:
                raise RuntimeError(f"Could not parse job ID from: {result.stdout}")

            job_id = match.group(1)

        except subprocess.TimeoutExpired:
            raise RuntimeError("sbatch command timed out")

        # Optional human-friendly symlink named with the SLURM job ID.  The job
        # itself keeps using ``job_dir`` above; this link is only for post-mortem
        # browsing and may fail on filesystems that do not support symlinks.
        job_id_link = self.output_dir / f"agenticcre_{tool_name}_{job_id}"
        try:
            if not job_id_link.exists():
                job_id_link.symlink_to(job_dir, target_is_directory=True)
        except OSError:
            job_id_link = None

        # Create job state
        state = JobState(
            job_id=job_id,
            tool_name=tool_name,
            status=JobStatus.PENDING,
            job_dir=job_dir,
        )

        # Store job metadata for result retrieval
        metadata = {
            "job_id": job_id,
            "job_name": job_name,
            "tool_name": tool_name,
            "tool_input": tool_input,
            "job_dir": str(job_dir),
            "job_id_link": str(job_id_link) if job_id_link is not None else None,
            "input_file": str(input_file),
            "output_file": str(output_file),
            "slurm_config": slurm_config,
            "submit_time": state.submit_time.isoformat(),
        }
        with open(job_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)

        self._active_jobs[job_id] = state

        if self.verbose:
            print(f"[SLURM] Submitted job {job_id}")

        # Trigger callback
        if self.status_callback.on_submitted:
            self.status_callback.on_submitted(job_id, tool_name)

        return state

    def _check_job_status(self, job_id: str) -> JobStatus:
        """Check the status of a SLURM job using sacct."""
        try:
            # Use sacct for better status information
            result = subprocess.run(
                ["sacct", "-j", job_id, "--format=State", "--noheader", "-P"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                timeout=30,
            )

            if result.returncode != 0:
                # Fallback to squeue
                return self._check_job_status_squeue(job_id)

            # Parse status (may have multiple lines for job steps)
            lines = result.stdout.strip().split("\n")
            if not result.stdout.strip():
                return self._check_job_status_squeue(job_id)

            # Get the main job status (first line)
            status_str = lines[0].strip().upper().split("|", 1)[0]
            # sacct may add an actor or a truncation marker to terminal states.
            status_str = status_str.split()[0].rstrip("+") if status_str else ""

            # Map SLURM states to our enum
            status_map = {
                "PENDING": JobStatus.PENDING,
                "RUNNING": JobStatus.RUNNING,
                "COMPLETED": JobStatus.COMPLETED,
                "FAILED": JobStatus.FAILED,
                "CANCELLED": JobStatus.CANCELLED,
                "TIMEOUT": JobStatus.TIMEOUT,
                "NODE_FAIL": JobStatus.FAILED,
                "PREEMPTED": JobStatus.FAILED,
                "OUT_OF_MEMORY": JobStatus.FAILED,
                "BOOT_FAIL": JobStatus.FAILED,
                "DEADLINE": JobStatus.TIMEOUT,
                "REVOKED": JobStatus.CANCELLED,
                "COMPLETING": JobStatus.RUNNING,
                "CONFIGURING": JobStatus.PENDING,
                "SUSPENDED": JobStatus.PENDING,
                "REQUEUED": JobStatus.PENDING,
                "REQUEUE_FED": JobStatus.PENDING,
                "RESIZING": JobStatus.RUNNING,
            }

            return status_map.get(status_str, JobStatus.UNKNOWN)

        except subprocess.TimeoutExpired:
            return JobStatus.UNKNOWN
        except Exception:
            return JobStatus.UNKNOWN

    def _check_job_status_squeue(self, job_id: str) -> JobStatus:
        """Fallback status check using squeue."""
        try:
            result = subprocess.run(
                ["squeue", "-j", job_id, "--format=%t", "--noheader"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                timeout=30,
            )

            if result.returncode != 0 or not result.stdout.strip():
                # Queue absence cannot distinguish success from failure.
                return JobStatus.UNKNOWN

            status_str = result.stdout.strip().upper()
            status_map = {
                "PD": JobStatus.PENDING,
                "R": JobStatus.RUNNING,
                "CG": JobStatus.RUNNING,  # Completing
                "CD": JobStatus.COMPLETED,
                "F": JobStatus.FAILED,
                "CA": JobStatus.CANCELLED,
                "TO": JobStatus.TIMEOUT,
            }

            return status_map.get(status_str, JobStatus.UNKNOWN)

        except Exception:
            return JobStatus.UNKNOWN

    def _wait_for_completion(self, job_state: JobState, job_dir: Path) -> JobState:
        """Wait for job completion, polling status periodically."""
        start_wait = time.monotonic()
        job_state.wait_timed_out = False
        unknown_since = None

        while True:
            # Check status
            new_status = self._check_job_status(job_state.job_id)

            # Update state if changed
            if new_status != job_state.status:
                job_state.status = new_status

                if new_status == JobStatus.RUNNING and job_state.start_time is None:
                    job_state.start_time = datetime.now()

                if new_status in (JobStatus.COMPLETED, JobStatus.FAILED,
                                  JobStatus.CANCELLED, JobStatus.TIMEOUT):
                    job_state.end_time = datetime.now()

            # Trigger running callback
            if job_state.status == JobStatus.RUNNING and self.status_callback.on_running:
                self.status_callback.on_running(
                    job_state.job_id,
                    job_state.status.value,
                    job_state.elapsed_seconds,
                )

            if self.verbose:
                print(f"[SLURM] Job {job_state.job_id}: {job_state.status.value} "
                      f"({job_state.elapsed_formatted})")

            # Check if done
            if job_state.status in (JobStatus.COMPLETED, JobStatus.FAILED,
                                    JobStatus.CANCELLED, JobStatus.TIMEOUT):
                break

            # Lost scheduler visibility must not create an unbounded wait. This
            # independent deadline never limits a known PENDING/RUNNING job.
            if new_status == JobStatus.UNKNOWN:
                now = time.monotonic()
                if unknown_since is None:
                    unknown_since = now
                elif now - unknown_since >= 300:
                    job_state.wait_timed_out = True
                    job_state.error_message = "Unable to observe SLURM status for 300s; job may still be active"
                    return job_state
            else:
                unknown_since = None

            # A client deadline is not a scheduler TIMEOUT. Keep the last known
            # job status and leave the job running so callers can resume polling.
            if self.max_wait_time is not None and time.monotonic() - start_wait >= self.max_wait_time:
                job_state.wait_timed_out = True
                return job_state

            # Wait before next poll
            time.sleep(self.poll_interval)

        # Trigger completion callback
        if self.status_callback.on_completed:
            success = job_state.status == JobStatus.COMPLETED
            self.status_callback.on_completed(
                job_state.job_id,
                success,
                job_state.elapsed_seconds,
            )

        return job_state

    def _read_results(self, job_dir: Path, job_state: JobState) -> Dict[str, Any]:
        """Read results from the output file."""
        output_file = job_dir / "output.json"

        if not output_file.exists():
            # Check for error log
            error_files = list(job_dir.glob("slurm_*.err"))
            error_content = ""
            if error_files:
                try:
                    error_content = error_files[0].read_text()[-2000:]  # Last 2000 chars
                except Exception:
                    pass

            return {
                "error": f"Job output file not found. Job status: {job_state.status.value}",
                "job_id": job_state.job_id,
                "slurm_error": error_content,
            }

        try:
            with open(output_file) as f:
                result = json.load(f)
            if not isinstance(result, dict):
                return {"error": "Tool output JSON must be an object", "job_id": job_state.job_id}
            return result
        except (OSError, json.JSONDecodeError) as e:
            return {
                "error": f"Failed to parse output JSON: {e}",
                "job_id": job_state.job_id,
            }

    def execute(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        slurm_config: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute a tool via SLURM job.

        Submits a SLURM job, waits for completion, and returns results.

        Args:
            tool_name: Name of the tool to execute
            tool_input: Input parameters for the tool
            slurm_config: Optional SLURM configuration override

        Returns:
            Tool execution result (same format as direct execution)
        """
        # Default SLURM config
        config = slurm_config or {}

        # Submit job
        job_state = self._submit_job(tool_name, tool_input, config)
        job_dir = job_state.job_dir
        if job_dir is None:
            return {"error": f"Could not determine job directory for {job_state.job_id}"}

        # Wait for completion
        job_state = self._wait_for_completion(job_state, job_dir)

        if job_state.wait_timed_out:
            return {
                "error": job_state.error_message or f"Stopped waiting after {self.max_wait_time}s; SLURM job may still be active",
                "wait_timed_out": True,
                "job_id": job_state.job_id,
                "job_status": job_state.status.value,
                "job_dir": str(job_dir),
                "resumable": True,
            }

        # The runner writes structured error/traceback details before exiting
        # nonzero. Read them for every terminal scheduler state, not just success.
        result = self._read_results(job_dir, job_state)
        if job_state.status != JobStatus.COMPLETED:
            if not result.get("error"):
                result["error"] = f"SLURM job {job_state.status.value}: {job_state.error_message or 'see job logs'}"
            result.update({
                "job_id": job_state.job_id,
                "job_status": job_state.status.value,
                "job_dir": str(job_dir),
                "elapsed_seconds": job_state.elapsed_seconds,
            })
        result["_slurm_job_id"] = job_state.job_id
        result["_slurm_elapsed_seconds"] = job_state.elapsed_seconds
        return result

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a running SLURM job."""
        try:
            result = subprocess.run(
                ["scancel", job_id],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            return result.returncode == 0
        except Exception:
            return False

    def get_job_state(self, job_id: str) -> Optional[JobState]:
        """Get the state of a tracked job."""
        return self._active_jobs.get(job_id)
