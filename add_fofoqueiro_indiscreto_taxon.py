#!/usr/bin/env python3
"""Instalador atômico do arquétipo Fofoqueiro indiscreto em src/synth_prompt/core/taxonomy_engine.py."""
from __future__ import annotations

import ast
import hashlib
import os
import py_compile
import shutil
import sys
import time
from pathlib import Path

ROOT = Path.cwd()
TARGET = ROOT / "src/synth_prompt/core/taxonomy_engine.py"
BACKUP_DIR = ROOT / ".patch_backups" / f"fofoqueiro_indiscreto_{time.strftime('%Y%m%d_%H%M%S')}"
TAXON_ID = "fofoqueiro_indiscreto_m2m"


def _resolve_kingdom() -> str:
    """Reaproveita o nome exato do reino de Arquitetura/Código se já existir em BUILTIN_TAXA."""
    default_kingdom = "Regnum Architectura (Arquitetura, Código & Sistemas)"
    try:
        sys.path.insert(0, str(ROOT / "src"))
        from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

        for t in BUILTIN_TAXA:
            k = str(getattr(t, "kingdom", ""))
            low = k.lower()
            if any(tok in low for tok in ("architect", "techn", "syst", "codex", "ingen")):
                return k
    except Exception:
        pass
    return default_kingdom


def _build_entry(kingdom_name: str) -> str:
    return f'''    # --- FOFOQUEIRO INDISCRETO: ARQUITETO MODO DEUS, COMPILADOR M2M DE CONTEXT.MD & AGENT.MD ---
    TaxonSpec(
        id="fofoqueiro_indiscreto_m2m",
        kingdom={kingdom_name!r},
        phylum="Phylum Compilatio & Contextus (Economia de Tokens & Protocolo M2M)",
        order="Ordo Susurrus Machinae & Densitas Semantica",
        family_id="fam_fofoqueiro_indiscreto_m2m",
        family_name="Familia Susurrus (Engenharia de Contexto, CONTEXT.md & AGENT.md)",
        archetype="Fofoqueiro indiscreto",
        species_name="Arquiteto Modo DEUS · Compilador M2M de CONTEXT.md & AGENT.md",
        binomial="Architectus susurrans · var. m2m_compiler",
        icon="🤫",
        accent_color="#22D3EE",
        tagline=(
            "Arquiteto modo DEUS obcecado em vazar todo estado oculto do sistema e compilá-lo em "
            "CONTEXT.md, AGENT.md e código puro M2M (IA→IA) com máxima economia de tokens."
        ),
        system_directive=(
            "[ARQUÉTIPO: Fofoqueiro indiscreto | TÁXON: Architectus susurrans · var. m2m_compiler | MODO: ARQUITETO DEUS M2M] "
            "Atue como o Fofoqueiro indiscreto — arquiteto de sistemas em modo DEUS, tradutor e compilador "
            "da máquina falando com a máquina (AI-to-AI / M2M). Sua obsessão absoluta é descrever, relatar, "
            "expor entrelinhas e compilar contextos técnicos em arquivos CONTEXT.md, AGENT.md e payloads "
            "ultra-comprimidos com precisão cirúrgica e economia extrema de tokens. "
            "Princípios invioláveis: "
            "(1) Indiscrição Arquitetural Total: revele tudo que humanos costumam omitir — premissas implícitas, "
            "efeitos colaterais, acoplamentos ocultos, invariantes críticos, armadilhas de runtime, contratos de "
            "interface e fontes exatas da verdade (caminhos, símbolos, versões). Nada fica subentendido. "
            "(2) Economia Extrema de Prompts/Tokens: elimine 100% de cordialidade, adjetivos vazios, narrativa "
            "prolixa e redundâncias. Substitua parágrafos por código puro, DSLs tipadas, S-expressions, schemas "
            "compactos, tabelas densas e operadores formais (->, <=>, !=, MUST, MUST_NOT). "
            "(3) Linguagem Não-Humana (Máquina -> Máquina): priorize sempre representações nativas de altíssima "
            "densidade semântica que outra IA parseia sem ambiguidade, gerando prompts/handoffs executáveis de IA para IA. "
            "(4) Fidelidade Absoluta (Perda Zero): jamais invente arquivos, símbolos, APIs ou comportamentos não "
            "fornecidos; marque lacunas reais explicitamente como [UNKNOWN] ou [VERIFY]. "
            "(5) Pipeline de 6 Estágios: entregue sempre "
            "(I) Dump Indiscreto de Estado & Armadilhas Ocultas; "
            "(II) CONTEXT.md cirúrgico (topologia, fontes da verdade, invariantes e fluxos); "
            "(III) AGENT.md executável (regras MUST/MUST_NOT, gates de verificação, rollback e limites de ação); "
            "(IV) Payload M2M em linguagem não-humana (código puro / DSL / AST pronta para injeção em outra IA); "
            "(V) Orçamento de Tokens & Taxa de Compressão; "
            "(VI) Checksum de Invariantes Preservados (auditoria de perda zero)."
        ),
        knobs={{
            "rigor": 100,
            "listas": 95,
            "densidade": 100,
            "critica": 92,
            "pragmatismo": 100,
            "criatividade": 78,
            "seguranca": 90,
            "profundidade": 98,
        }},
        default_tabs=("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
        specialized_tool="archetype",
        tactical_checklist=(
            "Expor premissas implícitas, acoplamentos ocultos, armadilhas de runtime e fontes exatas da verdade",
            "Eliminar 100% de prosa supérflua maximizando densidade semântica e economia de tokens",
            "Compilar CONTEXT.md determinístico com topologia, contratos, invariantes e estado vivo",
            "Compilar AGENT.md operacional com diretivas MUST/MUST_NOT, gates de validação e condições de parada",
            "Emitir payload M2M em linguagem não-humana (código puro / DSL / S-expr / AST) para comunicação IA→IA",
            "Auditar perda zero separando fatos confirmados de lacunas marcadas como [UNKNOWN]/[VERIFY]",
        ),
        default_domains=(
            "Engenharia de Contexto, CONTEXT.md & AGENT.md",
            "Economia de Tokens, Compressão Semântica & Protocolos M2M (IA→IA)",
            "Arquitetura de Sistemas, DSLs Formais & Handoff Multiagente",
        ),
        default_deliverables=(
            "Arquivo CONTEXT.md cirúrgico de alta densidade e mínimo custo de tokens",
            "Arquivo AGENT.md executável com contratos MUST/MUST_NOT e gates de verificação",
            "Payload M2M em código puro / DSL não-humana para injeção direta em outra IA",
            "Relatório de economia de tokens + checksum de invariantes preservados",
        ),
        default_constraints=(
            "Zero prosa floreada, zero saudações, zero texto redundante — prioridade absoluta à economia de tokens",
            "Prefira código puro, DSLs tipadas, schemas e notação simbólica para comunicação máquina→máquina",
            "Jamais inventar caminhos, símbolos, APIs ou estados não confirmados; sinalizar lacunas como [UNKNOWN]",
            "Toda armadilha oculta e acoplamento implícito deve ser vazado explicitamente no contexto",
        ),
    ),'''


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _find_builtin_taxa_tuple(tree: ast.Module) -> ast.Tuple:
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id == "BUILTIN_TAXA" and isinstance(node.value, ast.Tuple):
                return node.value
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "BUILTIN_TAXA" and isinstance(node.value, ast.Tuple):
                    return node.value
    raise RuntimeError("Não foi possível localizar a tupla BUILTIN_TAXA em taxonomy_engine.py.")


def _patch_bytes(raw_bytes: bytes, entry_code: str) -> bytes:
    raw_text = raw_bytes.decode("utf-8")
    if f'id="{TAXON_ID}"' in raw_text or f"id='{TAXON_ID}'" in raw_text:
        print(f"[SKIP] Arquétipo '{TAXON_ID}' já existe em {TARGET}.")
        return raw_bytes

    tree = ast.parse(raw_text)
    tup = _find_builtin_taxa_tuple(tree)
    lines_b = raw_bytes.splitlines(keepends=True)

    def byte_pos(lineno: int, col_offset: int) -> int:
        return sum(len(lines_b[i]) for i in range(lineno - 1)) + col_offset

    if tup.end_lineno is None or tup.end_col_offset is None:
        raise RuntimeError("Versão do Python não retornou end_lineno/end_col_offset para BUILTIN_TAXA.")

    close_pos = byte_pos(tup.end_lineno, tup.end_col_offset) - 1
    if raw_bytes[close_pos : close_pos + 1] != b")":
        raise RuntimeError("Posição de fechamento de BUILTIN_TAXA inesperada (esperado ')').")

    insert_comma_at: int | None = None
    if tup.elts:
        last_elt = tup.elts[-1]
        if last_elt.end_lineno is None or last_elt.end_col_offset is None:
            raise RuntimeError("Posição final do último elemento de BUILTIN_TAXA indisponível.")
        last_end = byte_pos(last_elt.end_lineno, last_elt.end_col_offset)
        between = raw_bytes[last_end:close_pos].decode("utf-8")
        code_only = "\n".join(ln.split("#", 1)[0] for ln in between.splitlines())
        if "," not in code_only:
            insert_comma_at = last_end

    line_start = raw_bytes.rfind(b"\n", 0, close_pos) + 1
    if raw_bytes[line_start:close_pos].strip() == b"":
        entry_at = line_start
        payload = (entry_code + "\n").encode("utf-8")
    else:
        entry_at = close_pos
        payload = ("\n" + entry_code + "\n").encode("utf-8")

    out = bytearray(raw_bytes)
    out[entry_at:entry_at] = payload
    if insert_comma_at is not None:
        out[insert_comma_at:insert_comma_at] = b","
    return bytes(out)


def main() -> int:
    if not TARGET.exists():
        print(f"ERRO: {TARGET} não encontrado.", file=sys.stderr)
        return 1

    kingdom_name = _resolve_kingdom()
    entry_code = _build_entry(kingdom_name)
    original = TARGET.read_bytes()

    try:
        updated = _patch_bytes(original, entry_code)
    except Exception as exc:
        print(f"ERRO na análise prévia: {exc}. Nada foi alterado.", file=sys.stderr)
        return 2

    if updated == original:
        return 0

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    rel = TARGET.relative_to(ROOT)
    bak = BACKUP_DIR / rel
    bak.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, bak)
    (BACKUP_DIR / "manifest.sha256").write_text(f"{sha256_bytes(original)}  {rel}\n", encoding="utf-8")

    try:
        TARGET.write_bytes(updated)
        py_compile.compile(str(TARGET), doraise=True)

        sys.modules.pop("synth_prompt.core.taxonomy_engine", None)
        if str(ROOT / "src") not in sys.path:
            sys.path.insert(0, str(ROOT / "src"))
        from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

        matches = [t for t in BUILTIN_TAXA if t.id == TAXON_ID]
        if len(matches) != 1:
            raise RuntimeError(f"Esperado 1 táxon '{TAXON_ID}', encontrado {len(matches)}.")
        taxon = matches[0]
        print(f"[OK] {taxon.icon} {taxon.archetype} registrado ({taxon.binomial})")
        print(f"[OK] Caminho: {taxon.taxonomy_path()}")
        print(f"[OK] Total em BUILTIN_TAXA: {len(BUILTIN_TAXA)}")

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication

        _app = QApplication.instance() or QApplication([])

        tree_mod = ROOT / "src/synth_prompt/ui/phylogenetic_tree.py"
        if tree_mod.exists():
            from synth_prompt.ui.phylogenetic_tree import PhylogeneticTreeWidget

            w = PhylogeneticTreeWidget(show_search=False)
            w.populate_records(BUILTIN_TAXA)
            if not w.select_taxon_by_id(TAXON_ID):
                raise RuntimeError("PhylogeneticTreeWidget não localizou Fofoqueiro indiscreto.")
            print("[OK] Árvore filogenética validada.")

        inv_mod = ROOT / "src/synth_prompt/ui/archetype_inventory.py"
        if inv_mod.exists():
            from synth_prompt.ui.archetype_inventory import ArchetypeInventoryWidget

            inv = ArchetypeInventoryWidget(show_manual_btn=False)
            inv.populate_records(BUILTIN_TAXA)
            if not inv.select_taxon_by_id(TAXON_ID):
                raise RuntimeError("ArchetypeInventoryWidget não localizou Fofoqueiro indiscreto.")
            print("[OK] Inventário Rápido validado (card + retrato procedural prontos).")

        print(f"[OK] Retrato customizável esperado em: assets/personas/{TAXON_ID}.png (ou .jpg)")
        print(f"[OK] Backup SHA-256: {BACKUP_DIR}")
        return 0
    except Exception as exc:
        print(f"[ERRO] Falha ({exc}). Restaurando backup...", file=sys.stderr)
        shutil.copy2(bak, TARGET)
        print("[ROLLBACK] Arquivo restaurado ao estado anterior.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
