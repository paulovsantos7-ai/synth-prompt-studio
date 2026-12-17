"""Roteador determinístico de Objetivos + persistência atômica (0o600) e métricas TTFA."""
from __future__ import annotations

import json
import math
import os
import re
import tempfile
import threading
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

OBJ_ID_RE = re.compile(r"^[a-z0-9_]{1,32}$")
KNOB_KEYS: tuple[str, ...] = (
    "rigor",
    "criatividade",
    "profundidade",
    "densidade",
    "pragmatismo",
    "critica",
    "listas",
    "seguranca",
)

W_LEXICAL = 0.45
W_KNOB = 0.40
W_TELEMETRY = 0.15
DEFAULT_STRICT_THRESHOLD = 0.32
DEFAULT_MIN_RESULTS = 3
MAX_PREFS_BYTES = 65536
MAX_TTFA_SAMPLES = 50
MAX_COUNTER = 1_000_000_000
SCHEMA_VERSION = 1


def _fold_text(raw: Any) -> str:
    txt = str(raw or "").strip().lower()
    if not txt:
        return ""
    nfkd = unicodedata.normalize("NFKD", txt)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def hick_entropy_bits(num_choices: int) -> float:
    return math.log2(max(1, int(num_choices)) + 1.0)


@dataclass(frozen=True)
class ObjectiveSpec:
    id: str
    label: str
    icon: str
    hint: str
    keywords: tuple[str, ...]
    knob_weights: Mapping[str, float]


ALL_OBJECTIVE = ObjectiveSpec(
    id="all",
    label="Todos",
    icon="◌",
    hint="Catálogo completo sem recorte por intenção.",
    keywords=(),
    knob_weights={},
)

OBJECTIVES: tuple[ObjectiveSpec, ...] = (
    ObjectiveSpec(
        id="build_code",
        label="Construir",
        icon="⌘",
        hint="Arquitetura, código, ABI, refatoração e sistemas.",
        keywords=(
            "codigo", "code", "abi", "arquitet", "architect", "sistema", "system",
            "stack", "refator", "backend", "frontend", "api", "script", "cli",
            "automa", "build", "modulo", "pipeline", "software", "struct",
        ),
        knob_weights={
            "rigor": 0.90, "criatividade": 0.45, "profundidade": 0.80, "densidade": 0.75,
            "pragmatismo": 0.95, "critica": 0.70, "listas": 0.85, "seguranca": 0.80,
        },
    ),
    ObjectiveSpec(
        id="audit_debug",
        label="Auditar",
        icon="⛨",
        hint="Risco, red-team, debugging, verificação e segurança.",
        keywords=(
            "audit", "debug", "bug", "risco", "risk", "segur", "security", "red",
            "team", "verif", "cetic", "stress", "reversa", "destroyer", "adversar",
            "critica", "regress", "stride", "vuln", "falha",
        ),
        knob_weights={
            "rigor": 1.00, "criatividade": 0.25, "profundidade": 0.85, "densidade": 0.80,
            "pragmatismo": 0.75, "critica": 1.00, "listas": 0.85, "seguranca": 0.95,
        },
    ),
    ObjectiveSpec(
        id="research_osint",
        label="Investigar",
        icon="◎",
        hint="OSINT, evidências, síntese, timeline e pesquisa.",
        keywords=(
            "osint", "dork", "scrap", "pesquis", "analis", "evidenc", "timeline",
            "memor", "investigat", "referenc", "dado", "forens", "imagem", "fonte",
            "scraping", "dorking", "coleta", "explorat", "mosaico",
        ),
        knob_weights={
            "rigor": 0.95, "criatividade": 0.35, "profundidade": 1.00, "densidade": 0.85,
            "pragmatismo": 0.70, "critica": 0.85, "listas": 0.80, "seguranca": 0.80,
        },
    ),
    ObjectiveSpec(
        id="strategy_decide",
        label="Estrategizar",
        icon="▲",
        hint="Decisão, priorização, trade-offs, produto e guerra.",
        keywords=(
            "estrat", "strateg", "produto", "guerrilh", "market", "prior", "trade",
            "decis", "govern", "imperatriz", "plano", "roadmap", "negoc", "growth",
            "posic", "cenar", "alavanc", "executivo",
        ),
        knob_weights={
            "rigor": 0.80, "criatividade": 0.65, "profundidade": 0.85, "densidade": 0.70,
            "pragmatismo": 0.95, "critica": 0.85, "listas": 0.75, "seguranca": 0.70,
        },
    ),
    ObjectiveSpec(
        id="create_persuade",
        label="Criar",
        icon="✦",
        hint="Copy, marketing, semiótica, visual, narrativa e prompts.",
        keywords=(
            "cria", "poiesis", "copy", "prompt", "semiot", "visual", "narrat",
            "design", "arte", "escrev", "reda", "histor", "marca", "brand", "pitch",
            "persuas", "comunic", "campanh", "estet", "roteiro",
        ),
        knob_weights={
            "rigor": 0.55, "criatividade": 1.00, "profundidade": 0.65, "densidade": 0.70,
            "pragmatismo": 0.80, "critica": 0.55, "listas": 0.60, "seguranca": 0.55,
        },
    ),
    ObjectiveSpec(
        id="learn_focus",
        label="Focar",
        icon="▸",
        hint="Execução atômica, estudo, didática e zero dispersão.",
        keywords=(
            "foco", "hiperfoc", "atomi", "passo", "paideia", "ensin", "tutor",
            "aprend", "estud", "execut", "trilh", "checklist", "resumo", "mentor",
            "didat", "objetivo", "dispers", "sprint",
        ),
        knob_weights={
            "rigor": 0.85, "criatividade": 0.25, "profundidade": 0.65, "densidade": 0.75,
            "pragmatismo": 0.95, "critica": 0.65, "listas": 1.00, "seguranca": 0.70,
        },
    ),
)

OBJECTIVE_MAP: dict[str, ObjectiveSpec] = {
    ALL_OBJECTIVE.id: ALL_OBJECTIVE,
    **{o.id: o for o in OBJECTIVES},
}
VALID_OBJECTIVE_IDS: frozenset[str] = frozenset(OBJECTIVE_MAP.keys())


@dataclass(frozen=True)
class RankedPersona:
    taxon_id: str
    spec: Any
    total_score: float
    lexical_score: float
    knob_score: float
    telemetry_score: float
    rank: int


@dataclass(frozen=True)
class FilterResult:
    objective: ObjectiveSpec
    ranked: tuple[RankedPersona, ...]
    strict_count: int
    used_fallback: bool
    total_source: int
    entropy_reduction_pct: float


@dataclass(frozen=True)
class ObjectivePrefs:
    last_objective: str = "all"
    top3_only: bool = False
    objective_switches: int = 0
    top1_picks: int = 0
    reset_to_all_count: int = 0
    counts_by_objective: dict[str, int] | None = None
    ttfa_ms_samples: tuple[float, ...] = ()

    def median_ttfa_ms(self) -> float | None:
        if not self.ttfa_ms_samples:
            return None
        s = sorted(self.ttfa_ms_samples)
        mid = len(s) // 2
        if len(s) % 2 == 1:
            return s[mid]
        return 0.5 * (s[mid - 1] + s[mid])


def _validate_objective_id(objective_id: str) -> str:
    oid = str(objective_id or "").strip().lower()
    if not OBJ_ID_RE.match(oid) or oid not in VALID_OBJECTIVE_IDS:
        raise ValueError(f"objective_id inválido: {objective_id!r}")
    return oid


def _extract_spec_tokens(spec: Any) -> set[str]:
    parts: list[str] = []
    for attr in ("id", "archetype", "species_name", "tagline", "binomial", "kingdom", "family", "order"):
        val = getattr(spec, attr, None)
        if val:
            parts.append(_fold_text(val))
    for seq_attr in ("domains", "modules", "tags"):
        val = getattr(spec, seq_attr, None)
        if isinstance(val, str):
            parts.append(_fold_text(val))
        elif isinstance(val, (list, tuple, set)):
            for item in val:
                if item:
                    parts.append(_fold_text(item))
    joined = " ".join(parts)
    return set(re.findall(r"[a-z0-9]{2,}", joined))


def _lexical_score(tokens: set[str], keywords: tuple[str, ...]) -> float:
    if not tokens or not keywords:
        return 0.0
    hits = 0.0
    for kw in keywords:
        if len(kw) < 4:
            if kw in tokens:
                hits += 1.0
        else:
            if any(tok == kw or tok.startswith(kw) or (len(kw) >= 6 and kw in tok) for tok in tokens):
                hits += 1.0
    # Saturação logarítmica: 3+ termos fortes já saturam ~1.0
    return min(1.0, math.log1p(hits) / math.log1p(3.0))


def _knob_score(knobs_raw: Mapping[str, Any] | None, weights: Mapping[str, float]) -> float:
    """Correlação centrada (Pearson clipped) + proximidade (1 - RMSE) para evitar compressão em [0,1]^8."""
    if not knobs_raw or not weights:
        return 0.0
    v_vec: list[float] = []
    w_vec: list[float] = []
    for k in KNOB_KEYS:
        w = max(0.0, min(1.0, float(weights.get(k, 0.0))))
        raw_v = knobs_raw.get(k, 0.0)
        try:
            v = max(0.0, min(1.0, float(raw_v) / 100.0))
        except (TypeError, ValueError):
            v = 0.0
        v_vec.append(v)
        w_vec.append(w)

    if max(v_vec) <= 1e-9 or max(w_vec) <= 1e-9:
        return 0.0

    n = float(len(KNOB_KEYS))
    mean_v = sum(v_vec) / n
    mean_w = sum(w_vec) / n
    dv = [a - mean_v for a in v_vec]
    dw = [b - mean_w for b in w_vec]
    norm_dv = math.sqrt(sum(x * x for x in dv))
    norm_dw = math.sqrt(sum(x * x for x in dw))

    rmse = math.sqrt(sum((a - b) * (a - b) for a, b in zip(v_vec, w_vec)) / n)
    proximity = max(0.0, min(1.0, 1.0 - rmse))

    if norm_dv <= 1e-9 or norm_dw <= 1e-9:
        return max(0.0, min(1.0, 0.60 * proximity))

    pearson = sum(x * y for x, y in zip(dv, dw)) / (norm_dv * norm_dw)
    corr_pos = max(0.0, min(1.0, pearson))
    return max(0.0, min(1.0, 0.80 * corr_pos + 0.20 * proximity))


def _telemetry_score(taxon_id: str, telemetry_store: Any | None) -> float:
    if telemetry_store is None or not taxon_id:
        return 0.0
    getter = getattr(telemetry_store, "get_stats", None)
    if not callable(getter):
        return 0.0
    try:
        stats = getter(taxon_id)
    except Exception:
        return 0.0
    if stats is None:
        return 0.0
    try:
        wilson = float(getattr(stats, "wilson_lower_95", None) or 0.0)
    except (TypeError, ValueError):
        wilson = 0.0
    try:
        acts = max(0, int(getattr(stats, "activations", 0) or 0))
    except (TypeError, ValueError):
        acts = 0
    wilson = max(0.0, min(1.0, wilson))
    usage_bonus = min(0.35, math.log1p(acts) / 10.0)
    return max(0.0, min(1.0, 0.65 * wilson + usage_bonus))


class ObjectiveRouter:
    """Roteamento determinístico O(N*K) sem I/O nem estado global mutável."""

    def __init__(
        self,
        *,
        strict_threshold: float = DEFAULT_STRICT_THRESHOLD,
        min_results: int = DEFAULT_MIN_RESULTS,
    ) -> None:
        self.strict_threshold = max(0.0, min(1.0, float(strict_threshold)))
        self.min_results = max(1, int(min_results))

    def score_persona(
        self,
        spec: Any,
        objective_id: str,
        *,
        telemetry_store: Any | None = None,
        _tokens_cache: set[str] | None = None,
    ) -> tuple[float, float, float, float]:
        oid = _validate_objective_id(objective_id)
        if oid == "all":
            return (1.0, 1.0, 1.0, 0.0)
        obj = OBJECTIVE_MAP[oid]
        sid = str(getattr(spec, "id", "") or "").strip()
        tokens = _tokens_cache if _tokens_cache is not None else _extract_spec_tokens(spec)
        lex = _lexical_score(tokens, obj.keywords)
        knobs_raw = getattr(spec, "knobs", None)
        knb = _knob_score(knobs_raw if isinstance(knobs_raw, Mapping) else None, obj.knob_weights)
        tel = _telemetry_score(sid, telemetry_store)
        total = (W_LEXICAL * lex) + (W_KNOB * knb) + (W_TELEMETRY * tel)
        return (max(0.0, min(1.0, total)), lex, knb, tel)

    def rank_all(
        self,
        records: Sequence[Any],
        objective_id: str,
        *,
        telemetry_store: Any | None = None,
    ) -> list[RankedPersona]:
        oid = _validate_objective_id(objective_id)
        raw_items: list[tuple[float, str, Any, float, float, float]] = []
        for spec in records:
            sid = str(getattr(spec, "id", "") or "").strip()
            if not sid:
                continue
            toks = _extract_spec_tokens(spec)
            total, lex, knb, tel = self.score_persona(
                spec, oid, telemetry_store=telemetry_store, _tokens_cache=toks
            )
            raw_items.append((total, sid, spec, lex, knb, tel))
        raw_items.sort(key=lambda item: (-item[0], item[1]))
        return [
            RankedPersona(
                taxon_id=sid,
                spec=spec,
                total_score=total,
                lexical_score=lex,
                knob_score=knb,
                telemetry_score=tel,
                rank=idx + 1,
            )
            for idx, (total, sid, spec, lex, knb, tel) in enumerate(raw_items)
        ]

    def filter_for_objective(
        self,
        records: Sequence[Any],
        objective_id: str,
        *,
        top3_only: bool = False,
        telemetry_store: Any | None = None,
    ) -> FilterResult:
        oid = _validate_objective_id(objective_id)
        obj = OBJECTIVE_MAP[oid]
        total_src = len(records)
        h_base = hick_entropy_bits(total_src)
        h_obj = hick_entropy_bits(len(OBJECTIVES))
        red_pct = max(0.0, ((h_base - h_obj) / max(1e-6, h_base)) * 100.0)

        if oid == "all":
            all_ranked = tuple(
                RankedPersona(
                    taxon_id=str(getattr(s, "id", "") or ""),
                    spec=s,
                    total_score=1.0,
                    lexical_score=1.0,
                    knob_score=1.0,
                    telemetry_score=0.0,
                    rank=i + 1,
                )
                for i, s in enumerate(records)
            )
            return FilterResult(
                objective=obj,
                ranked=all_ranked,
                strict_count=len(all_ranked),
                used_fallback=False,
                total_source=total_src,
                entropy_reduction_pct=red_pct,
            )

        ranked_all = self.rank_all(records, oid, telemetry_store=telemetry_store)
        strict = [r for r in ranked_all if r.total_score >= self.strict_threshold]
        used_fallback = False
        if len(strict) < min(self.min_results, len(ranked_all)):
            chosen = ranked_all[: min(self.min_results, len(ranked_all))]
            used_fallback = True
        else:
            chosen = strict

        if top3_only:
            chosen = chosen[:3]

        return FilterResult(
            objective=obj,
            ranked=tuple(chosen),
            strict_count=len(strict),
            used_fallback=used_fallback,
            total_source=total_src,
            entropy_reduction_pct=red_pct,
        )

    def count_by_objective(
        self,
        records: Sequence[Any],
        *,
        telemetry_store: Any | None = None,
    ) -> dict[str, int]:
        counts: dict[str, int] = {"all": len(records)}
        for obj in OBJECTIVES:
            res = self.filter_for_objective(
                records, obj.id, top3_only=False, telemetry_store=telemetry_store
            )
            counts[obj.id] = len(res.ranked)
        return counts


class ObjectivePrefsStore:
    """Persistência JSON atômica (0o600, fsync + os.replace) com quarentena contra corrupção."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else (Path.home() / ".synth_prompt" / "objective_prefs.json")
        self._lock = threading.RLock()
        self._state = self._load_unlocked()

    @staticmethod
    def _default_dict() -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "last_objective": "all",
            "top3_only": False,
            "objective_switches": 0,
            "top1_picks": 0,
            "reset_to_all_count": 0,
            "counts_by_objective": {o.id: 0 for o in OBJECTIVES},
            "ttfa_ms_samples": [],
        }

    def _quarantine_corrupt_unlocked(self) -> None:
        if not self.path.exists():
            return
        try:
            bak = self.path.with_name(f"{self.path.name}.corrupt.{int(time.time() * 1000)}")
            os.replace(self.path, bak)
        except OSError:
            pass

    @staticmethod
    def _clamp_int(val: Any) -> int:
        try:
            return max(0, min(MAX_COUNTER, int(val)))
        except (TypeError, ValueError):
            return 0

    def _load_unlocked(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._default_dict()
        try:
            st = self.path.stat()
            if st.st_size > MAX_PREFS_BYTES:
                self._quarantine_corrupt_unlocked()
                return self._default_dict()
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
                self._quarantine_corrupt_unlocked()
                return self._default_dict()

            last_obj = str(raw.get("last_objective", "all")).strip().lower()
            if last_obj not in VALID_OBJECTIVE_IDS:
                last_obj = "all"

            counts_in = raw.get("counts_by_objective")
            counts_out = {o.id: 0 for o in OBJECTIVES}
            if isinstance(counts_in, dict):
                for o in OBJECTIVES:
                    counts_out[o.id] = self._clamp_int(counts_in.get(o.id, 0))

            samples_out: list[float] = []
            samples_in = raw.get("ttfa_ms_samples")
            if isinstance(samples_in, list):
                for x in samples_in[-MAX_TTFA_SAMPLES:]:
                    try:
                        fx = float(x)
                        if math.isfinite(fx) and 0.0 <= fx <= 600_000.0:
                            samples_out.append(round(fx, 2))
                    except (TypeError, ValueError):
                        continue

            return {
                "schema_version": SCHEMA_VERSION,
                "last_objective": last_obj,
                "top3_only": bool(raw.get("top3_only", False)),
                "objective_switches": self._clamp_int(raw.get("objective_switches", 0)),
                "top1_picks": self._clamp_int(raw.get("top1_picks", 0)),
                "reset_to_all_count": self._clamp_int(raw.get("reset_to_all_count", 0)),
                "counts_by_objective": counts_out,
                "ttfa_ms_samples": samples_out,
            }
        except (OSError, json.JSONDecodeError, ValueError, TypeError):
            self._quarantine_corrupt_unlocked()
            return self._default_dict()

    def _save_unlocked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._state, ensure_ascii=False, indent=2).encode("utf-8")
        if len(payload) > MAX_PREFS_BYTES:
            raise ValueError("Payload de preferências excede MAX_PREFS_BYTES.")
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=".objprefs_",
            suffix=".tmp",
        )
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            if not hasattr(os, "fchmod"):
                os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def snapshot(self) -> ObjectivePrefs:
        with self._lock:
            return ObjectivePrefs(
                last_objective=self._state["last_objective"],
                top3_only=bool(self._state["top3_only"]),
                objective_switches=int(self._state["objective_switches"]),
                top1_picks=int(self._state["top1_picks"]),
                reset_to_all_count=int(self._state["reset_to_all_count"]),
                counts_by_objective=dict(self._state["counts_by_objective"]),
                ttfa_ms_samples=tuple(self._state["ttfa_ms_samples"]),
            )

    def record_switch(self, next_objective: str) -> ObjectivePrefs:
        oid = _validate_objective_id(next_objective)
        with self._lock:
            prev = self._state["last_objective"]
            if prev != oid:
                self._state["objective_switches"] = min(MAX_COUNTER, self._state["objective_switches"] + 1)
                if prev != "all" and oid == "all":
                    self._state["reset_to_all_count"] = min(MAX_COUNTER, self._state["reset_to_all_count"] + 1)
                if oid in self._state["counts_by_objective"]:
                    self._state["counts_by_objective"][oid] = min(
                        MAX_COUNTER, self._state["counts_by_objective"][oid] + 1
                    )
            self._state["last_objective"] = oid
            self._save_unlocked()
            return self.snapshot()

    def set_top3_only(self, enabled: bool) -> ObjectivePrefs:
        with self._lock:
            self._state["top3_only"] = bool(enabled)
            self._save_unlocked()
            return self.snapshot()

    def record_top1_pick(self, ttfa_ms: float | None = None) -> ObjectivePrefs:
        with self._lock:
            self._state["top1_picks"] = min(MAX_COUNTER, self._state["top1_picks"] + 1)
            if ttfa_ms is not None and math.isfinite(ttfa_ms) and 0.0 <= ttfa_ms <= 600_000.0:
                arr = list(self._state["ttfa_ms_samples"])
                arr.append(round(float(ttfa_ms), 2))
                self._state["ttfa_ms_samples"] = arr[-MAX_TTFA_SAMPLES:]
            self._save_unlocked()
            return self.snapshot()


_GLOBAL_STORE: ObjectivePrefsStore | None = None
_GLOBAL_STORE_LOCK = threading.Lock()


def get_objective_prefs_store() -> ObjectivePrefsStore:
    global _GLOBAL_STORE
    with _GLOBAL_STORE_LOCK:
        if _GLOBAL_STORE is None:
            _GLOBAL_STORE = ObjectivePrefsStore()
        return _GLOBAL_STORE
