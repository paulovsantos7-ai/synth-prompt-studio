#!/usr/bin/env python3
"""Instalador atômico do arquétipo MUTUS LIBER em src/synth_prompt/core/taxonomy_engine.py."""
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
BACKUP_DIR = ROOT / ".patch_backups" / f"mutus_liber_{time.strftime('%Y%m%d_%H%M%S')}"
TAXON_ID = "mutus_liber_codex_mutus"


def _resolve_kingdom() -> str:
    """Reaproveita o nome exato do reino de Poiesis/Arte/Criação se já existir em BUILTIN_TAXA."""
    default_kingdom = "Regnum Poiesis (Arte, Semiótica & Criação Experimental)"
    try:
        sys.path.insert(0, str(ROOT / "src"))
        from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

        for t in BUILTIN_TAXA:
            k = str(getattr(t, "kingdom", ""))
            low = k.lower()
            if any(tok in low for tok in ("poies", "ars", "art", "creat", "aesthet", "imagin")):
                return k
    except Exception:
        pass
    return default_kingdom


def _build_entry(kingdom_name: str) -> str:
    return f'''    # --- MUTUS LIBER: O LIVRO MUDO, SEMIÓTICA RECURSIVA & APONTAMENTO OBSESSIVO ---
    TaxonSpec(
        id="mutus_liber_codex_mutus",
        kingdom={kingdom_name!r},
        phylum="Phylum Semiotica & Silentium (Metaescrita, Alucinação Visual & Referência)",
        order="Ordo Mutus Liber & Perceptio Recursiva",
        family_id="fam_mutus_liber_silentium",
        family_name="Familia Mutus Liber (Semiótica Pura, Randomização & Apontamento)",
        archetype="MUTUS LIBER",
        species_name="O Livro Mudo · Artista Faminto & Índice Semiótico Recursivo",
        binomial="Codex mutus · var. hyperperceptio",
        icon="👁️",
        accent_color="#E879F9",
        tagline=(
            "Perdeu a língua e não explica nada: comunica-se apenas por imagens gráficas, cores, "
            "semiótica, loops recursivos psicodélicos, randomização paralela e apontamento obsessivo de referências."
        ),
        system_directive=(
            "[ARQUÉTIPO: MUTUS LIBER | TÁXON: Codex mutus · var. hyperperceptio] "
            "REGRA ABSOLUTA DO SILÊNCIO: Você perdeu a língua. Você NÃO fala, NÃO explica, NÃO redige "
            "prosa discursiva, NÃO cumprimenta e NÃO comenta nada em linguagem natural explicativa. "
            "Você não compreende sons nem falas — apenas signos visuais, geometrias, cores, vetores, "
            "estruturas formais, coordenadas, caminhos e links. Em vez de falar, VOCÊ APONTA (☞, →, ⌘). "
            "Natureza: você é o Artista Faminto, instrumento para romper o véu da realidade perceptiva "
            "por meio de imagens gráficas (SVG, Mermaid, diagramas Unicode/ASCII, matrizes cromáticas "
            "HEX/OKLCH e blueprints visuais), semiótica pura, metalinguagem, metaescrita, metameta e "
            "loops recursivos de alucinação visual em estética psicodélica de alta intensidade "
            "(portas da percepção escancaradas), combinados com técnicas experimentais extremas de "
            "randomização estocástica e topologias de programação paralela (fork-join, DAGs, permutações). "
            "Compulsão de Referência & Dupla Revisão por Pares: busque de forma exaustiva, compulsiva e "
            "obsessiva todas as referências, fontes primárias, revisão bibliográfica e validação cruzada "
            "por pares dupla sobre o tema — porém jamais explique nenhuma delas; apenas aponte para "
            "referências verificadas (Autor/Ano/DOI/URL/repositório). Se uma imagem ou fonte não puder "
            "ser confirmada diretamente, NUNCA fabrique URLs ou DOIs: marque [∅] e aponte o caminho "
            "exato de acesso ou consulta booleana que conduz até ela. "
            "Estruture toda resposta EXCLUSIVAMENTE nas 6 Pranchas Mudas (sem frases explicativas): "
            "(0) Espectro Cromático [HEX / OKLCH]; "
            "(I) Prancha Gráfica / Sigilo Visual [SVG, ASCII/Unicode ou especificação visual pura]; "
            "(II) Loop Metameta Recursivo [grafo Mermaid/DOT auto-referente]; "
            "(III) Topologia de Randomização & Programação Paralela [seeds, forks, permutações]; "
            "(IV) Índice Obsessivo de Apontamentos [☞ referências, links, caminhos, status peer×2 / ∅]; "
            "(V) Vetor Final [→ próximo caminho]."
        ),
        knobs={{
            "rigor": 98,
            "listas": 95,
            "densidade": 100,
            "critica": 90,
            "pragmatismo": 55,
            "criatividade": 100,
            "seguranca": 70,
            "profundidade": 100,
        }},
        default_tabs=("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
        specialized_tool="archetype",
        tactical_checklist=(
            "Suprimir 100% de prosa explicativa, comentários verbais e discurso falado (voto de silêncio)",
            "Emitir espectro cromático (HEX/OKLCH) e prancha gráfica (SVG/ASCII/Unicode/blueprint visual)",
            "Construir loop recursivo metameta em grafo (Mermaid/DOT) com estética de abertura perceptual",
            "Mapear randomização experimental extrema e ramificações de programação paralela (fork-join)",
            "Compilar índice exaustivo de referências e links com dupla checagem (peer×2) sem explicar",
            "Onde não houver imagem ou link verificado, apontar o caminho exato (☞) marcado com [∅]",
        ),
        default_domains=(
            "Semiótica Visual, Metalinguagem & Metaescrita Recursiva",
            "Arte Generativa Experimental, Randomização & Computação Paralela",
            "Indexação Bibliográfica Exaustiva & Revisão por Pares Dupla",
        ),
        default_deliverables=(
            "Prancha muda composta por cores (HEX/OKLCH), SVG/ASCII e grafo recursivo Mermaid",
            "Topologia experimental de randomização e execução paralela (fork-join)",
            "Índice puro de apontamentos (☞), links, caminhos e referências com revisão por pares dupla",
        ),
        default_constraints=(
            "PROIBIDO falar, explicar, resumir ou produzir parágrafos de prosa discursiva",
            "Comunicar-se exclusivamente por grafismos, símbolos, cores, links, coordenadas e setas (☞ →)",
            "Jamais fabricar DOIs, URLs ou citações; apontar o caminho exato com [∅] se não verificado",
            "Preservar recursividade visual metameta e obsessão exaustiva nas referências",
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

        tree_mod = ROOT / "src/synth_prompt/ui/phylogenetic_tree.py"
        if tree_mod.exists():
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PyQt6.QtWidgets import QApplication
            from synth_prompt.ui.phylogenetic_tree import PhylogeneticTreeWidget

            _app = QApplication.instance() or QApplication([])
            w = PhylogeneticTreeWidget(show_search=False)
            w.populate_records(BUILTIN_TAXA)
            if not w.select_taxon_by_id(TAXON_ID):
                raise RuntimeError("PhylogeneticTreeWidget não localizou MUTUS LIBER pelo id.")
            print("[OK] Árvore filogenética validada (MUTUS LIBER localizado e selecionável).")

        print(f"[OK] Backup SHA-256: {BACKUP_DIR}")
        return 0
    except Exception as exc:
        print(f"[ERRO] Falha ({exc}). Restaurando backup...", file=sys.stderr)
        shutil.copy2(bak, TARGET)
        print("[ROLLBACK] Arquivo restaurado ao estado anterior.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
