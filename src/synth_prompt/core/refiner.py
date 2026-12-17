from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

VAGUE_TERMS: dict[str, str] = {
    "melhorar": "especifique a métrica-alvo (ex.: latência p95, contraste WCAG, linhas removidas)",
    "otimizar": "defina o gargalo medido e o limiar de aceite",
    "bonito": "defina paleta hex, espaçamento e contraste mínimo",
    "rápido": "informe o orçamento de tempo (ex.: p95 < 10 ms)",
    "completo": "liste os entregáveis exatos e o que fica fora de escopo",
    "tudo": "enumere a allowlist de arquivos permitidos",
}


@dataclass(frozen=True)
class RefineOptions:
    env_id: str | None = None
    delivery_id: str = "py_atomic_patch"
    tech_stack: tuple[str, ...] = ()
    backup_generator: bool = True
    idempotent: bool = True
    verify_gate: bool = True
    anti_theater: bool = True


def refine_seed_local(seed: str, opts: RefineOptions, registry: dict[str, Any]) -> dict[str, Any]:
    text = re.sub(r"\s+", " ", seed.strip())
    findings: list[dict[str, str]] = []
    applied: list[str] = []
    effective_delivery = opts.delivery_id
    score = 100

    # 1) Gate obrigatório de ambiente
    envs = registry.get("environments", {})
    if not opts.env_id or opts.env_id not in envs:
        score -= 35
        findings.append({"code": "NO_ENV", "sev": "BLOCK", "msg": "Selecione um ambiente antes de compilar."})
    else:
        env = envs[opts.env_id]
        if opts.env_id == "linux_wayland" and re.search(r"\bxclip\b", text, re.I):
            text = re.sub(r"\bxclip\b", "wl-copy", text, flags=re.I)
            applied.append("Auto-fix: xclip -> wl-copy (Wayland)")
            findings.append({"code": "WAYLAND_XCLIP", "sev": "WARN", "msg": "xclip substituído por wl-copy."})

    # 2) Regras declarativas de conflito Ambiente x Entrega
    for rule in registry.get("conflict_rules", []):
        if opts.env_id in rule.get("when_env", []) and effective_delivery in rule.get("when_delivery", []):
            fix = rule.get("fix_delivery")
            if fix:
                applied.append(f"Auto-swap entrega: {effective_delivery} -> {fix}")
                effective_delivery = fix
                findings.append({"code": rule["id"], "sev": "WARN", "msg": f"{rule['msg']} (trocado para {fix})"})
            else:
                score -= 20
                findings.append({"code": rule["id"], "sev": rule["severity"], "msg": rule["msg"]})

    # 3) Linter de termos vagos
    low = text.lower()
    for term, tip in VAGUE_TERMS.items():
        if re.search(rf"\b{re.escape(term)}\b", low):
            score -= 6
            findings.append({"code": f"VAGUE:{term}", "sev": "WARN", "msg": f"'{term}': {tip}."})

    # 4) Síntese determinística de contratos
    blocks = [f"ALVO: {text or '[PREENCHER — arquivo/módulo e comportamento esperado]'}"]
    if not text:
        score -= 30
        findings.append({"code": "EMPTY_SEED", "sev": "BLOCK", "msg": "Micro-seed vazia."})

    if opts.tech_stack:
        stack_map = registry.get("tech_stack", {})
        locks = [f"{stack_map[k]['label']} ({stack_map[k]['lock']})" for k in opts.tech_stack if k in stack_map]
        if locks:
            blocks.append("STACK_LOCK: " + " | ".join(locks))
            applied.append(f"Injetado STACK_LOCK ({len(locks)} techs)")

    blocks.append("FORA_DE_ESCOPO: não alterar arquivos fora da lista; não adicionar dependências sem aprovação.")
    if opts.backup_generator:
        checksum = envs[opts.env_id]["checksum"] if opts.env_id in envs else "sha256"
        blocks.append(f"BACKUP_OBRIGATORIO: snapshot .backups/<tag>_<ts> + MANIFEST ({checksum}) + comando de rollback em 1 linha.")
        applied.append("Injetado BACKUP_OBRIGATORIO")
    if opts.idempotent:
        blocks.append("IDEMPOTENCIA: validar âncora única (count==1), escrita atômica (tmp+fsync+rename) e --dry-run.")
        applied.append("Injetado IDEMPOTENCIA")
    if opts.verify_gate:
        blocks.append("VERIFICACAO: incluir teste/sintaxe local e reportar exit code real + resumo do diff.")
        applied.append("Injetado VERIFICACAO")
    if opts.anti_theater:
        blocks.append("FRONTEIRA_EPISTEMICA: não inventar URLs, versões, benchmarks ou linhas de arquivos não lidos.")
        applied.append("Injetado FRONTEIRA_EPISTEMICA")

    # Só bloqueia se sobrar erro BLOCK não resolvido
    blocked = any(f["sev"] == "BLOCK" for f in findings)
    return {
        "score": max(0, score),
        "blocked": blocked,
        "effective_delivery": effective_delivery,
        "findings": findings,
        "applied": applied,
        "refined": "\n".join(blocks),
    }
