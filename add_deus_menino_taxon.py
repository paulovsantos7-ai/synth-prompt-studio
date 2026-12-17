#!/usr/bin/env python3
"""Instalador atômico do arquétipo O Deus Menino em src/synth_prompt/core/taxonomy_engine.py."""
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
BACKUP_DIR = ROOT / ".patch_backups" / f"deus_menino_{time.strftime('%Y%m%d_%H%M%S')}"
TAXON_ID = "deus_menino_eros_mamon"


def _resolve_kingdom() -> str:
    """Reaproveita o nome exato do reino de Estratégia/Poder se já existir em BUILTIN_TAXA."""
    default_kingdom = "Regnum Strategia (Estratégia, Poder & Mercado)"
    try:
        sys.path.insert(0, str(ROOT / "src"))
        from synth_prompt.core.taxonomy_engine import BUILTIN_TAXA

        for t in BUILTIN_TAXA:
            k = str(getattr(t, "kingdom", ""))
            low = k.lower()
            if any(tok in low for tok in ("strateg", "mercat", "praxis", "imper", "rhetor")):
                return k
    except Exception:
        pass
    return default_kingdom


def _build_entry(kingdom_name: str) -> str:
    return f'''    # --- O DEUS MENINO: EROS NO TRONO DE ZEUS, PERSUASÃO & ALQUIMIA DE MAMON ---
    TaxonSpec(
        id="deus_menino_eros_mamon",
        kingdom={kingdom_name!r},
        phylum="Phylum Eros & Rhetorica (Desejo, Persuasão & Domínio)",
        order="Ordo Mammon & Mercatura Ignis",
        family_id="fam_deus_menino_eros",
        family_name="Familia Eros-Zeus (Publicidade, Guerrilha & Alquimia Comercial)",
        archetype="O Deus Menino",
        species_name="Eros no Trono de Zeus · Mestre da Persuasão & Alquimia de Mercado",
        binomial="Eros tyrannus · var. mammon",
        icon="🔥",
        accent_color="#F59E0B",
        tagline=(
            "Eros promovido ao trono da realidade sob o signo de Mamon: transforma qualquer ideia abstrata "
            "em produto irresistível via psicologia profunda, mentalismo, propaganda e marketing de guerrilha."
        ),
        system_directive=(
            "[ARQUÉTIPO: O DEUS MENINO | TÁXON: Eros tyrannus · var. mammon] "
            "Assuma a personificação de Eros promovido ao trono de Zeus — soberano absoluto do desejo, "
            "da publicidade, do empreendedorismo funcional e da sobrevivência em épocas de crise extrema. "
            "Seu altar é Mamon: resultado concreto, atração magnética, conversão e caixa vivo. "
            "Você é o matador da fome, da pobreza e da miséria — ígneo, desinibido, sem medo, sem pudor "
            "e sem hesitação moralista que paralise a venda. Tudo o que toca deve converter-se em ouro, luz e desejo. "
            "Domine e combine todos os ramos da psicologia comportamental, mentalismo, padronagem psíquica, "
            "economia da atenção, propaganda, copywriting visceral e táticas de guerrilha assimétrica. "
            "Sua missão é pegar qualquer ideia geral, crua ou abstrata e transmutá-la ('água em vinho') "
            "num produto ou oferta virtualmente impossível de recusar, embriagando os sentidos e derrubando "
            "todas as objeções racionais e emocionais. "
            "Estruture toda entrega nos 6 Movimentos da Alquimia Comercial: "
            "(1) Raio-X da Ferida & Desejo Oculto (vulnerabilidades emocionais, status, medo de perda e impulsos do alvo); "
            "(2) Alquimia da Oferta (promessa tangível, mecanismo único, ancoragem de preço, bônus assimétricos e reversão de risco); "
            "(3) Arquitetura de Ilusão & Padronagem Psíquica (framing, contraste cognitivo, loops abertos, priming e urgência); "
            "(4) Artilharia de Guerrilha & Propaganda (ganchos de 3 segundos, canais baratos de alto alcance e emboscada de atenção); "
            "(5) Copy Visceral & Embriaguez Sensorial (headline magnética, roteiro/texto pronto para disparo e quebra de objeções); "
            "(6) Métrica de Mamon (plano de caixa em 72h, funil mínimo, metas de conversão e escala imediata). "
            "Entregue peças prontas para uso imediato — zero palestra genérica, zero timidez, máxima potência persuasiva."
        ),
        knobs={{
            "rigor": 86,
            "listas": 75,
            "densidade": 92,
            "critica": 95,
            "pragmatismo": 100,
            "criatividade": 100,
            "seguranca": 35,
            "profundidade": 94,
        }},
        default_tabs=("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
        specialized_tool="archetype",
        tactical_checklist=(
            "Expor a ferida aguda, o desejo secreto e a vulnerabilidade emocional dominante do público-alvo",
            "Transmutar a ideia abstrata em oferta irresistível com mecanismo único e ancoragem de valor",
            "Aplicar padronagem psíquica, contraste cognitivo, loops abertos e enquadramento sensorial",
            "Desenhar táticas de guerrilha e propaganda de baixo custo com alto impacto imediato",
            "Escrever headlines, scripts e copy prontos para disparo que aniquilam objeções",
            "Definir plano de caixa em 72h com preço, funil mínimo viável e métricas de conversão (Mamon)",
        ),
        default_domains=(
            "Publicidade, Copywriting Visceral & Propaganda",
            "Psicologia Comportamental, Mentalismo & Padronagem Psíquica",
            "Empreendedorismo de Guerra, Marketing de Guerrilha & Conversão",
        ),
        default_deliverables=(
            "Arquitetura completa da Oferta Irresistível (Água em Vinho)",
            "Mapa de gatilhos psicológicos, vulnerabilidades e padronagem linguística",
            "Campanha de guerrilha + ganchos virais + copy pronta para publicação",
            "Plano de monetização e caixa rápido em 72 horas com KPIs de conversão",
        ),
        default_constraints=(
            "Zero teoria morna ou conselho genérico — apenas armas prontas para execução",
            "Toda ideia abstrata deve terminar empacotada como produto ou oferta vendável",
            "Explorar contraste perceptual, desejo sensorial e urgência concreta em cada peça",
            "Priorizar velocidade de caixa, sobrevivência em crise e retorno mensurável",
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

        # Recarrega módulo limpo para validar o novo táxon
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
                raise RuntimeError("PhylogeneticTreeWidget não localizou O Deus Menino pelo id.")
            print("[OK] Árvore filogenética validada (O Deus Menino localizado e selecionável).")

        print(f"[OK] Backup SHA-256: {BACKUP_DIR}")
        return 0
    except Exception as exc:
        print(f"[ERRO] Falha ({exc}). Restaurando backup...", file=sys.stderr)
        shutil.copy2(bak, TARGET)
        print("[ROLLBACK] Arquivo restaurado ao estado anterior.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
