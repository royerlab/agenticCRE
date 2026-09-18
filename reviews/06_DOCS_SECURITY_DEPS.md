# Documentation, Security, Dependencies, and Data-Path Safety

## Overall assessment

Public onboarding is polished enough to convey the project's ambition, but it is not a reliable map of the current runtime. Counts, servers, capabilities, skill loading, test isolation, construct defaults, mammalian support, and linked files disagree with the code. Internal CLAUDE.md is more current in places but is intentionally ignored, so a fresh public clone cannot use it.

The credential posture is generally responsible: common secret files are ignored, configuration parsing uses safe YAML, no high-confidence committed credential signature was found, and SLURM subprocesses use argument arrays rather than shell evaluation. The most important security defects are filesystem authority granted to LLM-controlled synthesis inputs, broad Bash/Write permissions under bypassPermissions, unverified executable model assets, and full environment inheritance into every MCP subprocess.

Dependency and data distribution are still development-grade. Broad lower bounds, undeclared capability dependencies, a mutable shared conda environment, two path resolvers, and a draft manifest with missing hashes prevent a clean installation from being a scientific reproduction environment.

Findings and line references below describe baseline commit 7fa971c. Review-branch commit 0d12e08 contains synthesis output paths and role filenames within the session directory, and 1297feb restores the prior session environment after sequential logging sessions. Raw role permissions, full MCP environment inheritance, and concurrent global-session safety remain open.

## Documentation accuracy

### Missing or non-public onboarding files

The owner context named CODEBASE.md, but it does not exist in this checkout.

README.md:214-220 links ONBOARDING.md and CLAUDE.md. ONBOARDING.md does not exist. CLAUDE.md exists only as a local ignored file because .gitignore:275-277 excludes both names; it is not part of the tracked public repository. Fresh clones therefore receive two broken documentation links and lose the most detailed implementation context.

Recommended action: track a maintained public onboarding/architecture document or remove the links. Do not make an ignored AI-assistant memory file the only source for architectural truth.

### Server and tool inventory is stale

The runtime registers 60 MCP tools:

| Server | Actual count | Evidence |
|---|---:|---|
| prediction | 8 | src/agenticcre/mcp/prediction_server.py:530-550 |
| optimization | 13 | src/agenticcre/mcp/optimization_server.py:1022-1047 |
| analysis | 17 | src/agenticcre/mcp/analysis_server.py:914-937 |
| discovery | 15 | src/agenticcre/mcp/discovery_server.py:679-704 |
| synthesis | 3 | src/agenticcre/mcp/synthesis_server.py:691-700 |
| mammalian | 4 | src/agenticcre/mcp/mammalian_server.py:282-292 |
| total | 60 | registration lists above |

README.md:23-29 says 58 and undercounts analysis/discovery. CONTRIBUTING.md:22-46 says four servers and 41 tools, lists deprecated CODA and removed motif placeholders, and omits synthesis and mammalian servers. Local CLAUDE.md:20-25 and 190 is also stale.

The count is less important than generating one inventory from registration metadata. Hand-maintained tables have drifted repeatedly.

### README capability claims are too broad

- README.md:182-185 says role/model skills are automatically loaded. load_skill returns only production-status skills at src/agenticcre/skills/__init__.py:77-107, while the role skills requested by src/agenticcre/sdk_agents.py are scaffold-pending-curation. The active harness is mainly Python prompt constants.
- README.md:197-205 says zebrafish has 304 tasks per timepoint and calls mammalian support full. DanioDecima task tables are loaded dynamically at src/agenticcre/tools/zebrafish_decima_tools.py:217-225, and part of mammalian optimization is explicitly unimplemented at src/agenticcre/sdk/tools/mammalian_tools.py:264-300.
- README.md:203-205 says Borzoi flank synthesis is not automatic. The current wrapper prepares 524-kb context through src/agenticcre/sdk/tools/mammalian_tools.py:241-335 and src/agenticcre/construct/borzoi_context.py:149-203.
- README.md:125-129 and 187-193 says fast mode means everything is mocked and less than one second. TEST_MODE only controls marker skipping unless a test requests MockToolRegistry, as shown at tests/conftest.py:450-505 and 556-580. The observed non-E2E run took 41.95 seconds.
- README's Python API assumes result.master_report exists at README.md:138-156, but default role handoff requires a log/session directory and MasterReport may be None.

Capabilities should be described as verified combinations of model, organism, operation, environment, and data availability, not a single full-support label.

### CONTRIBUTING is not an accurate extension guide

CONTRIBUTING.md needs specific correction:

- four servers/41 tools at lines 22-46 should be six/60 or generated;
- the SLURM list at line 63 is incomplete;
- fast/standard/full semantics at line 85 overstate global mocking;
- gReLU is called a key dependency at lines 87-93 but is not declared in project metadata;
- the new-objective path at lines 103-107 points to nonexistent src/agenticcre/sdk/tools/zebrafish_decima_tools.py instead of src/agenticcre/tools/zebrafish_decima_tools.py;
- skills are described as Claude Code slash commands at line 35, while the current package loader treats them as status-gated prompt content.

### CLAUDE.md and manuscript drafts are useful but inconsistent

The local ignored CLAUDE.md contains important operational knowledge, but also:

- stale MCP counts at CLAUDE.md:20-25 and 190;
- lab/worktree-specific setup paths at CLAUDE.md:49-94;
- all bending modes described as generally available at CLAUDE.md:173, though current MCP schemas omit them;
- default construct statements that conflict with pIGLET14a in configs/constructs.yaml:111-115;
- a May milestone saying Borzoi context is not automatic at CLAUDE.md:158;
- strategic direction text for NeurIPS 2026 at CLAUDE.md:177-181, while the owner brief targets Nature Methods.

The manuscript methods draft was not current: it retained old counts, old capabilities and a checkpoint-hash TODO, and the manuscript-versus-code audit already recorded several of those gaps, showing known drift rather than a newly introduced problem. Both documents are not in this repository; see docs/README.md.

### Broken and stale documentation paths

- docs/guides/WORKFLOW.md:58-78, 277, and 319 directs users to broken tracked symlinks.
- scripts/README.md:33-55 maps script directories archived in June.
- source comments and docs reference missing design/status documents, including docs/design/role-based-agent-refactor-DECISIONS.md.
- docs/architecture/sdk-architecture.md and execution-model.md describe older server topology and resource values.
- The figure-provenance log remained a template with TBD commits (not in this repository; see docs/README.md).

Documentation needs an owner and generated checks: link validation, MCP inventory generation, and smoke commands in CI.

## Setup friction

A new engineer needs to know the following, none of which is obvious from a standard Python package workflow:

1. A bare HPC shell has neither python nor conda on PATH.
2. scripts/activate_grelu.sh is mandatory on the reviewed host because it fixes both module ordering and libstdc++ precedence at lines 21-42.
3. The shared gReLU environment contains unrelated packages and does not satisfy the build-system requirement.
4. Editable source shadowing can make imports work even when a wheel build would fail.
5. Different oracles require different environments, GPU generations, external source trees, checkpoints, and filesystem paths.
6. The default role pipeline needs a log/session directory even though CLI flags present it as optional.
7. Public data fetch and runtime path resolution do not use one authority.
8. Full E2E requires cluster, model, data, and LLM access and has no clean-host fixture.

A supported-environment matrix and one smoke command per capability would be more useful than a single generic quick start.

## Security review

### Secret scan result

A sanitized current-tree scan and a separate history scan checked high-confidence Anthropic, OpenAI, AWS, GitHub, Hugging Face, and private-key signatures without printing candidate values. No high-confidence committed credential signature or secret-like tracked filename was found.

This is a point-in-time heuristic, not proof of absence.

Positive controls:

- .gitignore:139-170 excludes common environment, key, credential, and local configuration files;
- SECURITY.md:3-68 gives rotation/remediation guidance;
- src/agenticcre/llm/config.py:199-202 uses yaml.safe_load;
- provider config omits sensitive-looking keys at src/agenticcre/llm/config.py:292-310 and 327-334;
- SLURM execution uses argv lists, not shell=True, at src/agenticcre/sdk/slurm_executor.py:178-241, 287-303, 353-406, and 561-570;
- no Python eval, exec, os.system, or subprocess shell=True call was found in the reviewed source.

Gaps:

- .pre-commit-config.yaml:1-42 has no secret scanner even though SECURITY.md:114-129 recommends one;
- CI has no secret, dependency, or static security scan;
- SECURITY.md:102-112 still has a placeholder contact;
- SECURITY.md:93-100 says all data subdirectories are ignored, while .gitignore:30-34 ignores only four named subdirectories.

### SEC-01 — record_step permits path traversal and arbitrary JSONL writes

Severity: P1
Safe-fix candidate: yes

record_step is labeled LOW risk and accepts an unconstrained role string at src/agenticcre/mcp/synthesis_server.py:602-644. The handler constructs:

    Path(AGENTICCRE_SESSION_DIR) / f"{role}_reasoning.jsonl"

at src/agenticcre/mcp/synthesis_server.py:646-666 and creates parent directories. A role containing parent-directory components can escape the session directory and append a JSONL file anywhere the process can write. The value is LLM/subagent-controlled, so prompt injection can exploit it.

Existing tests cover only safe roles at tests/unit/test_synthesis_server.py:314-360.

Recommended fix:

- restrict role to the three registered role identifiers or a conservative filename grammar;
- resolve the output and require it to remain within the resolved session directory;
- reject symlinks/escape paths;
- add traversal and absolute-path regression tests;
- return a structured error without writing.

### SEC-02 — report and verification tools accept arbitrary output paths

Severity: P1
Safe-fix candidate: yes

report_subagent accepts and writes output_path without containment at src/agenticcre/mcp/synthesis_server.py:300-328. verification_subagent does the same at src/agenticcre/mcp/synthesis_server.py:508-575. Both are labeled LOW risk.

At minimum, output paths must resolve beneath the resolved session directory. The tools also accept an arbitrary existing session_dir, which is useful for post-hoc review but grants broad read/write selection to an LLM. A stronger design would pass a server-owned session handle rather than a path. Until then, raise the risk tier and optionally constrain session_dir to an operator-configured log root.

### SEC-03 — broad SDK permissions amplify prompt injection

Severity: P1/P2

All role agents receive Read, Write, and Bash at src/agenticcre/sdk_agents.py:261-274, 481-491, and 789-799. The parent Agent SDK session uses permission_mode bypassPermissions at src/agenticcre/agent.py:442-465.

The role workflow needs a narrow operation: read/write three known JSON reports and atomically snapshot prior versions. Raw Bash and unrestricted Write provide far more authority. A compromised prompt, data record, tool response, or model output could access other project/session files or run commands with the agent process identity.

Replace these primitives with session-scoped report read/write/snapshot tools. Until then, document the trusted-input boundary, run from a constrained working directory/service account, and do not treat LOW-risk labels as an OS sandbox.

### SEC-04 — every MCP subprocess inherits the full parent environment

Severity: P2

src/agenticcre/mcp/server_runner.py:52-64 copies os.environ into all six subprocess configurations, explicitly including credentials. Most servers do not need LLM keys. Any imported dependency, exception dump, or compromised tool in any server can read them.

Build a per-server environment allowlist containing PATH/PYTHONPATH plus the minimum model/data/SLURM variables. Keep LLM credentials in the orchestrator process unless a specific server requires them.

### SEC-05 — model and reference loading crosses executable trust boundaries

Severity: P1/P2 supply chain

- src/agenticcre/tools/zebrafish_decima_tools.py:171-184 loads a config/env-selected Torch checkpoint with weights_only=False.
- The same loader prepends external DECIMA_SRC to sys.path before importing model code at src/agenticcre/tools/zebrafish_decima_tools.py:191-200.
- src/agenticcre/sdk/tools/polygraph_tools.py:94-116 enables trust_remote_code for a model and 139-167 uses pickle.load.
- src/agenticcre/cli/fetch_data.py:106-153 and 211-247 can fetch assets whose manifest hashes are still TBD.

These operations can execute code from a malicious or replaced checkpoint/source/reference. Lab-trusted assets lower likelihood, but the trust boundary must be explicit. Pin and verify immutable hashes/revisions, prefer safetensors or weights-only loading where compatible, and never accept arbitrary user-provided model paths without isolation.

### SEC-06 — internal LLM traffic uses plaintext HTTP

Severity: P2 confidentiality

configs/hpc_models.yaml:7-27 documents an OpenAI-compatible internal endpoint over HTTP. configs/llm.yaml.example:71-94 and src/agenticcre/llm/config.py:16-25 support it. Prompts may contain unpublished DNA sequences, target selection, and manuscript context.

Use TLS and authentication, or document a formally trusted isolated-network threat model and prohibit sensitive payloads outside that boundary.

### SEC-07 — global session environment can become stale

Severity: P2

FileLoggingHooks.start_session sets AGENTICCRE_SESSION_DIR at src/agenticcre/hooks.py:580-586. end_session at src/agenticcre/hooks.py:723-769 does not restore or clear it. A later agent without logging, or concurrent sessions in one process, can write reasoning records into another session directory.

Use a per-run explicit path passed to the synthesis server, or save/restore the prior environment value in a strict lifecycle. A global environment variable cannot safely represent concurrent sessions.

## Dependency hygiene

### Current packaging does not describe a reproducible runtime

pyproject.toml:29-53 gives broad lower bounds and no upper/exact pins for behavior-sensitive NumPy, pandas, Torch, Lightning, anndata, Scanpy, Census, and Claude SDK. There is no root requirements lock, conda environment YAML, uv lock, or container definition.

scripts/envs/create_grelu_decima_hf.sh:29-64 installs latest packages into a mutable environment and installs AgenticCRE with --no-deps. CI tests a fresh pip environment across Python 3.10-3.12, but not GPU/model capabilities.

The right publication artifact is not tighter ranges in pyproject alone. Keep reasonable library metadata, and also publish a fully resolved lock/container for each supported scientific stack.

### Direct and optional dependencies are not modeled coherently

Observed gaps include:

- gReLU is central to advertised human/mouse support but absent from project dependencies;
- Decima, Genentech Polygraph, lightning, Biopython, pyfaidx, editdistance, requests, matplotlib, seaborn, and scikit-learn are imported by advertised or installable modules without coherent extras;
- pyproject declares pytorch-lightning at line 34 while the DanioDecima loader imports lightning at src/agenticcre/tools/zebrafish_decima_tools.py:197;
- anthropic and openai are mandatory even though only the legacy multi-provider engine imports them;
- jupytext and possibly h5py are mandatory despite no direct runtime import found;
- notebook plotting is split inconsistently between base code and the notebook extra.

Create capability extras such as orchestration, zebrafish, mammalian, analysis, notebook, and dev. Test each advertised extra from a clean environment.

### Tooling metadata is stale

- Black targets duplicate Python 3.8 and includes 3.9 at pyproject.toml:100-103 even though the project requires Python 3.10+.
- Pylint disables all conventions, refactors, and warnings plus import errors at pyproject.toml:134-140.
- Pytest ignores all DeprecationWarning at pyproject.toml:155-157.
- CI has no coverage, GPU/scientific integration, dependency audit, or security scan at .github/workflows/CI.yaml:3-33.
- The build dependency is declared but absent from the documented active environment.

Dependency upgrades are outside the safe-fix policy and should be handled only with scientific regression evidence.

## Data-path and artifact safety

### Two path authorities are active

src/agenticcre/paths.py:1-19 and 100-139 implements manifest/cache/legacy precedence and powers fetch-data. The default runtime instead imports src/agenticcre/data/paths.py:31-95, including src/agenticcre/agent.py:47 and src/agenticcre/sdk/tools/decima_tools.py:37.

A user can successfully fetch an artifact into the managed cache and still have the runtime look only at an environment override, configs/paths.yaml, or an HPC default. This violates the single-source-of-truth claim and makes environment-dependent data substitution likely.

Add a clean integration test that fetches or fixtures one artifact and resolves the same path through a real runtime wrapper.

### The manifest is not release-ready

src/agenticcre/data/data_manifest.yaml:1-34, 43-54, 67-78, and 126-230 contains:

- TBD DanioDecima repository and checkpoint;
- TBD SHA-256 values, sizes, and licenses;
- TBD Zenodo records and motif URLs;
- unresolved genome-build compatibility notes;
- absolute scratch/project legacy paths.

Until these fields are complete, fetch-data is an internal staging helper, not a publication data release.

### Output paths are often implicit

Optimization wrappers create timestamped CSVs in the current working directory when no output directory is configured, for example src/agenticcre/sdk/tools/decima_tools.py:525-543. Role handoff and reports depend on optional log_dir. SLURM paths depend on shared NFS environment configuration. These defaults can pollute a worktree, lose artifacts, or split one run across locations.

Every run should receive one server-owned run directory, and every artifact should be relative to it and listed in the run manifest.

## Safe documentation corrections proposed

The audit's safe-fix phase can correct factual public text without changing science:

1. update README and CONTRIBUTING to six servers/60 tools;
2. remove or repair links to untracked/missing ONBOARDING.md and CLAUDE.md;
3. describe TEST_MODE accurately and update timing claims;
4. correct the objective implementation path;
5. qualify automatic skill loading and mammalian optimization support;
6. state that Borzoi context synthesis is now implemented;
7. label CODA/bending and alternative optimizers as benchmark-only where applicable;
8. correct scripts/README.md after the owner decides which broken workflows remain supported.

Items involving scientific support labels or canonical workflow retirement should be reviewed by the owner even when the textual correction is obvious.

## Bottom line

No committed secret was detected, and several secure coding foundations are present. The highest immediate security value is to confine synthesis writes, replace raw role Bash/Write with session-scoped operations, verify executable model/data assets, and stop broadcasting the full environment to every MCP process.

For onboarding and publication, the priority is one tracked, code-verified architecture/setup guide plus immutable dependency, model, data, and path provenance. Today a lab insider can operate the system; a new engineer or external reviewer cannot reliably determine which documented path is live or reproduce a result from public artifacts alone.
