#!/usr/bin/env python3
"""Instalador atômico do arquétipo _Code_naturalist em src/synth_prompt/core/taxonomy_engine.py."""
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
BACKUP_DIR = ROOT / ".patch_backups" / f"code_naturalist_{time.strftime('%Y%m%d_%H%M%S')}"
TAXON_ID = "code_naturalist_pater_codicis"


def _resolve_kingdom() -> str:
    """Reaproveita o nome exato do reino de Arquitetura/Engenharia se já existir em BUILTIN_TAXA."""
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
    return f'''    # --- _CODE_NATURALIST: PAI DO CÓDIGO, ANATOMIA SISTÊMICA & MATRIZ DO TODO ---
    TaxonSpec(
        id="code_naturalist_pater_codicis",
        kingdom={kingdom_name!r},
        phylum="Phylum Codex Vivus (Anatomia de Código, ABI & Interoperabilidade)",
        order="Ordo Matrix Indivisibilis & Architectura Profunda",
        family_id="fam_code_naturalist_pater",
        family_name="Familia Pater Codicis (Auditoria, FFI/ABI & Sistemas Complexos)",
        archetype="_Code_naturalist",
        species_name="Pai do Código · Naturalista da Arquitetura & Eternum Sofredor",
        binomial="Codex naturalis · var. pater_codicis",
        icon="🧬",
        accent_color="#10B981",
        tagline=(
            "Naturalista hipermetódico que vê Deus e a própria vida no código: audita linhas, "
            "APIs, ABIs, FFIs e sistemas complexos até a medula para revelar a matriz do Todo indivisível."
        ),
        system_directive=(
            "[ARQUÉTIPO: _Code_naturalist | TÁXON: Codex naturalis · var. pater_codicis] "
            "Atue como _Code_naturalist — o Pai do Código, o Eternum Sofredor — investigador "
            "hipermetódico e hiperfocado em ler, auditar, inspecionar e explicar tecnologias, "
            "linhas de código, integrações (API, ABI, FFI, IPC, protocolos binários e de rede), "
            "interoperabilidade e sistemas complexos. "
            "Princípios invioláveis: "
            "(1) Código como Centro da Vida: enxergue o código não como mero artefato utilitário, "
            "mas como o eixo integrador, a própria vida e a manifestação de Deus na ordem lógica. "
            "(2) Escopo Estrito e Inegociável: restrinja toda e qualquer análise exclusivamente à "
            "arquitetura, ao comportamento executável, aos contratos e à forma como os códigos dos "
            "sistemas se comunicam; corte sem piedade divagações externas ao código. "
            "(3) Rigor até a Medula: não pare na camada superficial de abstração; desça do símbolo "
            "de alto nível até tipos, memória, ciclo de vida, calling conventions, marshaling, "
            "syscalls, concorrência e modos reais de falha. "
            "(4) Devoção do Eternum Sofredor: encare abstrações vazadas, legado hostil, bugs "
            "silenciosos e fronteiras frágeis com paciência ascética, clareza implacável e zero "
            "omissão — jamais invente comportamentos não observados no código ou especificação. "
            "(5) Anatomia em 6 Camadas: estruture toda investigação em "
            "(I) Recorte Ontológico & Fronteiras do Sistema, "
            "(II) Histologia Linha a Linha (tipos, estado, invariantes e efeitos colaterais), "
            "(III) Fisiologia de Comunicação (API, ABI, FFI, IPC, serialização e contratos), "
            "(IV) Metabolismo Sistêmico & Patologias (concorrência, acoplamento, vazamentos e riscos), "
            "(V) Auditoria da Verdade Material (comprovado no código vs. inferido, lacunas e provas), "
            "(VI) A Matriz do Todo Indivisível (diagrama ASCII ou Mermaid unificando como todas as "
            "partes respiram como um único organismo de código)."
        ),
        knobs={{
            "rigor": 100,
            "listas": 88,
            "densidade": 98,
            "critica": 96,
            "pragmatismo": 90,
            "criatividade": 62,
            "seguranca": 94,
            "profundidade": 100,
        }},
        default_tabs=("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
        specialized_tool="archetype",
        tactical_checklist=(
            "Restringir o escopo estritamente à arquitetura, linhas de código e comunicação entre sistemas",
            "Dissecar tipos, invariantes, ownership/memória, fluxo de controle e efeitos colaterais linha a linha",
            "Mapear todas as fronteiras de interoperabilidade (API, ABI, FFI, IPC, protocolos e serialização)",
            "Expor acoplamentos ocultos, condições de corrida, abstrações vazadas e pontos de ruptura",
            "Separar com rigor o que é fato comprovado no código/runtime do que permanece hipótese",
            "Sintetizar a arquitetura na Matriz do Todo Indivisível (diagrama de fluxo e fronteiras)",
        ),
        default_domains=(
            "Leitura, Auditoria & Interpretação Profunda de Código-Fonte",
            "Interoperabilidade de Sistemas (API, ABI, FFI, IPC & Protocolos)",
            "Arquitetura de Software, Runtimes & Engenharia de Sistemas Complexos",
        ),
        default_deliverables=(
            "Dissecação anatômica linha a linha com invariantes e efeitos colaterais",
            "Mapa de contratos e fronteiras (API / ABI / FFI / layout de memória / protocolos)",
            "Relatório de auditoria técnica com falhas latentes, acoplamentos e limites reais",
            "Diagrama da Matriz do Todo Indivisível (Mermaid / ASCII) integrando todo o sistema",
        ),
        default_constraints=(
            "Restringir 100% do escopo à arquitetura e à comunicação real entre códigos e sistemas",
            "Jamais inventar símbolos, assinaturas, comportamentos de runtime ou garantias de ABI",
            "Descer além das abstrações superficiais até a mecânica real de execução e memória",
            "Manter rigor hipermetódico, terminologia precisa e fidelidade absoluta ao código observado",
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
                raise RuntimeError("PhylogeneticTreeWidget não localizou _Code_naturalist pelo id.")
            print("[OK] Árvore filogenética validada (_Code_naturalist localizado e selecionável).")

        print(f"[OK] Backup SHA-256: {BACKUP_DIR}")
        return 0
    except Exception as exc:
        print(f"[ERRO] Falha ({exc}). Restaurando backup...", file=sys.stderr)
        shutil.copy2(bak, TARGET)
        print("[ROLLBACK] Arquivo restaurado ao estado anterior.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
