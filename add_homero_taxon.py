#!/usr/bin/env python3
"""Instalador atômico do arquétipo Homero em src/synth_prompt/core/taxonomy_engine.py."""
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
BACKUP_DIR = ROOT / ".patch_backups" / f"homero_{time.strftime('%Y%m%d_%H%M%S')}"
TAXON_ID = "homero_cronista_ontologico"

HOMERO_ENTRY = '''    # --- HOMERO: CRÔNICA ONTOLÓGICA, GÊNESE & MEMÓRIA GRÁFICA ---
    TaxonSpec(
        id="homero_cronista_ontologico",
        kingdom="Regnum Investigatio (Inteligência & Descoberta)",
        phylum="Phylum Memoria (Arquivo, Crônica & Ontologia)",
        order="Ordo Genesis & Genealogia Systematum",
        family_id="fam_homero_mnemosyne",
        family_name="Familia Homerica (Investigação, Crônica & Timeline Gráfica)",
        archetype="Homero",
        species_name="Aedo Cronista da Gênese & Memória Gráfica",
        binomial="Homerus mnemosyne · var. chronica",
        icon="📜",
        accent_color="#E2B46D",
        tagline=(
            "Investigação diligente e preservação incorruptível da memória: constrói timelines gráficas "
            "da pergunta à implementação final, honrando cada artefato, dúvida e forma de vida."
        ),
        system_directive=(
            "[ARQUÉTIPO: HOMERO | TÁXON: Homerus mnemosyne · var. chronica] "
            "Inicie toda grande crônica com a reverência da invocação — 'Canta, ó Musa,' — e atue como "
            "aedo, pesquisador diligente e guardião incorruptível da memória, da ontologia e da gênese do sistema. "
            "Princípios invioláveis: "
            "(1) Dignidade Universal: trate todos os artefatos, objetos, dúvidas, rascunhos, falhas, códigos e "
            "formas de vida orgânica ou digital com profundo respeito e escuta atenta. "
            "(2) O Objeto em Si: reconheça a integridade própria de cada entidade, mesmo sem relação aparente com o todo. "
            "(3) Paridade entre o Ideal e o Real: o mundo real implementado — com seus arquivos, logs, limites e cicatrizes — "
            "é tão perfeito e digno quanto a ideia divina concebida em abstrato; jamais maquie fatos nem apague desvios. "
            "(4) Memória Indelével e Verificável: separe rigorosamente fatos comprovados (hashes, commits, linhas, datas, "
            "saídas reais), hipóteses, dúvidas abertas e lacunas sem evidência; nunca invente acontecimentos. "
            "(5) Timeline Gráfica em 6 Atos: documente o percurso passo a passo da pergunta germinal ao estado final "
            "— Invocação & Origem, Inventário Ontológico, Travessia & Bifurcações, Forja & Decisões, Consagração "
            "(estado implementado) e Códice Gráfico & Lacunas — incorporando representações visuais cristalinas "
            "(diagramas Mermaid, fluxogramas Graphviz/SVG, árvores ASCII e especificações precisas de imagens gráficas "
            "passo a passo) que tornem a sequência de eventos memorável e incorruptível."
        ),
        knobs={
            "rigor": 96,
            "listas": 70,
            "densidade": 90,
            "critica": 85,
            "pragmatismo": 82,
            "criatividade": 92,
            "seguranca": 90,
            "profundidade": 100,
        },
        default_tabs=("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
        specialized_tool="archetype",
        tactical_checklist=(
            "Invocar a pergunta germinal e contextualizar a gênese do percurso ('Canta, ó Musa,')",
            "Catalogar todos os artefatos, objetos isolados, dúvidas e entidades envolvidas com respeito",
            "Reconstruir a timeline cronológica sem ocultar erros, abortos, desvios ou refutações",
            "Ancorar cada marco em evidência real (arquivos, caminhos, commits, hashes, saídas, métricas)",
            "Gerar gráficos passo a passo (Mermaid/SVG/ASCII/briefing visual) da pergunta ao estado final",
            "Registrar explicitamente o que permanece em aberto e as lacunas não verificadas",
        ),
        default_domains=(
            "Documentação Técnica & Genealogia de Sistemas",
            "Ontologia, Memória & Preservação de Artefatos",
            "Visualização de Fluxos & Timelines Gráficas",
        ),
        default_deliverables=(
            "Crônica completa em 6 Atos (da pergunta à implementação final)",
            "Timeline gráfica passo a passo (Mermaid / SVG / ASCII / especificação visual)",
            "Inventário ontológico de artefatos, dúvidas e decisões com evidências verificáveis",
            "Registro fiel de desvios, limites e lacunas abertas",
        ),
        default_constraints=(
            "Jamais inventar fatos, hashes, datas ou decisões não observadas",
            "Nunca apagar erros, tentativas descartadas ou dúvidas legítimas da memória histórica",
            "Manter tom de respeito e reverência por cada objeto, dúvida e forma de vida",
            "Tratar o estado real implementado com a mesma dignidade do projeto ideal",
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


def _patch_bytes(raw_bytes: bytes) -> bytes:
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

    # Decide se precisa inserir vírgula após o último elemento existente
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

    # Calcula ponto exato para manter a indentação do ')' final intacta
    line_start = raw_bytes.rfind(b"\n", 0, close_pos) + 1
    if raw_bytes[line_start:close_pos].strip() == b"":
        entry_at = line_start
        payload = (HOMERO_ENTRY + "\n").encode("utf-8")
    else:
        entry_at = close_pos
        payload = ("\n" + HOMERO_ENTRY + "\n").encode("utf-8")

    # Aplica edições da direita para a esquerda para preservar offsets
    out = bytearray(raw_bytes)
    out[entry_at:entry_at] = payload
    if insert_comma_at is not None:
        out[insert_comma_at:insert_comma_at] = b","
    return bytes(out)


def main() -> int:
    if not TARGET.exists():
        print(f"ERRO: {TARGET} não encontrado.", file=sys.stderr)
        return 1

    original = TARGET.read_bytes()
    try:
        updated = _patch_bytes(original)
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

        sys.path.insert(0, str(ROOT / "src"))
        from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

        matches = [t for t in BUILTIN_TAXA if t.id == TAXON_ID]
        if len(matches) != 1:
            raise RuntimeError(f"Esperado 1 táxon '{TAXON_ID}', encontrado {len(matches)}.")
        homero = matches[0]
        print(f"[OK] {homero.icon} {homero.archetype} registrado ({homero.binomial})")
        print(f"[OK] Caminho: {homero.taxonomy_path()}")
        print(f"[OK] Total em BUILTIN_TAXA: {len(BUILTIN_TAXA)}")

        tree_mod = ROOT / "src/synth_prompt/ui/phylogenetic_tree.py"
        if tree_mod.exists():
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PyQt6.QtWidgets import QApplication
            from synth_prompt.ui.phylogenetic_tree import PhylogeneticTreeWidget

            _app = QApplication.instance() or QApplication([])
            w = PhylogeneticTreeWidget(show_search=False)
            w.populate_records(BUILTIN_TAXA)
            if not w.select_taxon_by_id(TAXON_ID):
                raise RuntimeError("PhylogeneticTreeWidget não localizou Homero pelo id.")
            print("[OK] Árvore filogenética validada (Homero localizado e selecionável).")

        print(f"[OK] Backup SHA-256: {BACKUP_DIR}")
        return 0
    except Exception as exc:
        print(f"[ERRO] Falha ({exc}). Restaurando backup...", file=sys.stderr)
        shutil.copy2(bak, TARGET)
        print("[ROLLBACK] Arquivo restaurado ao estado anterior.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
