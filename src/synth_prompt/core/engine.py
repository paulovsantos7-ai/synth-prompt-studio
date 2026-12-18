import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from synth_prompt.config import DATA_DIR, REGISTRY_OVERRIDE_FILE

DEFAULT_SEED_PLACEHOLDER = "[INSIRA SUA IDEIA OU PROBLEMA EM POUCAS PALAVRAS]"
DICT_MERGE_KEYS = (
    "models",
    "themes",
    "quick_presets",
    "implementation_types",
    "environments",
    "delivery_modes",
    "tech_stack",
)
LIST_ID_MERGE_KEYS = ("conflict_rules",)

TEAM_MODES: dict[str, dict[str, str]] = {
    "handoff": {
        "label": "Handoff Sequencial",
        "directive": (
            "Execute os papéis em sequência estrita. Cada membro entrega uma seção objetiva "
            "passando decisões, parâmetros e restrições ao próximo, culminando no Juiz Final (Usuário)."
        ),
    },
    "parallel": {
        "label": "Painel Paralelo",
        "directive": (
            "Execute cada papel de forma independente em paralelo, compare convergências e "
            "divergências em tabela curta e sintetize a decisão ótima para o Juiz Final (Usuário)."
        ),
    },
    "red_team": {
        "label": "Conselho Red-Team",
        "directive": (
            "Ciclo obrigatório: (1) proposta inicial, (2) ataque implacável apontando falhas e "
            "alternativas superiores, (3) defesa/refinamento com evidência e (4) decisão final ao Usuário."
        ),
    },
}


@dataclass(frozen=True)
class PromptConfig:
    seed: str
    explore_exploit: int
    brutalism: int
    rigor: int
    density: int
    agent_ids: tuple[str, ...]
    phrase_ids: tuple[str, ...]
    style: str | None = None
    model_name: str | None = None
    theme_name: str | None = None
    implementation_type: str | None = None
    work_mode: str = "team"
    team_mode: str = "handoff"
    custom_roles: tuple[tuple[str, str], ...] = ()
    audit_enabled: bool = False
    audit_phases: tuple[str, ...] = ()
    audit_rules: tuple[str, ...] = ()
    audit_depth: str = "padrao"
    extra_blocks: tuple[str, ...] = ()
    persona_knobs: tuple[tuple[str, int], ...] = ()
    operator_intent: str = ""
    xclip_diagnostics: bool = False


def _merge_list_by_id(base: list[Any], override: list[Any]) -> list[Any]:
    """Mescla listas de objetos pelo campo 'id', preservando regras built-in."""
    merged: list[Any] = [dict(item) if isinstance(item, dict) else item for item in base]
    index_by_id: dict[str, int] = {
        str(item["id"]): idx
        for idx, item in enumerate(merged)
        if isinstance(item, dict) and item.get("id")
    }
    for item in override:
        if isinstance(item, dict) and item.get("id"):
            rid = str(item["id"])
            if rid in index_by_id:
                merged[index_by_id[rid]] = dict(item)
            else:
                index_by_id[rid] = len(merged)
                merged.append(dict(item))
        else:
            merged.append(item)
    return merged


def validate_additive_schema(
    registry: dict[str, Any],
    require_all: bool = False,
) -> list[str]:
    """Valida integridade estrutural e referencial do schema aditivo (stdlib pura)."""
    errors: list[str] = []
    additive_keys = ("environments", "delivery_modes", "tech_stack", "conflict_rules")
    if require_all:
        for key in additive_keys:
            if key not in registry:
                errors.append(f"Chave aditiva obrigatória ausente: {key}")

    envs = registry.get("environments")
    deliveries = registry.get("delivery_modes")
    techs = registry.get("tech_stack")
    rules = registry.get("conflict_rules")

    valid_deliveries = set(deliveries.keys()) if isinstance(deliveries, dict) else set()
    valid_envs = set(envs.keys()) if isinstance(envs, dict) else set()
    valid_techs = set(techs.keys()) if isinstance(techs, dict) else set()

    if deliveries is not None:
        if not isinstance(deliveries, dict):
            errors.append("delivery_modes deve ser um objeto JSON.")
        else:
            for did, d in deliveries.items():
                if not isinstance(d, dict):
                    errors.append(f"delivery_modes.{did} deve ser um objeto.")
                    continue
                for req in ("label", "tier", "requires_backup", "hint"):
                    if req not in d:
                        errors.append(f"delivery_modes.{did} sem campo '{req}'.")
                if d.get("tier") not in ("A", "B", "C", "D"):
                    errors.append(f"delivery_modes.{did} tier inválido: {d.get('tier')!r}.")
                if not isinstance(d.get("requires_backup"), bool):
                    errors.append(f"delivery_modes.{did}.requires_backup deve ser booleano.")

    if envs is not None:
        if not isinstance(envs, dict):
            errors.append("environments deve ser um objeto JSON.")
        else:
            req_env = (
                "label",
                "shell",
                "clipboard",
                "heredoc_syntax",
                "checksum",
                "path_style",
                "default_delivery",
                "supports_deliveries",
                "directive",
            )
            for eid, e in envs.items():
                if not isinstance(e, dict):
                    errors.append(f"environments.{eid} deve ser um objeto.")
                    continue
                for req in req_env:
                    if req not in e:
                        errors.append(f"environments.{eid} sem campo '{req}'.")
                if e.get("shell") not in ("bash", "zsh", "sh", "pwsh", "fish"):
                    errors.append(f"environments.{eid} shell inválido: {e.get('shell')!r}.")
                if e.get("path_style") not in ("posix", "windows"):
                    errors.append(f"environments.{eid} path_style inválido: {e.get('path_style')!r}.")
                sup = e.get("supports_deliveries")
                if not isinstance(sup, list) or not sup:
                    errors.append(f"environments.{eid}.supports_deliveries deve ser lista não vazia.")
                    sup_set: set[str] = set()
                else:
                    sup_set = set(sup)
                    if isinstance(deliveries, dict):
                        for d_ref in sup:
                            if d_ref not in valid_deliveries:
                                errors.append(f"environments.{eid} referencia delivery desconhecido: {d_ref}.")
                dd = e.get("default_delivery")
                if isinstance(deliveries, dict) and dd not in valid_deliveries:
                    errors.append(f"environments.{eid}.default_delivery desconhecido: {dd}.")
                if sup_set and dd not in sup_set:
                    errors.append(f"environments.{eid}.default_delivery '{dd}' ausente em supports_deliveries.")

    if techs is not None:
        if not isinstance(techs, dict):
            errors.append("tech_stack deve ser um objeto JSON.")
        else:
            for tid, t in techs.items():
                if not isinstance(t, dict):
                    errors.append(f"tech_stack.{tid} deve ser um objeto.")
                    continue
                for req in ("group", "label", "lock"):
                    if req not in t:
                        errors.append(f"tech_stack.{tid} sem campo '{req}'.")

    if rules is not None:
        if not isinstance(rules, list):
            errors.append("conflict_rules deve ser uma lista JSON.")
        else:
            seen_ids: set[str] = set()
            for idx, r in enumerate(rules):
                if not isinstance(r, dict):
                    errors.append(f"conflict_rules[{idx}] deve ser um objeto.")
                    continue
                rid = r.get("id")
                if not isinstance(rid, str) or not re.match(r"^[a-z0-9_]+$", rid):
                    errors.append(f"conflict_rules[{idx}] id inválido: {rid!r}.")
                    rid = f"idx_{idx}"
                elif rid in seen_ids:
                    errors.append(f"conflict_rules id duplicado: {rid}.")
                else:
                    seen_ids.add(rid)
                if r.get("severity") not in ("WARN", "BLOCK"):
                    errors.append(f"conflict_rules.{rid} severity inválido: {r.get('severity')!r}.")
                if not isinstance(r.get("msg"), str) or not r.get("msg", "").strip():
                    errors.append(f"conflict_rules.{rid} sem campo 'msg'.")
                for e_ref in r.get("when_env", []):
                    if isinstance(envs, dict) and e_ref not in valid_envs:
                        errors.append(f"conflict_rules.{rid} referencia env desconhecido: {e_ref}.")
                for d_ref in r.get("when_delivery", []):
                    if isinstance(deliveries, dict) and d_ref not in valid_deliveries:
                        errors.append(f"conflict_rules.{rid} referencia delivery desconhecido: {d_ref}.")
                for t_ref in r.get("when_tech", []):
                    if isinstance(techs, dict) and t_ref not in valid_techs:
                        errors.append(f"conflict_rules.{rid} referencia tech desconhecida: {t_ref}.")
                fix_d = r.get("fix_delivery")
                if fix_d is not None and isinstance(deliveries, dict) and fix_d not in valid_deliveries:
                    errors.append(f"conflict_rules.{rid}.fix_delivery desconhecido: {fix_d}.")
                pat = r.get("when_text_regex")
                if pat is not None:
                    try:
                        re.compile(pat)
                    except re.error as exc:
                        errors.append(f"conflict_rules.{rid} regex inválida: {exc}.")
                frep = r.get("fix_replace")
                if frep is not None:
                    if not isinstance(frep, list) or len(frep) != 2 or not all(isinstance(x, str) for x in frep):
                        errors.append(f"conflict_rules.{rid}.fix_replace deve ser [pattern, replacement].")
                    else:
                        try:
                            re.compile(frep[0])
                        except re.error as exc:
                            errors.append(f"conflict_rules.{rid}.fix_replace regex inválida: {exc}.")

    return errors


def _clamp_pct(value: int) -> int:
    return max(0, min(100, int(value)))


def load_registry(
    base_path: Path | None = None,
    override_path: Path | None = None,
) -> dict[str, Any]:
    src_base = base_path or (DATA_DIR / "registry.json")
    registry: dict[str, Any] = json.loads(src_base.read_text(encoding="utf-8"))

    src_override = REGISTRY_OVERRIDE_FILE if override_path is None else override_path
    if src_override and src_override.exists():
        override = json.loads(src_override.read_text(encoding="utf-8"))
        if not isinstance(override, dict):
            raise ValueError(f"Override inválido (esperado objeto JSON): {src_override}")
        for key, value in override.items():
            if (
                key in DICT_MERGE_KEYS
                and isinstance(value, dict)
                and isinstance(registry.get(key), dict)
            ):
                registry[key] = {**registry[key], **value}
            elif (
                key in LIST_ID_MERGE_KEYS
                and isinstance(value, list)
                and isinstance(registry.get(key), list)
            ):
                registry[key] = _merge_list_by_id(registry[key], value)
            else:
                registry[key] = value
    return registry


def _calibration_rules(
    explore_exploit: int,
    brutalism: int,
    rigor: int,
    density: int,
) -> tuple[str, str, str, str]:
    ee = _clamp_pct(explore_exploit)
    br = _clamp_pct(brutalism)
    rg = _clamp_pct(rigor)
    dn = _clamp_pct(density)

    if ee <= 30:
        ee_mode = (
            f"ALTA EXPLORAÇÃO ({ee}% Exploit / {100 - ee}% Explore): "
            "Expanda o espaço de soluções. Apresente 3 abordagens distintas "
            "(1 não convencional) antes de convergir."
        )
    elif ee <= 70:
        ee_mode = (
            f"HÍBRIDO EXPLORATION⇄EXPLOITATION ({ee}% Exploit): "
            "Mapeie alternativas superiores, elimine opções subótimas "
            f"e concentre {ee}% na solução vencedora."
        )
    else:
        ee_mode = (
            f"EXPLOITATION MÁXIMO ({ee}% Execução): "
            "Convergência imediata. Entregue a solução ótima única pronta para produção."
        )

    if br >= 75:
        tone_rule = (
            f"BRUTALISMO EXTREMO ({br}%): Corte 100% de introduções, teoria básica e resumos. "
            "Priorize conteúdo verificável e pertinente ao objetivo; código somente quando necessário."
        )
    elif br >= 40:
        tone_rule = (
            f"DIRETO FUNCIONAL ({br}%): Comunicação cirúrgica. "
            "Justifique decisões em 1 frase técnica por escolha; priorize artefatos executáveis."
        )
    else:
        tone_rule = (
            f"EXPLORATÓRIO ESTRUTURADO ({br}%): Combine clareza conceitual e implementação rigorosa."
        )

    if rg >= 70:
        rigor_rule = (
            f"RIGOR CRÍTICO ELEVADO ({rg}%): Trate toda suposição como suspeita. "
            "Inclua modos de falha, limites de escala, complexidade e critérios de refutação."
        )
    elif rg >= 35:
        rigor_rule = (
            f"RIGOR EQUILIBRADO ({rg}%): Aponte os principais riscos técnicos e pré-requisitos críticos."
        )
    else:
        rigor_rule = f"RIGOR ÁGIL ({rg}%): Foque em prototipação validando apenas bloqueadores críticos."

    if dn >= 70:
        density_rule = (
            f"DENSIDADE MÁXIMA ({dn}%): Entrega completa conforme o objetivo e contrato aplicáveis."
        )
    elif dn >= 35:
        density_rule = (
            f"DENSIDADE MODULAR ({dn}%): Núcleo funcional completo e contratos claros de extensão."
        )
    else:
        density_rule = f"DENSIDADE CIRÚRGICA ({dn}%): Menor conjunto mínimo de comandos/código."

    return ee_mode, tone_rule, rigor_rule, density_rule


def _resolve_model(cfg: PromptConfig, models: dict[str, dict[str, str]]) -> tuple[str, str, str]:
    if cfg.model_name and cfg.model_name in models:
        entry = models[cfg.model_name]
        style = cfg.style or entry.get("style", "markdown")
        return cfg.model_name, style, entry.get("directive", "")

    resolved_style = cfg.style or "markdown"
    for name, entry in models.items():
        if entry.get("style") == resolved_style:
            return name, resolved_style, entry.get("directive", "")

    return resolved_style, resolved_style, "Priorize precisão técnica e entrega verificável."


def _resolve_theme(cfg: PromptConfig, themes: dict[str, dict[str, str]]) -> tuple[str, dict[str, str]]:
    if cfg.theme_name == "Automático (persona)":
        return "Persona", {"deliverables": "Entregue o resultado pertinente à diretiva e ao objetivo selecionados.", "constraints": "Não invente fatos; explicite incertezas e respeite o formato solicitado."}
    if cfg.theme_name and cfg.theme_name in themes:
        return cfg.theme_name, themes[cfg.theme_name]
    if themes:
        first_key = next(iter(themes))
        return first_key, themes[first_key]
    return "Geral", {
        "deliverables": "Artefato completo e reproduzível.",
        "constraints": "Zero placeholders; explicitar dependências e erros.",
    }


def _resolve_impl_type(
    cfg: PromptConfig,
    impl_types: dict[str, dict[str, str]],
) -> tuple[str, str]:
    if cfg.implementation_type == "__persona__":
        return "Conforme objetivo", ""
    if cfg.implementation_type and cfg.implementation_type in impl_types:
        entry = impl_types[cfg.implementation_type]
        return entry.get("label", cfg.implementation_type), entry.get("hint", "")
    if impl_types:
        first = next(iter(impl_types.values()))
        return first.get("label", "Geral"), first.get("hint", "")
    return "Código & Arquitetura", ""


def _active_agents(cfg: PromptConfig, registry: dict[str, Any]) -> list[dict[str, str]]:
    by_id = {a["id"]: a for a in registry.get("agents", [])}
    ordered: list[dict[str, str]] = [by_id[aid] for aid in cfg.agent_ids if aid in by_id]
    for name, mission in cfg.custom_roles:
        clean_name = name.strip()
        clean_mission = mission.strip()
        if clean_name and clean_mission:
            ordered.append(
                {
                    "id": f"custom_{clean_name.lower().replace(' ', '_')}",
                    "name": clean_name,
                    "tag": "CUSTOM",
                    "mission": clean_mission,
                }
            )

    if cfg.work_mode == "solo" and ordered:
        return [ordered[0]]

    if ordered:
        return [
            *ordered,
            {
                "name": "Juiz Final (Usuário)",
                "tag": "JUDGE",
                "mission": "Avaliar utilidade real, estética técnica e valor prático final.",
            },
        ]
    return [
        {
            "name": "Engenheiro Sênior Único",
            "tag": "FALLBACK",
            "mission": "Executar diretamente com máximo pragmatismo.",
        }
    ]


def _active_phrases(cfg: PromptConfig, registry: dict[str, Any]) -> list[str]:
    selected = [p["text"] for p in registry.get("power_phrases", []) if p["id"] in cfg.phrase_ids]
    return selected or ["Priorize precisão técnica verificável."]


def _active_extras(cfg: PromptConfig, registry: dict[str, Any]) -> list[dict[str, str]]:
    return [e for e in registry.get("extra_blocks", []) if e["id"] in cfg.extra_blocks]


def _build_audit_spec(cfg: PromptConfig, registry: dict[str, Any]) -> dict[str, Any] | None:
    if not cfg.audit_enabled:
        return None
    proto = registry.get("audit_protocol", {})
    all_phases = proto.get("phases", [])
    all_rules = proto.get("rules", [])
    depths = proto.get("depths", {})

    phases = (
        [p for p in all_phases if p["id"] in cfg.audit_phases]
        if cfg.audit_phases
        else list(all_phases)
    )
    rules = (
        [r for r in all_rules if r["id"] in cfg.audit_rules]
        if cfg.audit_rules
        else list(all_rules)
    )
    depth_entry = depths.get(cfg.audit_depth) or depths.get("padrao") or {
        "label": "Padrão (Produção)",
        "directive": "Execute todas as fases antes da implementação.",
    }
    return {
        "depth_label": depth_entry["label"],
        "depth_directive": depth_entry["directive"],
        "phases": phases,
        "rules": rules,
    }


def _agent_header_line(cfg: PromptConfig) -> str:
    if cfg.work_mode == "solo":
        return "ATUAÇÃO PRINCIPAL (MODO SOLO)"
    tm = TEAM_MODES.get(cfg.team_mode, TEAM_MODES["handoff"])
    return f"EQUIPE MULTI-AGENTE // {tm['label'].upper()} — {tm['directive']}"


def _persona_operators(knobs: dict[str, int]) -> list[tuple[str, str]]:
    # Each axis has four operational levels; the active objective supplies context.
    rules = {
        "rigor": ("Distinga fatos de suposições.", "Verifique afirmações centrais.", "Exija evidências e critérios de refutação.", "Teste hipóteses concorrentes, evidências contrárias e limites de confiança."),
        "listas": ("Use prosa ou listas conforme necessário.", "Organize pontos independentes em listas.", "Agrupe itens em listas hierárquicas.", "Use listas estruturadas para resultados enumeráveis; preserve formatos exigidos."),
        "densidade": ("Entregue primeiro a conclusão essencial.", "Inclua apenas detalhes decisivos.", "Inclua evidências, contexto e detalhes relevantes.", "Cubra detalhes relevantes e exceções sem redundância."),
        "critica": ("Revise erros evidentes.", "Questione premissas relevantes.", "Teste alternativas e contraexemplos.", "Procure ativamente falsos positivos, vieses e contraexemplos próprios da tarefa."),
        "pragmatismo": ("Explique os princípios pertinentes.", "Apresente método aplicável.", "Entregue resultados utilizáveis e passos concretos.", "Priorize o artefato ou resultado final; código apenas se solicitado ou necessário."),
        "criatividade": ("Prefira métodos consolidados.", "Considere alternativas conhecidas.", "Explore analogias e métodos de outras áreas quando úteis.", "Explore primeiros princípios e alternativas originais, sem inventar evidências."),
        "seguranca": ("Observe riscos básicos.", "Identifique riscos pertinentes.", "Proponha mitigação proporcional aos riscos da tarefa.", "Examine ameaças, privacidade e modos de falha pertinentes; não imponha STRIDE fora de contexto."),
        "profundidade": ("Restrinja-se ao núcleo do objetivo.", "Inclua fundamentos relevantes.", "Examine casos-limite pertinentes.", "Explore limites do conhecimento e casos-limite relevantes, distinguindo especulação de fatos."),
    }
    return [(key, f"{v}%: {levels[min(v // 25, 3)]}")
            for key, levels in rules.items() if key in knobs
            for v in [_clamp_pct(knobs[key])]]


@dataclass(frozen=True)
class SemanticIR:
    objective: str
    taxon: str
    operators: tuple[tuple[str, str], ...]
    exploration: str
    tone: str
    deliverables: str
    precedence: str


_TAXON_RULES = {
    "Analysta evidens": (
        "Veredito na primeira linha; fatos, hipóteses, critérios comparativos e incertezas.",
        "Teste vieses de confirmação, causalidade e evidências refutadoras.",
    ),
    "Extractor imaginis & nominum": (
        "Listas separadas de entidades, microtextos, contexto visual e consultas de verificação; marque texto ilegível.",
        "Verifique ambiguidades de OCR, caracteres semelhantes e identificações falsas.",
    ),
    "Destructor mundorum": (
        "Listas de consultas acionáveis, fontes primárias, lacunas e métodos de verificação.",
        "Verifique proveniência, independência das fontes e falsos positivos.",
    ),
}


def resolve_persona(cfg: PromptConfig, objective: str) -> SemanticIR:
    knobs = dict(cfg.persona_knobs)
    knobs.setdefault("rigor", cfg.rigor)
    knobs.setdefault("densidade", cfg.density)
    # Remove only the generated summary, not arbitrary user context.
    objective = re.sub(r"(?:^| \| )KNOBS\[(?:[^\]\n]*)\](?= \| |$)", "", objective, count=1)
    match = re.match(r"^\[ARQUÉTIPO: [^\]\n]+? \| TÁXON: ([^\]\n]+)\]", objective)
    taxon = match.group(1) if match else ""
    profile = _TAXON_RULES.get(taxon)
    operators = _persona_operators(knobs)
    if profile and _clamp_pct(knobs.get("critica", 0)) >= 75:
        operators = [(k, v + " " + profile[1] if k == "critica" else v) for k, v in operators]
    ee = _clamp_pct(cfg.explore_exploit)
    br = _clamp_pct(cfg.brutalism)
    exploration = f"{ee}% Exploit: Equilibre alternativas e execução conforme a tarefa; não force alternativas quando o objetivo exigir uma resposta única."
    tone = f"{br}%: Reduza preâmbulos e redundâncias proporcionalmente; preserve explicações, evidências e formatos exigidos."
    return SemanticIR(
        objective, taxon, tuple(operators), exploration, tone,
        profile[0] if profile else "Entregue o resultado pertinente à diretiva e ao objetivo selecionados.",
        "Respeite restrições de segurança e integridade factual; requisitos explícitos da tarefa prevalecem sobre preferências de formato e estilo. A diretiva taxonômica orienta o método; knobs calibram sua execução. Não invente requisitos nem imponha código.",
    )


def compile_prompt(cfg: PromptConfig, registry: dict[str, Any] | None = None) -> str:
    reg = registry if registry is not None else load_registry()
    seed_clean = cfg.seed.strip() or DEFAULT_SEED_PLACEHOLDER

    model_label, style, model_directive = _resolve_model(cfg, reg.get("models", {}))
    theme_label, theme_cfg = _resolve_theme(cfg, reg.get("themes", {}))
    impl_label, impl_hint = _resolve_impl_type(cfg, reg.get("implementation_types", {}))
    persona_knobs = dict(cfg.persona_knobs)
    ee_mode, tone_rule, rigor_rule, density_rule = _calibration_rules(
        cfg.explore_exploit,
        cfg.brutalism,
        persona_knobs.get("rigor", cfg.rigor),
        persona_knobs.get("densidade", cfg.density),
    )
    ir = resolve_persona(cfg, seed_clean) if cfg.theme_name == "Automático (persona)" else None
    operators = list(ir.operators) if ir else []
    if ir:
        seed_clean, ee_mode, tone_rule = ir.objective, ir.exploration, ir.tone
    if cfg.operator_intent.strip():
        seed_clean = ("TAREFA EXPLÍCITA DO OPERADOR (prioridade sobre preferências de estilo):\n"
                      + cfg.operator_intent + "\n\nDIRETRIZES DA PERSONA E CONTEXTO:\n" + seed_clean)
    if operators:
        semantic = dict(operators)
        rigor_rule = semantic.get("rigor", rigor_rule)
        density_rule = semantic.get("densidade", density_rule)
    extra_ops = [(k, v) for k, v in operators if k not in ("rigor", "densidade")]
    ops_xml = "".join(f"    <operator axis={quoteattr(k)}>{escape(v)}</operator>\n" for k, v in extra_ops)
    ops_text = "".join(f"- {k}: {v}\n" for k, v in extra_ops)
    agents = _active_agents(cfg, reg)
    if cfg.theme_name == "Automático (persona)":
        model_directive = ir.precedence if ir else model_directive
        if not cfg.agent_ids and not cfg.custom_roles:
            agents = [{"name": "Persona ativa", "tag": "PERSONA", "mission": "Execute a diretiva e o objetivo selecionados."}]
    phrases = _active_phrases(cfg, reg)
    extras = _active_extras(cfg, reg)
    audit = _build_audit_spec(cfg, reg)
    team_meta = TEAM_MODES.get(cfg.team_mode, TEAM_MODES["handoff"])
    deliverables = ir.deliverables if ir else theme_cfg["deliverables"]
    constraints = theme_cfg["constraints"]
    if cfg.xclip_diagnostics:
        from synth_prompt.core.output_policy import XCLIP_DIRECTIVE
        constraints = f"{constraints} {XCLIP_DIRECTIVE}"
    if impl_hint:
        deliverables = f"{impl_hint} {deliverables}"

    if style == "xml":
        agent_xml = "\n".join(
            f'    <agent step="{idx}" name={quoteattr(a["name"])} tag={quoteattr(a["tag"])}>'
            f"{escape(a['mission'])}</agent>"
            for idx, a in enumerate(agents, start=1)
        )
        phrase_xml = "\n".join(f"    <directive>{escape(p)}</directive>" for p in phrases)
        audit_xml = ""
        if audit:
            phases_xml = "\n".join(
                f"      <phase name={quoteattr(p['label'])}>{escape(p['text'])}</phase>"
                for p in audit["phases"]
            )
            rules_xml = "\n".join(
                f"      <rule name={quoteattr(r['label'])}>{escape(r['text'])}</rule>"
                for r in audit["rules"]
            )
            audit_xml = (
                f"\n  <heavy_audit depth={quoteattr(audit['depth_label'])}>\n"
                f"    <directive>{escape(audit['depth_directive'])}</directive>\n"
                f"    <phases>\n{phases_xml}\n    </phases>\n"
                f"    <operational_rules>\n{rules_xml}\n    </operational_rules>\n"
                f"  </heavy_audit>\n"
            )
        extras_xml = ""
        if extras:
            ex_lines = "\n".join(
                f"    <module name={quoteattr(e['label'])}>{escape(e['text'])}</module>"
                for e in extras
            )
            extras_xml = f"\n  <additional_requirements>\n{ex_lines}\n  </additional_requirements>\n"

        coord = (
            "SOLO"
            if cfg.work_mode == "solo"
            else f"TEAM:{cfg.team_mode} — {team_meta['directive']}"
        )
        return (
            f"<meta_prompt target={quoteattr(model_label)} domain={quoteattr(theme_label)} "
            f"implementation={quoteattr(impl_label)} mode={quoteattr(cfg.work_mode)} "
            f"audit={quoteattr('on' if audit else 'off')}>\n"
            f"  <objective>\n    {escape(seed_clean)}\n  </objective>\n\n"
            f"  <calibration>\n"
            f"    <exploration_exploitation>{escape(ee_mode)}</exploration_exploitation>\n"
            f"    <brutalism>{escape(tone_rule)}</brutalism>\n"
            f"    <critical_rigor>{escape(rigor_rule)}</critical_rigor>\n"
            f"    <density>{escape(density_rule)}</density>\n"
            f"{ops_xml}"
            f"    <model_directive>{escape(model_directive)}</model_directive>\n"
            f"  </calibration>\n\n"
            f"  <epistemic_agents coordination={quoteattr(coord)}>\n{agent_xml}\n  </epistemic_agents>\n"
            f"{audit_xml}"
            f"\n  <power_directives>\n{phrase_xml}\n  </power_directives>\n"
            f"{extras_xml}\n"
            f"  <output_contract>\n"
            f"    <deliverables>{escape(deliverables)}</deliverables>\n"
            f"    <hard_constraints>{escape(constraints)}</hard_constraints>\n"
            f"  </output_contract>\n"
            f"</meta_prompt>"
        )

    agent_lines = "\n".join(
        f"{idx}. **{a['name']}** [{a['tag']}]: {a['mission']}"
        for idx, a in enumerate(agents, start=1)
    )

    if style == "brutal_flat":
        phrase_lines = "\n".join(f"> {p}" for p in phrases)
        audit_flat = ""
        if audit:
            p_flat = "\n".join(f"- {p['label']}: {p['text']}" for p in audit["phases"])
            r_flat = "\n".join(f"- {r['label']}: {r['text']}" for r in audit["rules"])
            audit_flat = (
                f"\n[HEAVY AUDIT // {audit['depth_label'].upper()}]\n"
                f"{audit['depth_directive']}\n{p_flat}\n[RULES]\n{r_flat}\n"
            )
        extras_flat = ""
        if extras:
            extras_flat = "\n[EXTRAS]\n" + "\n".join(
                f"- {e['label']}: {e['text']}" for e in extras
            ) + "\n"
        return (
            f"[TARGET] {seed_clean}\n"
            f"[IMPLEMENTATION] {impl_label}\n"
            f"[DOMAIN] {theme_label}\n"
            f"[MODEL] {model_label}\n"
            f"[MODE] {ee_mode}\n"
            f"[STYLE] {tone_rule}\n"
            f"[RIGOR] {rigor_rule}\n"
            f"[DENSITY] {density_rule}\n{ops_text}\n"
            f"[{_agent_header_line(cfg)}]\n{agent_lines}\n"
            f"{audit_flat}\n"
            f"[MANDATORY DIRECTIVES]\n{phrase_lines}\n"
            f"{extras_flat}\n"
            f"[DELIVERABLES] {deliverables}\n"
            f"[CONSTRAINTS] {constraints} {model_directive}"
        )

    if style == "compact_spec":
        spec_agents = "\n".join(
            f"  {idx}. {a['name']} ({a['tag']}): {a['mission']}"
            for idx, a in enumerate(agents, start=1)
        )
        spec_phrases = "\n".join(f"  - {p}" for p in phrases)
        audit_spec = ""
        if audit:
            ap = "\n".join(f"  - {p['label']}: {p['text']}" for p in audit["phases"])
            ar = "\n".join(f"  - {r['label']}: {r['text']}" for r in audit["rules"])
            audit_spec = (
                f"HEAVY_AUDIT ({audit['depth_label']}): {audit['depth_directive']}\n"
                f"{ap}\nAUDIT_RULES:\n{ar}\n"
            )
        extras_spec = ""
        if extras:
            extras_spec = "EXTRA_BLOCKS:\n" + "\n".join(
                f"  - {e['label']}: {e['text']}" for e in extras
            ) + "\n"
        return (
            f"SPEC // {impl_label} | {theme_label} | {model_label}\n"
            f"OBJECTIVE: {seed_clean}\n"
            f"COORDINATION: {'SOLO' if cfg.work_mode == 'solo' else team_meta['label']} — "
            f"{'' if cfg.work_mode == 'solo' else team_meta['directive']}\n"
            f"PARAMS:\n"
            f"  - explore_exploit: {_clamp_pct(cfg.explore_exploit)}% -> {ee_mode}\n"
            f"  - brutalism: {_clamp_pct(cfg.brutalism)}% -> {tone_rule}\n"
            f"  - rigor: {_clamp_pct(persona_knobs.get('rigor', cfg.rigor))}% -> {rigor_rule}\n"
            f"  - density: {_clamp_pct(persona_knobs.get('densidade', cfg.density))}% -> {density_rule}\n"
            f"{ops_text}"
            f"  - directive: {model_directive}\n"
            f"AGENTS:\n{spec_agents}\n"
            f"{audit_spec}"
            f"HARD_DIRECTIVES:\n{spec_phrases}\n"
            f"{extras_spec}"
            f"DELIVERABLES: {deliverables}\n"
            f"CONSTRAINTS: {constraints}"
        )

    phrase_lines = "\n".join(f"> {p}" for p in phrases)
    audit_md = ""
    if audit:
        p_md = "\n".join(f"- **{p['label']}:** {p['text']}" for p in audit["phases"])
        r_md = "\n".join(f"- **{r['label']}:** {r['text']}" for r in audit["rules"])
        audit_md = (
            f"\n## PROTOCOLO DE AUDITORIA PESADA ({audit['depth_label'].upper()})\n"
            f"{audit['depth_directive']}\n\n"
            f"### Fases Obrigatórias\n{p_md}\n\n"
            f"### Regras Operacionais\n{r_md}\n"
        )
    extras_md = ""
    if extras:
        extras_md = "\n## MÓDULOS OBRIGATÓRIOS ADICIONAIS\n" + "\n".join(
            f"- **{e['label']}:** {e['text']}" for e in extras
        ) + "\n"

    return (
        f"# META-PROMPT // {impl_label.upper()} — {theme_label.upper()}\n\n"
        f"## 1. PROBLEMA / SEED\n{seed_clean}\n\n"
        f"## 2. CALIBRAÇÃO DE EXECUÇÃO\n"
        f"- **Eixo Explore ⇄ Exploit:** {ee_mode}\n"
        f"- **Nível Brutalista:** {tone_rule}\n"
        f"- **Rigor Crítico:** {rigor_rule}\n"
        f"- **Densidade:** {density_rule}\n"
        f"{ops_text}"
        f"- **Otimização ({model_label}):** {model_directive}\n\n"
        f"## 3. {_agent_header_line(cfg)}\n{agent_lines}\n"
        f"{audit_md}\n"
        f"## 4. DIRETRIZES DE PODER\n{phrase_lines}\n"
        f"{extras_md}\n"
        f"## 5. CONTRATO DE SAÍDA\n"
        f"- **Entregáveis:** {deliverables}\n"
        f"- **Restrições Rígidas:** {constraints}"
    )


def generate_example_prompt(
    registry: dict[str, Any],
    *,
    category: str | None = None,
    implementation_type: str | None = None,
    seed_override: str = "",
    force_audit: bool = False,
    rng: random.Random | None = None,
) -> tuple[dict[str, Any], PromptConfig]:
    picker = rng or random.Random()
    pool = list(registry.get("example_prompts", []))
    filtered = [
        ex
        for ex in pool
        if (not category or ex.get("category") == category)
        and (not implementation_type or ex.get("implementation_type") == implementation_type)
    ]
    if not filtered and category:
        filtered = [ex for ex in pool if ex.get("category") == category]
    if not filtered and implementation_type:
        filtered = [ex for ex in pool if ex.get("implementation_type") == implementation_type]
    if not filtered:
        filtered = pool

    if not filtered:
        fallback_seed = seed_override.strip() or (
            registry.get("seed_bank", [DEFAULT_SEED_PLACEHOLDER])[0]
        )
        cfg = PromptConfig(
            seed=fallback_seed,
            explore_exploit=75,
            brutalism=85,
            rigor=85,
            density=85,
            agent_ids=("arquiteto", "adversario", "integrador"),
            phrase_ids=("prior_art", "brutalist_core"),
            audit_enabled=force_audit,
        )
        return {"id": "fallback", "title": "Exemplo Dinâmico", "category": "engenharia"}, cfg

    ex = picker.choice(filtered)
    knobs = ex.get("knobs", [70, 85, 80, 85])
    audit_on = bool(force_audit or ex.get("audit_enabled", False))
    proto = registry.get("audit_protocol", {})
    all_phases = tuple(p["id"] for p in proto.get("phases", []))
    all_rules = tuple(r["id"] for r in proto.get("rules", []))

    cfg = PromptConfig(
        seed=seed_override.strip() or ex.get("seed", ""),
        explore_exploit=knobs[0],
        brutalism=knobs[1],
        rigor=100 if audit_on else knobs[2],
        density=knobs[3],
        agent_ids=tuple(ex.get("agents", ("arquiteto", "integrador"))),
        phrase_ids=tuple(ex.get("phrases", ("prior_art", "brutalist_core"))),
        model_name=ex.get("model"),
        theme_name=ex.get("theme"),
        implementation_type=ex.get("implementation_type"),
        work_mode=ex.get("work_mode", "solo"),
        team_mode=ex.get("team_mode", "handoff"),
        audit_enabled=audit_on,
        audit_phases=all_phases if audit_on else (),
        audit_rules=all_rules if audit_on else (),
        audit_depth="forense" if force_audit else ex.get("audit_depth", "padrao"),
        extra_blocks=tuple(ex.get("extras", ())),
    )
    return ex, cfg


def estimate_stats(text: str) -> tuple[int, int]:
    words = len(text.split())
    return words, int(words * 1.35)
