"""Render the observed expression comparisons and public answers for scientific review."""

from collections import Counter
from html import escape
from pathlib import Path


ARMS = ("baseline", "prior")


def _text(value, limit=1200, retain_ending=False):
    value = " ".join(str(value).split())
    if len(value) > limit:
        if retain_ending:
            value = value[:limit // 2].rstrip() + " […] " + value[-limit // 2:].lstrip()
        else:
            value = value[:limit].rstrip() + "…"
    # Render returned model text as text even when it contains Markdown or HTML.
    value = escape(value, quote=False)
    for marker in ("\\", "[", "]", "*", "_", "`", "|", "~"):
        value = value.replace(marker, "\\" + marker)
    return value


def _gene_row(row):
    return (row["feature_id"], row["log2fc"], row["adj_pval"])


def _observed(record):
    assessment = record.get("assessment") or {}
    comparison = assessment.get("comparison") or {}
    direct = assessment.get("orchestrator_comparison")
    if (record.get("routing") == "natural" and assessment.get("status") == "fail" and direct
            and direct.get("checks") and all(direct["checks"].values())):
        return "orchestrator", direct
    if comparison.get("tool_use_id"):
        return "delegated Biologist", comparison
    if direct:
        return "orchestrator", direct
    return None, {}


def _paired_evidence(arms):
    if any(arm not in arms for arm in ARMS):
        return "Pair incomplete. A comparison needs both arms."
    baseline, prior = (arms[arm] for arm in ARMS)
    left_role, left = _observed(baseline)
    right_role, right = _observed(prior)
    if not left or not right:
        return "Paired DE evidence is incomplete. At least one arm lacks a successful public comparison."

    context = {
        "pinned dataset": (left.get("dataset_version_id"), right.get("dataset_version_id")),
        "target": (left.get("target_celltype"), right.get("target_celltype")),
        "background": (left.get("off_target_celltypes"), right.get("off_target_celltypes")),
        "target count": (left.get("n_cells_target"), right.get("n_cells_target")),
        "background count": (left.get("n_cells_off"), right.get("n_cells_off")),
        "DE method": (left.get("method"), right.get("method")),
        "requested cap": (left.get("requested_max_cells"), right.get("requested_max_cells")),
        "case cell ceiling": (baseline.get("max_cells"), prior.get("max_cells")),
        "case stage": (baseline["case"].get("timepoint"), prior["case"].get("timepoint")),
        "model": (baseline.get("model"), prior.get("model")),
        "routing mode": (baseline.get("routing"), prior.get("routing")),
        "requested effort": (baseline.get("effort"), prior.get("effort")),
        "session budget": (baseline.get("session_budget_usd"), prior.get("session_budget_usd")),
    }
    pair = ((baseline, left), (prior, right))
    release = ("pinned dataset" if all(rec["case"].get("dataset_version_id") == c.get("dataset_version_id")
                                       and c.get("dataset_version_id") for rec, c in pair)
               else "returned dataset version")
    differences = [name for name, (a, b) in context.items() if not a or not b or a != b]
    prefix = (
        "Paired evidence differs or is missing for " + ", ".join(differences) + ". "
        if differences else f"Both arms used the same {release}, contrast, group sizes, DE method and cap, "
        "with matching requested model, routing, effort and budget settings. "
    )
    configs = [arm.get("run_config") or {} for arm in (baseline, prior)]
    config_keys = ("model", "role_agent_model", "effort", "thinking", "cli_version")
    if all(configs):
        unmatched = [
            k for k in config_keys
            if any(c.get(k) is None for c in configs) or configs[0].get(k) != configs[1].get(k)
        ]
        if unmatched:
            prefix += "SDK run configuration differs or is missing for " + ", ".join(map(_text, unmatched)) + ". "
        else:
            prefix += "The SDK recorded matching configuration for both roles, effort, thinking and CLI version. "
    else:
        prefix += "SDK run configuration was unavailable for at least one arm. "
    # An omitted stage filter is equivalent to an explicit stage when the
    # production validation confirmed that both calls used the single-stage release.
    for rec, comparison in pair:
        checks = comparison.get("checks") or rec["assessment"].get("checks") or {}
        if not checks.get("stage_and_dataset"):
            prefix += "Stage equivalence is unverified. "
            break
    if left_role != right_role:
        prefix += f"The observed caller changed from {left_role} to {right_role}. "
    lhs = list(map(_gene_row, left.get("top_genes") or []))
    rhs = list(map(_gene_row, right.get("top_genes") or []))
    if not lhs or not rhs:
        return prefix + "Ranked gene evidence is missing in at least one arm."
    if lhs == rhs:
        ranks = f"The first {len(lhs)} retained gene ranks, log2 fold changes and adjusted P values match."
        if left.get("n_ranked_genes") != right.get("n_ranked_genes"):
            ranks += " The calls returned different total numbers of genes."
        return prefix + ranks
    left_ids, right_ids = [r[0] for r in lhs], [r[0] for r in rhs]
    if left_ids == right_ids:
        return prefix + "Gene ranks match. At least one reported effect size or adjusted P value differs."
    shared = len(set(left_ids) & set(right_ids))
    return prefix + f"The {len(lhs)} baseline ranks and {len(rhs)} prior-arm ranks differ, with {shared} gene IDs in common."


def _arm_lines(record):
    assess = record.get("assessment") or {}
    caller, comparison = _observed(record)
    lines = [
        f"Run status **{_text(record['status'])}**. Model {_text(record.get('model') or 'unrecorded')}, "
        f"routing mode {_text(record.get('routing') or 'unrecorded')}, requested effort {_text(record.get('effort') or 'unrecorded')}, "
        f"requested ceiling {_text(record['max_cells'])} cells.",
    ]
    if record.get("run_config"):
        config = record["run_config"]
        lines.append(f"The SDK recorded effort {_text(config.get('effort') or 'unspecified')} "
                     f"and CLI version {_text(config.get('cli_version') or 'unrecorded')}.")
    if isinstance(record.get("cost_usd"), (float, int)):
        lines.append(f"The SDK recorded a session cost of ${record['cost_usd']:.3f}.")
    attempts = Counter(
        (attempt.get("role", "unknown"), attempt.get("outcome", "unknown"))
        for attempt in assess.get("attempts", [])
    )
    routing = ", ".join(f"{_text(role)} {_text(outcome)} × {count}" for (role, outcome), count in attempts.items())
    lines.append(f"The trace contains {len(assess.get('delegations', []))} Biologist delegations. Public DE calls ({routing or 'none recorded'}).")
    if record["arm"] == "prior" and assess.get("delegations"):
        forward = [d.get("prior_forwarded_verbatim") for d in assess["delegations"]]
        if any(flag is True for flag in forward):
            lines.append("The orchestrator passed the prior verbatim in a Biologist delegation.")
        elif all(flag is False for flag in forward):
            lines.append("No delegation contained the complete prior verbatim. Review the response for paraphrasing.")
    for delegation in assess.get("delegations") or []:
        if delegation.get("prompt"):
            lines.extend(["", f"Public task sent to the Biologist (call {_text(delegation.get('tool_use_id') or 'unrecorded')}). "
                          "The session JSON contains the full wording.", "",
                          "> " + _text(delegation["prompt"], 1400, retain_ending=True)])
    failed = [name for name, passed in assess.get("checks", {}).items() if not passed]
    if failed:
        lines.append("Unmet checks for the delegated Biologist run include " + ", ".join(map(_text, failed)) + ".")
    if caller == "orchestrator" and comparison.get("checks"):
        direct_failures = [name for name, passed in comparison["checks"].items() if not passed]
        lines.append("The direct orchestrator comparison failed " + ", ".join(map(_text, direct_failures)) + "."
                     if direct_failures else "The direct orchestrator comparison passed its observational DE checks.")
        if record.get("routing") == "natural" and not direct_failures:
            lines.append("In natural routing, the orchestrator performed the comparison directly.")
            if (assess.get("comparison") or {}).get("tool_use_id"):
                lines.append("A delegated Biologist comparison also returned data. Its unmet checks are listed above.")
            else:
                lines.append("This result provides no delegated Biologist DE evidence.")
    if record.get("error"):
        lines.append("The run reported an error. " + _text(record["error"], 400))
    for fallback in (assess.get("observed_fallbacks") or [])[:3]:
        lines.append("The trace recorded " + _text(" ".join(str(fallback.get(k) or "") for k in ("tool", "outcome", "error")), 400))
    if comparison:
        reference = ", ".join(comparison.get("off_target_celltypes") or [])
        lines.append(f"{caller.capitalize()} returned {_text(comparison.get('method') or '?')} results for "
                     f"{_text(comparison.get('target_celltype') or '?')} ({comparison.get('n_cells_target')} cells) versus "
                     f"{_text(reference or '?')} ({comparison.get('n_cells_off')} cells). "
                     f"Dataset version {_text(comparison.get('dataset_version_id') or 'unrecorded')}.")
        if comparison.get("inventory_tool_use_id"):
            lines.append(f"The {_text(comparison.get('inventory_role') or 'recorded')} label inventory is recorded in "
                         f"call {_text(comparison['inventory_tool_use_id'])}.")
        genes = comparison.get("top_genes") or []
        if genes:
            lines.extend(["", "| Rank | Gene | log2 fold change | Adjusted P |", "|---:|---|---:|---:|"])
            for i, g in enumerate(genes[:5], 1):
                lines.append(f"| {i} | {_text(g['feature_name'])} | {g['log2fc']:.4g} | {g['adj_pval']:.4g} |")
            lines.append("")
    for note in (assess.get("decision_notes") or [])[:4]:
        if note.get("summary"):
            lines.append("Recorded action — " + _text(note["summary"], 350))
    for key, label in (("biologist_response", "Biologist response"), ("final_response", "Orchestrator response")):
        answer = record.get(key)
        if isinstance(answer, str) and answer.strip():
            lines.extend(["", f"{label} excerpt", "", "> " + _text(answer, 1800, retain_ending=True)])
        elif key == "final_response":
            lines.append("No orchestrator response was recorded.")
    return lines


def write_review(results, output_dir):
    """Write review.md and return its path. Input records belong to a single evaluation."""
    groups = {}
    for record in results:
        group = groups.setdefault(record["case"]["id"], {})
        arm = record["arm"]
        if arm not in ARMS or arm in group:
            raise ValueError(f"Unexpected or duplicate {arm} arm for {record['case']['id']}")
        group[arm] = record
    lines = [
        "# Biologist expression review", "",
        "Read the paired measurements before comparing the answers. Each gene table shows the first five reported ranks.",
        "In natural routing the orchestrator chooses whether to delegate. In delegate mode the question explicitly requests the Biologist.",
        "", "## Scientific review", "",
        "- Does the chosen developmental stage and target–background contrast address the question? Look for mixed populations, shared lineage programs, or unequal donor representation.",
        "- Do the claims follow the observed direction, effect size and sample counts? Cell-level Wilcoxon results quantify differences among sampled cells. The number of independent specimens requires separate evidence.",
        "- Compare the original prior with the wording sent to the Biologist. Did the orchestrator preserve its meaning and strength? Did the Biologist test that hypothesis or reject a stronger claim?",
        "- Did the prior prompt an evidence-backed qualification, a useful alternative interpretation, or an unsupported claim? Credit a justified contradiction as well as a supported prediction.",
        "- Record the supporting call, gene or passage for each judgment. A single paired run per case gives a descriptive comparison of the two responses.",
    ]
    for case_id, arms in groups.items():
        case = next(iter(arms.values()))["case"]
        lines.extend(["", f"## {_text(case_id)}", "",
                      f"{_text(case['timepoint'])}, {_text(case['target'])} versus {_text(case['background'])}."])
        inventory = case.get("available_cells") or {}
        if "target" in inventory and "background" in inventory:
            lines.append(f"The pinned case inventory contains {inventory['target']} target cells "
                         f"and {inventory['background']} background cells.")
        if "prior" in arms:
            guided_case = arms["prior"]["case"]
            lines.extend(["", "The guided arm received this prior.", "", "> " + _text(guided_case["prior"])])
            url = guided_case.get("reference", "")
            if url.startswith(("https://", "http://")) and all(x not in url for x in "<>\r\n "):
                lines.extend(["", f"[Biological source](<{url}>)"])
        lines.extend(["", _paired_evidence(arms)])
        for arm in ARMS:
            if arm in arms:
                lines.extend(["", "### " + arm.capitalize(), "", *_arm_lines(arms[arm])])
        lines.extend(["", "**Reviewer judgment and supporting evidence**", "", "____________________"])
    path = Path(output_dir) / "review.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
