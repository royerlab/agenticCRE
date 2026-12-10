#!/usr/bin/env python3
"""
AgenticCRE SLURM Job Submission Interface

This module provides a Python interface for submitting and managing SLURM jobs
for AgenticCRE tasks.

Usage:
    # Module file: scripts/genome-wide/slurm_submit.py. Put that directory on
    # sys.path first; the hyphen in genome-wide blocks a package import.
    from slurm_submit import SLURMSubmitter

    submitter = SLURMSubmitter()

    # Submit optimization job
    job_id = submitter.submit_optimize(
        target_celltype="myotome",
        timepoint="16hpf",
        max_iterations=50
    )

    # Check status
    status = submitter.check_status(job_id)

    # Get results when done
    results = submitter.get_results(job_id)
"""

import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


@dataclass
class JobConfig:
    """SLURM job configuration."""
    partition: str = "gpu"
    nodes: int = 1
    ntasks: int = 1
    cpus_per_task: int = 8
    gpus: int = 1
    mem: str = "32G"
    time: str = "2:00:00"
    output_dir: str = "logs"


@dataclass
class JobResult:
    """Result of a SLURM job."""
    job_id: str
    status: str  # "pending", "running", "completed", "failed", "timeout"
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    runtime_seconds: Optional[float] = None


class SLURMSubmitter:
    """Interface for submitting AgenticCRE jobs to SLURM."""

    def __init__(
        self,
        config: Optional[JobConfig] = None,
        script_path: Optional[str] = None,
        output_dir: str = "results"
    ):
        """
        Initialize SLURM submitter.

        Args:
            config: SLURM job configuration
            script_path: Path to slurm_decima.sh script
            output_dir: Directory for job outputs
        """
        self.config = config or JobConfig()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Find script path
        if script_path:
            self.script_path = Path(script_path)
        else:
            # Try to find relative to this file
            self.script_path = Path(__file__).resolve().parents[1] / "slurm" / "slurm_decima.sh"
            if not self.script_path.exists():
                # Try from repo root
                self.script_path = Path("scripts/slurm/slurm_decima.sh")

        if not self.script_path.exists():
            raise FileNotFoundError(
                f"SLURM script not found at {self.script_path}. "
                "Please provide script_path parameter."
            )

    def _build_sbatch_args(
        self,
        job_name: str,
        extra_time: Optional[str] = None
    ) -> List[str]:
        """Build sbatch command arguments."""
        args = [
            f"--job-name={job_name}",
            f"--partition={self.config.partition}",
            f"--nodes={self.config.nodes}",
            f"--ntasks={self.config.ntasks}",
            f"--cpus-per-task={self.config.cpus_per_task}",
            f"--gpus={self.config.gpus}",
            f"--mem={self.config.mem}",
            f"--time={extra_time or self.config.time}",
            f"--output={self.config.output_dir}/agenticcre_%j.out",
            f"--error={self.config.output_dir}/agenticcre_%j.err",
        ]
        return args

    def submit_predict(
        self,
        sequence: str,
        job_name: str = "cre-predict"
    ) -> str:
        """
        Submit a prediction job.

        Args:
            sequence: DNA sequence to predict
            job_name: Name for the SLURM job

        Returns:
            Job ID string
        """
        cmd = [
            "sbatch",
            *self._build_sbatch_args(job_name),
            str(self.script_path),
            "--action", "predict",
            "--sequence", sequence,
            "--output-dir", str(self.output_dir)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"sbatch failed: {result.stderr}")

        # Parse job ID from output
        job_id = result.stdout.strip().split()[-1]
        return job_id

    def submit_optimize(
        self,
        target_celltype: str,
        timepoint: str = "16hpf",
        max_iterations: int = 50,
        start_sequence: Optional[str] = None,
        job_name: str = "cre-optimize"
    ) -> str:
        """
        Submit an optimization job.

        Args:
            target_celltype: Target cell type
            timepoint: Developmental timepoint
            max_iterations: Maximum optimization iterations
            start_sequence: Optional starting sequence
            job_name: Name for the SLURM job

        Returns:
            Job ID string
        """
        # Estimate time based on iterations
        estimated_minutes = max_iterations * 0.5 + 10
        time_str = f"{int(estimated_minutes // 60)}:{int(estimated_minutes % 60):02d}:00"

        cmd = [
            "sbatch",
            *self._build_sbatch_args(job_name, time_str),
            str(self.script_path),
            "--action", "optimize",
            "--target-celltype", target_celltype,
            "--timepoint", timepoint,
            "--max-iterations", str(max_iterations),
            "--output-dir", str(self.output_dir)
        ]

        if start_sequence:
            cmd.extend(["--sequence", start_sequence])

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"sbatch failed: {result.stderr}")

        job_id = result.stdout.strip().split()[-1]
        return job_id

    def submit_list_celltypes(
        self,
        timepoint: str = "16hpf",
        job_name: str = "cre-list"
    ) -> str:
        """
        Submit a job to list cell types.

        Args:
            timepoint: Developmental timepoint
            job_name: Name for the SLURM job

        Returns:
            Job ID string
        """
        cmd = [
            "sbatch",
            *self._build_sbatch_args(job_name, "0:30:00"),
            str(self.script_path),
            "--action", "list-celltypes",
            "--timepoint", timepoint,
            "--output-dir", str(self.output_dir)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"sbatch failed: {result.stderr}")

        job_id = result.stdout.strip().split()[-1]
        return job_id

    def submit_pipeline(
        self,
        goal: str,
        job_name: str = "cre-pipeline"
    ) -> str:
        """
        Submit a full pipeline job.

        Args:
            goal: Natural language design goal
            job_name: Name for the SLURM job

        Returns:
            Job ID string
        """
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ValueError("ANTHROPIC_API_KEY environment variable is required")

        cmd = [
            "sbatch",
            *self._build_sbatch_args(job_name, "4:00:00"),
            str(self.script_path),
            "--action", "pipeline",
            "--goal", goal,
            "--output-dir", str(self.output_dir)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"sbatch failed: {result.stderr}")

        job_id = result.stdout.strip().split()[-1]
        return job_id

    def check_status(self, job_id: str) -> str:
        """
        Check the status of a SLURM job.

        Args:
            job_id: SLURM job ID

        Returns:
            Status string: "pending", "running", "completed", "failed", "timeout"
        """
        cmd = ["squeue", "-j", job_id, "-h", "-o", "%T"]
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0 or not result.stdout.strip():
            # Job not in queue, check sacct
            cmd = ["sacct", "-j", job_id, "-n", "-o", "State", "-P"]
            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                return "unknown"

            state = result.stdout.strip().split("\n")[0].lower()
            if "completed" in state:
                return "completed"
            elif "failed" in state:
                return "failed"
            elif "timeout" in state:
                return "timeout"
            elif "cancelled" in state:
                return "cancelled"
            else:
                return "unknown"

        state = result.stdout.strip().lower()
        if state in ("pending", "pd"):
            return "pending"
        elif state in ("running", "r"):
            return "running"
        else:
            return state

    def wait_for_completion(
        self,
        job_id: str,
        poll_interval: int = 30,
        timeout: int = 14400  # 4 hours
    ) -> JobResult:
        """
        Wait for a job to complete and return results.

        Args:
            job_id: SLURM job ID
            poll_interval: Seconds between status checks
            timeout: Maximum seconds to wait

        Returns:
            JobResult with status and output
        """
        start_time = time.time()

        while True:
            elapsed = time.time() - start_time
            if elapsed > timeout:
                return JobResult(
                    job_id=job_id,
                    status="timeout",
                    error=f"Timed out after {timeout} seconds"
                )

            status = self.check_status(job_id)

            if status == "completed":
                return self.get_results(job_id)
            elif status in ("failed", "cancelled"):
                return JobResult(
                    job_id=job_id,
                    status=status,
                    error=f"Job {status}"
                )
            elif status == "timeout":
                return JobResult(
                    job_id=job_id,
                    status="timeout",
                    error="Job exceeded time limit"
                )

            print(f"Job {job_id}: {status} (elapsed: {elapsed:.0f}s)")
            time.sleep(poll_interval)

    def get_results(self, job_id: str) -> JobResult:
        """
        Get results from a completed job.

        Args:
            job_id: SLURM job ID

        Returns:
            JobResult with output data
        """
        status = self.check_status(job_id)

        if status not in ("completed", "unknown"):
            return JobResult(
                job_id=job_id,
                status=status,
                error=f"Job not completed (status: {status})"
            )

        # Find output files
        output_files = list(self.output_dir.glob("*.json"))

        results = {}
        for f in output_files:
            try:
                with open(f) as fp:
                    results[f.stem] = json.load(fp)
            except Exception as e:
                results[f.stem] = {"error": str(e)}

        return JobResult(
            job_id=job_id,
            status="completed",
            output=results
        )

    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a SLURM job.

        Args:
            job_id: SLURM job ID

        Returns:
            True if cancelled successfully
        """
        cmd = ["scancel", job_id]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0


def submit_batch_optimization(
    celltypes: List[str],
    timepoint: str = "16hpf",
    max_iterations: int = 50,
    output_dir: str = "results/batch"
) -> Dict[str, str]:
    """
    Submit batch optimization jobs for multiple cell types.

    Args:
        celltypes: List of target cell types
        timepoint: Developmental timepoint
        max_iterations: Max iterations per job
        output_dir: Output directory

    Returns:
        Dictionary mapping celltype to job_id
    """
    submitter = SLURMSubmitter(output_dir=output_dir)
    job_ids = {}

    for ct in celltypes:
        job_id = submitter.submit_optimize(
            target_celltype=ct,
            timepoint=timepoint,
            max_iterations=max_iterations,
            job_name=f"cre-{ct[:8]}"
        )
        job_ids[ct] = job_id
        print(f"Submitted {ct}: {job_id}")

    return job_ids


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="AgenticCRE SLURM Submission")
    parser.add_argument("--action", required=True,
                       choices=["predict", "optimize", "list-celltypes", "pipeline", "status"])
    parser.add_argument("--sequence", help="DNA sequence for predict")
    parser.add_argument("--target", help="Target cell type for optimize")
    parser.add_argument("--timepoint", default="16hpf", help="Developmental timepoint")
    parser.add_argument("--max-iterations", type=int, default=50)
    parser.add_argument("--goal", help="Design goal for pipeline")
    parser.add_argument("--job-id", help="Job ID for status check")
    parser.add_argument("--output-dir", default="results")
    parser.add_argument("--wait", action="store_true", help="Wait for completion")

    args = parser.parse_args()

    submitter = SLURMSubmitter(output_dir=args.output_dir)

    if args.action == "predict":
        if not args.sequence:
            parser.error("--sequence required for predict")
        job_id = submitter.submit_predict(args.sequence)
        print(f"Submitted prediction job: {job_id}")

    elif args.action == "optimize":
        if not args.target:
            parser.error("--target required for optimize")
        job_id = submitter.submit_optimize(
            target_celltype=args.target,
            timepoint=args.timepoint,
            max_iterations=args.max_iterations
        )
        print(f"Submitted optimization job: {job_id}")

    elif args.action == "list-celltypes":
        job_id = submitter.submit_list_celltypes(timepoint=args.timepoint)
        print(f"Submitted list-celltypes job: {job_id}")

    elif args.action == "pipeline":
        if not args.goal:
            parser.error("--goal required for pipeline")
        job_id = submitter.submit_pipeline(args.goal)
        print(f"Submitted pipeline job: {job_id}")

    elif args.action == "status":
        if not args.job_id:
            parser.error("--job-id required for status")
        status = submitter.check_status(args.job_id)
        print(f"Job {args.job_id}: {status}")

    if args.wait and args.action != "status":
        print("Waiting for completion...")
        result = submitter.wait_for_completion(job_id)
        print(f"Final status: {result.status}")
        if result.output:
            print(f"Results: {json.dumps(result.output, indent=2)}")
