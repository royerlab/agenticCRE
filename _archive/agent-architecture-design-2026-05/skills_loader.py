"""
Skill registry — loads SKILL.md templates and matches them to user goals.

Adapted from SpatialAgent's `SkillManager` pattern (see
`docs/architecture/SpatialAgent_architecture.md` §4) but using our SKILL.md
frontmatter (YAML) instead of a hand-written routing table.

A "skill" is one of the markdown files under `skills/<skill-name>/SKILL.md`.
Each has YAML frontmatter (`name`, `description`, optional `tools`,
`triggers`, `related_skills`) followed by the workflow body.

# Terminology — skill matcher vs LLM matcher

"Skill matcher" is the **role** played by `SkillRegistry.match(query)`:
take a query, return a `Skill` or `None`. The matcher inside it is one
of several possible *implementations*:

  - **Keyword scorer** (default, what this module implements):
    tokenize the query, drop stopwords, score by overlap against each
    skill's `name + description + triggers`. Sub-millisecond,
    deterministic.

  - **LLM matcher** (pluggable, not implemented in this module):
    set via `SkillRegistry.set_llm_matcher(fn)` where
    `fn(query, candidates) -> Skill | None`. Adds 1-3s of latency per
    query but handles fuzzier phrasing. SpatialAgent uses this style
    (`SkillManager.select_skill` calls Claude with a routing-table
    system prompt).

The keyword scorer is the right default for us because:
  - No latency cost before the agent's first turn.
  - Same query → same skill across runs (paper reproducibility).
  - On a miss it returns `None` and we fall back to the generic
    orchestrator prompt — same as today's behavior. An LLM matcher's
    failure mode is "confidently inject the wrong skill", which is
    worse.

When we cross ~50 skills the keyword scorer will start mis-matching;
that's the point to plug in an LLM matcher via `set_llm_matcher()`.
The hook is already there — no code change needed beyond the matcher
implementation itself.

The registry can:
  - Load all skills from disk.
  - Match a query to a skill (keyword scorer or pluggable matcher).
  - Extract tool names referenced in the body (backtick-fenced
    identifiers, filtered by an MCP/tool prefix list).
  - Produce a "[Skill Context]" block to inject into the agent's first
    user turn so the matched workflow drives the run.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


# Tool name prefixes we'll accept when extracting backtick-fenced names from
# a skill body. Keeps us from picking up `cell_type`, `save_path`, etc.
_TOOL_PREFIXES = (
    "decima_", "coda_", "ledidi_",
    "atlas_", "atac_", "de_",
    "jaspar_", "tfmodisco_",
    "polygraph_", "compare_",
    "validate_", "get_known_", "get_jaspar_", "get_tss_",
    "summarize_", "interpret_",
    "extract_promoters", "refine_promoter_",
    "list_available_", "rank_candidates", "compare_candidates",
    "similarity_optimize", "multi_init_optimize",
    "motif_scan", "motif_interpret",
    "report_subagent", "verification_subagent",
)

# Things that look like tool names but are domain nouns we should drop.
_TOOL_BLOCKLIST = {
    "cell_type", "cell_types", "cell_type_id",
    "target_celltype", "background_celltypes",
    "save_path", "data_path", "out_dir", "output_dir",
    "log_dir", "config_path", "fp_name", "insertion_site",
}


@dataclass
class Skill:
    """A loaded SKILL.md with parsed frontmatter and body."""

    name: str
    path: Path
    description: str = ""
    body: str = ""
    triggers: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    related_skills: List[str] = field(default_factory=list)

    @property
    def search_text(self) -> str:
        """Lowercased blob used by the keyword matcher."""
        parts = [self.name.replace("-", " "), self.description, " ".join(self.triggers)]
        return " ".join(parts).lower()

    def context_block(self) -> str:
        """Format the skill body for injection into the agent's first turn."""
        return (
            f"# Workflow Template: {self.name}\n\n"
            f"_The following template was matched to your goal. Follow the "
            f"workflow as guidance; adapt steps to fit specific data and "
            f"constraints._\n\n"
            "---\n\n"
            f"{self.body.strip()}\n\n"
            "---\n\n"
            "_End of workflow template._\n"
        )


class SkillRegistry:
    """Loads skills from disk, matches them to queries, extracts tools."""

    def __init__(self, skills_dir: Optional[Path] = None):
        self.skills_dir = Path(skills_dir) if skills_dir else self._default_skills_dir()
        self._skills: Dict[str, Skill] = {}
        self._llm_matcher: Optional[Callable[[str, List[Skill]], Optional[Skill]]] = None
        self._cache: Dict[str, Optional[str]] = {}

    @staticmethod
    def _default_skills_dir() -> Path:
        # `<repo>/skills/` (sibling of `src/`)
        return Path(__file__).resolve().parents[2] / "skills"

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def load(self) -> Dict[str, Skill]:
        """Walk skills_dir for SKILL.md files and parse each."""
        if self._skills:
            return self._skills

        if not self.skills_dir.exists():
            logger.warning("Skills directory not found: %s", self.skills_dir)
            return {}

        for path in sorted(self.skills_dir.glob("*/SKILL.md")):
            try:
                skill = self._parse_skill_file(path)
                self._skills[skill.name] = skill
            except Exception as exc:
                logger.warning("Failed to parse %s: %s", path, exc)

        logger.info("Loaded %d skills from %s", len(self._skills), self.skills_dir)
        return self._skills

    def _parse_skill_file(self, path: Path) -> Skill:
        text = path.read_text()
        frontmatter, body = self._split_frontmatter(text)

        name = frontmatter.get("name") or path.parent.name
        description = (frontmatter.get("description") or "").strip()
        triggers = self._listify(frontmatter.get("triggers"))
        explicit_tools = self._listify(frontmatter.get("tools"))
        related = self._listify(frontmatter.get("related_skills"))

        # If frontmatter doesn't list tools, scrape them from backticks.
        body_tools = self._extract_tools_from_body(body)
        tools = list(dict.fromkeys(explicit_tools + body_tools))

        return Skill(
            name=str(name),
            path=path,
            description=description,
            body=body,
            triggers=triggers,
            tools=tools,
            related_skills=related,
        )

    @staticmethod
    def _split_frontmatter(text: str) -> tuple[Dict, str]:
        """Cheap YAML-frontmatter parser. Avoids a PyYAML dep at runtime."""
        if not text.startswith("---"):
            return {}, text
        end = text.find("\n---", 3)
        if end < 0:
            return {}, text
        raw = text[3:end].strip()
        body = text[end + 4 :].lstrip("\n")

        meta: Dict[str, object] = {}
        # Tiny line-by-line YAML — we only need name/description/tools/triggers/
        # related_skills, which are flat key:value or short lists.
        current_key: Optional[str] = None
        current_list: Optional[List[str]] = None
        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.startswith("- ") and current_list is not None:
                current_list.append(stripped[2:].strip().strip('"').strip("'"))
                continue
            if ":" in line and not line.startswith(" "):
                key, _, value = line.partition(":")
                key = key.strip()
                value = value.strip()
                if not value:
                    # Either a list follows or a multi-line `>` block.
                    current_list = []
                    meta[key] = current_list
                    current_key = key
                    continue
                if value == ">" or value == "|":
                    # Folded scalar — collect indented lines until next key.
                    current_list = []
                    meta[key] = current_list
                    current_key = key
                    continue
                meta[key] = value.strip().strip('"').strip("'")
                current_list = None
                current_key = None
            elif current_key is not None and current_list is not None:
                # Folded-scalar continuation
                current_list.append(stripped)

        # Collapse folded scalars into single strings.
        for k, v in list(meta.items()):
            if isinstance(v, list) and v and all(isinstance(x, str) for x in v):
                # Heuristic: if every item starts capitalized or contains spaces,
                # it's a folded scalar; if it looks like list elements, leave it.
                if k in {"description"}:
                    meta[k] = " ".join(v)

        return meta, body

    @staticmethod
    def _listify(value) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(v) for v in value]
        if isinstance(value, str):
            # Comma-separated fallback
            return [v.strip() for v in value.split(",") if v.strip()]
        return []

    @staticmethod
    def _extract_tools_from_body(body: str) -> List[str]:
        # Pull `name_with_underscores` patterns from backticks.
        candidates = set(re.findall(r"`([a-z][a-z0-9_]+)`", body))
        kept: List[str] = []
        for name in candidates:
            if name in _TOOL_BLOCKLIST:
                continue
            if any(name.startswith(p) for p in _TOOL_PREFIXES):
                kept.append(name)
        return sorted(kept)

    # ------------------------------------------------------------------
    # Matching
    # ------------------------------------------------------------------

    def set_llm_matcher(
        self, matcher: Callable[[str, List[Skill]], Optional[Skill]]
    ) -> None:
        """Override the default keyword scorer with an LLM-based one.

        The matcher receives the query and the list of candidate skills and
        must return one of them (or `None`). When set, `match()` consults
        the LLM matcher first and falls back to keyword scoring if it
        returns `None` or raises.
        """
        self._llm_matcher = matcher

    def match(self, query: str, min_score: float = 0.15) -> Optional[Skill]:
        """Pick the skill that best matches `query`, or None."""
        self.load()
        if not self._skills:
            return None

        # Cache by exact query
        if query in self._cache:
            cached_name = self._cache[query]
            return self._skills.get(cached_name) if cached_name else None

        if self._llm_matcher is not None:
            try:
                picked = self._llm_matcher(query, list(self._skills.values()))
                if picked is not None:
                    self._cache[query] = picked.name
                    return picked
            except Exception as exc:
                logger.warning("LLM matcher failed, falling back: %s", exc)

        # Keyword scoring: token overlap between query and each skill's
        # search_text, weighted by token rarity (longer tokens count more).
        q_tokens = self._tokenize(query)
        best: tuple[float, Optional[Skill]] = (0.0, None)
        for skill in self._skills.values():
            score = self._score(q_tokens, skill)
            if score > best[0]:
                best = (score, skill)

        if best[1] is None or best[0] < min_score:
            self._cache[query] = None
            return None

        self._cache[query] = best[1].name
        return best[1]

    # Stopwords that crop up in both queries and skill descriptions and
    # therefore add noise to the keyword scorer.
    _STOPWORDS = frozenset(
        {
            "the", "and", "for", "with", "use", "this", "that", "from",
            "into", "your", "are", "you", "what", "how", "why", "when",
            "where", "can", "should", "would", "want", "need", "find",
            "make", "get", "give", "tell", "show", "all", "any", "but",
            "not", "have", "has", "had", "was", "were", "will", "been",
            "their", "our", "out", "via", "per", "over", "more", "less",
            "than", "then", "also",
        }
    )

    @classmethod
    def _tokenize(cls, text: str) -> List[str]:
        toks = re.findall(r"[a-z0-9]+", text.lower())
        return [t for t in toks if len(t) > 2 and t not in cls._STOPWORDS]

    def _score(self, q_tokens: List[str], skill: Skill) -> float:
        if not q_tokens:
            return 0.0
        s_tokens = set(self._tokenize(skill.search_text))
        if not s_tokens:
            return 0.0
        hits = sum(1 for t in q_tokens if t in s_tokens)
        # Weight: hits / sqrt(query_length). Avoids overrating tiny queries.
        return hits / (len(q_tokens) ** 0.5)

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    def get(self, name: str) -> Optional[Skill]:
        self.load()
        return self._skills.get(name)

    def all(self) -> List[Skill]:
        self.load()
        return list(self._skills.values())

    def __len__(self) -> int:
        self.load()
        return len(self._skills)

    def __iter__(self):
        self.load()
        return iter(self._skills.values())
