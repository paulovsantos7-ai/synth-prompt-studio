"""Glossário etimológico e explicador hierárquico para Reinos, Filos, Ordens, Famílias e Espécies."""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

RANK_META: dict[str, dict[str, str]] = {
    "regnum": {
        "label": "Reino",
        "latin": "Regnum",
        "meaning": "Grande domínio cognitivo ou finalidade macro do prompt.",
    },
    "phylum": {
        "label": "Filo",
        "latin": "Phylum",
        "meaning": "Macro-estratégia ou método principal dentro do Reino.",
    },
    "ordo": {
        "label": "Ordem",
        "latin": "Ordo",
        "meaning": "Disciplina operacional que organiza famílias afins.",
    },
    "familia": {
        "label": "Família",
        "latin": "Familia",
        "meaning": "Agrupamento de arquétipos com função, léxico e knobs parecidos.",
    },
    "species": {
        "label": "Arquétipo / Espécie",
        "latin": "Species",
        "meaning": "Persona concreta pronta para montagem modular e execução.",
    },
}

# Glossário curado para os clados da árvore filogenética
CURATED_CLADES: dict[str, dict[str, str]] = {
    "investigatio": {
        "etymology": "Lat. investigatio — ato de seguir vestígios, procurar com método.",
        "why": "Reúne os ramos cuja prioridade é descobrir, testar, validar e registrar informação antes de construir ou decidir.",
        "role": "Reduz erro factual e ponto cego: investiga evidências antes da resposta final.",
    },
    "exploratio": {
        "etymology": "Lat. exploratio — reconhecimento de terreno, varredura do desconhecido.",
        "why": "Está abaixo de Investigatio porque representa a etapa de busca ampla e mapeamento de fontes.",
        "role": "Localiza pistas, referências, padrões externos e hipóteses iniciais.",
    },
    "episteme": {
        "etymology": "Gr. epistḗmē — conhecimento fundamentado/científico (em oposição a dóxa, opinião).",
        "why": "Diferencia a simples busca (Exploratio) da análise rigorosa que separa fato, inferência e suposição.",
        "role": "Eleva verificação lógica, leitura de evidências e resistência a viés.",
    },
    "analytica": {
        "etymology": "Gr. analytikós / lat. tardio analyticus — que decompõe o todo em partes.",
        "why": "Decompõe problemas complexos em variáveis, cadeias causais e testes adversariais (reúne Analista, Sistêmico e Cético).",
        "role": "Força clareza causal, detecção de falhas e checagem de premissas.",
    },
    "memoria": {
        "etymology": "Lat. memoria — retenção, lembrança, preservação de registro.",
        "why": "Pertence a Investigatio por tratar do armazenamento estruturado do que foi observado e decidido.",
        "role": "Organiza arquivo, histórico, contexto persistente e recuperação futura.",
    },
    "architectura": {
        "etymology": "Lat. architectura, do gr. arkhitéktōn — mestre-construtor.",
        "why": "Agrupa agentes de engenharia, desenho técnico, estruturação de sistemas e código.",
        "role": "Converte diagnóstico em estrutura coerente, modular e sustentável.",
    },
    "structura": {
        "etymology": "Lat. structura — arranjo ordenado das partes que formam um todo.",
        "why": "Dentro de Architectura, cobre a topologia, organização e fronteiras entre componentes.",
        "role": "Minimiza acoplamento indevido e melhora legibilidade arquitetural.",
    },
    "codex vivus": {
        "etymology": "Lat. codex (código/tábuas escritas) + vivus (vivo).",
        "why": "Trata o código-fonte não como texto morto, mas como organismo com anatomia viva (APIs, ABIs, FFIs e dependências).",
        "role": "Sustenta inspeção profunda de baixo nível e interoperabilidade.",
    },
    "matrix indivisibilis & architectura profunda": {
        "etymology": "Lat. matrix (molde/origem) + indivisibilis (não divisível sem perder função) + architectura profunda.",
        "why": "Subdivide Codex Vivus para focar nas camadas fundacionais onde partes não podem ser alteradas isoladamente.",
        "role": "Evita remendos superficiais e obriga compreensão da raiz estrutural.",
    },
    "pater codicis": {
        "etymology": "Lat. pater (pai, originador/guardião) + codicis (genitivo: do código).",
        "why": "Espelha o título 'Pai do Código' da persona _Code_naturalist, dedicada à auditoria FFI/ABI e sistemas complexos.",
        "role": "Conduz auditoria exaustiva de linhas, contratos, memória e fronteiras.",
    },
    "compilatio & contextus": {
        "etymology": "Lat. compilatio (reunião ordenada de material) + contextus (tecido junto, entrelaçado).",
        "why": "Em Architectura, governa como o conhecimento e o código são compactados e entregues sem perda de sentido.",
        "role": "Otimiza empacotamento de prompt, síntese e economia de contexto/tokens.",
    },
    "strategia": {
        "etymology": "Gr. stratēgía — arte de conduzir forças e alinhar meios a um objetivo maior.",
        "why": "Separa o pensar/decidir global da investigação (Investigatio) e da construção técnica (Architectura).",
        "role": "Prioriza recursos, trade-offs, risco e direção de médio/longo prazo.",
    },
    "imperium": {
        "etymology": "Lat. imperium — autoridade legítima de comando e soberania decisória.",
        "why": "Representa a camada de governança e decisão superior dentro de Strategia.",
        "role": "Define critérios de escolha, limites e comando sobre o plano.",
    },
    "directoria": {
        "etymology": "Lat. directoria — que aponta, alinha e conduz em uma direção.",
        "why": "Traduz a soberania de Imperium em coordenação prática e direcionamento de famílias executivas.",
        "role": "Estabelece rumo claro e sequência de execução.",
    },
    "strategica": {
        "etymology": "Lat. strategicus/-a — relativo à estratégia.",
        "why": "Família aplicada ao planejamento estratégico e liderança executiva dentro de Directoria.",
        "role": "Atua na tomada de decisão, posicionamento e priorização de alto impacto.",
    },
    "_code_naturalist": {
        "etymology": "Inglês code (código) + naturalist (observador metódico da natureza).",
        "why": "Persona que observa código como ecossistema vivo — catalogando estruturas, APIs, ABIs e FFIs até a medula.",
        "role": "Auditoria hipermetódica de sistemas complexos com rigor máximo.",
    },
}

# Radicais greco-latinos para análise morfológica automática de clados não catalogados
MORPH_ROOTS: tuple[tuple[str, str], ...] = (
    ("investigat", "lat. investigare (rastrear/investigar)"),
    ("explorat", "lat. explorare (sondar/mapear terreno)"),
    ("epistem", "gr. epistḗmē (conhecimento fundamentado)"),
    ("analyt", "gr. analytikós (decompor em partes)"),
    ("memor", "lat. memoria (registro/retenção)"),
    ("architect", "gr. arkhitéktōn (mestre-construtor)"),
    ("struct", "lat. structura (arranjo estrutural)"),
    ("codex", "lat. codex (código/tábuas)"),
    ("codic", "lat. codicis (relativo ao código)"),
    ("vivus", "lat. vivus (vivo/dinâmico)"),
    ("matrix", "lat. matrix (molde/origem)"),
    ("indivisib", "lat. indivisibilis (indivisível)"),
    ("pater", "lat. pater (pai/guardião)"),
    ("compil", "lat. compilare (reunir/ordenar)"),
    ("context", "lat. contextus (tecido em conjunto)"),
    ("strateg", "gr. stratēgía (condução estratégica)"),
    ("imper", "lat. imperium (comando/soberania)"),
    ("direct", "lat. dirigere (direcionar/guiar)"),
    ("poies", "gr. poíēsis (criação/produção)"),
    ("semiot", "gr. sēmeîon (signo/interpretação)"),
    ("paide", "gr. paideía (formação/ensino)"),
    ("cyber", "gr. kybernḗtēs (timoneiro/controle)"),
    ("heurist", "gr. heurískein (descobrir/atalho)"),
    ("ontol", "gr. ón/óntos (ser/entidades)"),
    ("logi", "gr. lógos (razão/discurso estruturado)"),
    ("crit", "gr. kritikós (julgar/discernir)"),
    ("inquisit", "lat. inquirere (examinar/questionar)"),
    ("verif", "lat. verum+facere (comprovar verdade)"),
    ("osint", "sigla: Open-Source Intelligence (fontes abertas)"),
    ("naturalist", "observação metódica como na história natural"),
    ("system", "gr. sýstēma (conjunto interligado)"),
    ("sistemic", "gr. sýstēma (relações entre partes)"),
    ("cetic", "gr. skeptikós (examinador/duvidador metódico)"),
    ("auditor", "lat. audire (examinar/escutar evidências)"),
    ("foco", "lat. focus (ponto de convergência)"),
    ("guard", "proteção e vigilância de limites"),
    ("util", "lat. utilis (útil/aplicável)"),
    ("multipl", "lat. multiplex (múltiplas camadas/funções)"),
)


def _fold(raw: Any) -> str:
    txt = str(raw or "").strip().lower()
    if not txt:
        return ""
    nfkd = unicodedata.normalize("NFKD", txt)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def clean_clade_name(raw: str) -> str:
    """Remove ícones/marcadores visuais e sufixos de contagem antes da busca."""
    txt = str(raw or "").strip()
    if not txt:
        return ""
    # Remove prefixos simbólicos (bullets, emojis simples, espaços)
    txt = re.sub(r"^[\s•●○◆◈▸►🐛🧭🔎⚖🛡⚔👑🧬🌿⚡]+", "", txt).strip()
    # Se vier no formato "Nome — descrição longa", usa o nome principal
    if " — " in txt:
        txt = txt.split(" — ", 1)[0].strip()
    # Remove prefixo textual explícito caso esteja concatenado
    txt = re.sub(r"^(?:Regnum|Phylum|Ordo|Familia|Reino|Filo|Ordem|Família)\s+", "", txt, flags=re.IGNORECASE).strip()
    return txt


def _norm_key(name: str) -> str:
    return re.sub(r"\s+", " ", _fold(clean_clade_name(name)))


def detect_rank_from_hint(orig_tooltip: str, depth: int) -> str:
    tip_u = _fold(orig_tooltip).upper()
    if "[REINO]" in tip_u or "REGNUM" in tip_u:
        return "regnum"
    if "[FILO]" in tip_u or "PHYLUM" in tip_u:
        return "phylum"
    if "[ORDEM]" in tip_u or "ORDO" in tip_u:
        return "ordo"
    if "[FAMILIA]" in tip_u or "FAMILIA " in tip_u:
        return "familia"
    if "[ESPECIE]" in tip_u or "[ARQUETIPO]" in tip_u:
        return "species"
    order = ("regnum", "phylum", "ordo", "familia", "species")
    return order[max(0, min(len(order) - 1, int(depth)))]


@dataclass(frozen=True)
class CladeExplanation:
    name: str
    rank_key: str
    rank_label: str
    rank_latin: str
    etymology: str
    why_this_name: str
    role_in_prompt: str
    linnaean_analogy: str
    parent_logic: str
    source_kind: str  # curated | auto_roots | generic
    warning: str = ""
    raw_subtitle: str = ""
    origin: str = ""

    def to_tooltip_html(self, *, is_light: bool = True) -> str:
        fg = "#11161D" if is_light else "#F8FAFC"
        muted = "#475569" if is_light else "#94A3B8"
        accent = "#9A3412" if is_light else "#38BDF8"
        warn_fg = "#991B1B" if is_light else "#FCA5A5"
        badge = "glossário curado" if self.source_kind == "curated" else (
            "análise morfológica" if self.source_kind == "auto_roots" else "sem verbete"
        )
        esc = html.escape
        sub_part = f" &middot; <span>{esc(self.raw_subtitle)}</span>" if self.raw_subtitle else ""
        warn_html = (
            f"<div style='margin-top:4px;color:{warn_fg};'><b>Aviso:</b> {esc(self.warning)}</div>"
            if self.warning else ""
        )
        origin_html = (
            f"<div style='margin-top:3px;color:{muted};font-size:10px;'>Origem: {esc(self.origin)} &middot; [{esc(badge)}]</div>"
            if self.origin else f"<div style='margin-top:3px;color:{muted};font-size:10px;'>Fonte: {esc(badge)}</div>"
        )
        parent_html = (
            f"<div style='margin-top:3px;'><b>Hierarquia:</b> {esc(self.parent_logic)}</div>"
            if self.parent_logic else ""
        )
        return (
            f"<div style='color:{fg};max-width:410px;font-size:11px;line-height:1.35;'>"
            f"<div style='font-weight:700;color:{accent};'>[{esc(self.rank_label.upper())} &middot; {esc(self.rank_latin)}] {esc(self.name)}{sub_part}</div>"
            f"<div style='margin-top:4px;'><b>Etimologia:</b> {esc(self.etymology)}</div>"
            f"<div style='margin-top:3px;'><b>Por que esse nome:</b> {esc(self.why_this_name)}</div>"
            f"{parent_html}"
            f"<div style='margin-top:3px;'><b>Função no prompt:</b> {esc(self.role_in_prompt)}</div>"
            f"{warn_html}"
            f"{origin_html}"
            f"</div>"
        )

    def to_panel_html(self, *, is_light: bool = True) -> str:
        fg = "#11161D" if is_light else "#F8FAFC"
        muted = "#475569" if is_light else "#94A3B8"
        accent = "#9A3412" if is_light else "#38BDF8"
        warn_fg = "#991B1B" if is_light else "#FCA5A5"
        esc = html.escape
        badge = "Curado" if self.source_kind == "curated" else (
            "Auto (raízes)" if self.source_kind == "auto_roots" else "Genérico"
        )
        warn_html = (
            f" &nbsp;|&nbsp; <span style='color:{warn_fg};'><b>⚠ {esc(self.warning)}</b></span>"
            if self.warning else ""
        )
        parent_html = f" &nbsp;&bull;&nbsp; <b>Acima:</b> {esc(self.parent_logic)}" if self.parent_logic else ""
        return (
            f"<div style='color:{fg};font-size:11px;line-height:1.32;'>"
            f"<b style='color:{accent};'>[{esc(self.rank_label)} &middot; {esc(self.rank_latin)}] {esc(self.name)}</b>"
            f" <span style='color:{muted};'>({esc(badge)})</span>{warn_html}<br/>"
            f"<b>Etimologia:</b> {esc(self.etymology)} &nbsp;&bull;&nbsp; "
            f"<b>Motivo:</b> {esc(self.why_this_name)}{parent_html}<br/>"
            f"<b>No prompt:</b> {esc(self.role_in_prompt)} "
            f"<span style='color:{muted};'>— nível taxonômico: {esc(self.linnaean_analogy)}</span>"
            f"</div>"
        )


def _auto_morph_roots(norm_name: str) -> list[str]:
    hits: list[str] = []
    seen: set[str] = set()
    for root, desc in MORPH_ROOTS:
        if root in norm_name and desc not in seen:
            seen.add(desc)
            hits.append(desc)
    return hits


def _extract_origin(orig_tooltip: str) -> str:
    m = re.search(r"M[oó]dulo:\s*([^\n\r<]+)", str(orig_tooltip or ""), flags=re.IGNORECASE)
    return m.group(1).strip() if m else ""


def explain_node(
    raw_name: str,
    rank_key: str,
    *,
    parent_chain: Sequence[str] = (),
    raw_subtitle: str = "",
    orig_tooltip: str = "",
    extra_glossary: Mapping[str, Mapping[str, str]] | None = None,
) -> CladeExplanation:
    name = clean_clade_name(raw_name) or str(raw_name or "").strip()
    rkey = rank_key if rank_key in RANK_META else "species"
    rmeta = RANK_META[rkey]
    key = _norm_key(name)
    origin = _extract_origin(orig_tooltip)

    entry: Mapping[str, str] | None = None
    if extra_glossary:
        entry = extra_glossary.get(key)
    if entry is None:
        entry = CURATED_CLADES.get(key)

    cleaned_parents = [clean_clade_name(p) for p in parent_chain if clean_clade_name(p)]
    if cleaned_parents:
        path_txt = " › ".join(cleaned_parents)
        parent_logic = f"Subordinado a {path_txt} — especializa o escopo do nível acima."
    else:
        parent_logic = "Nó raiz da taxonomia (agrupa múltiplos Filos, Ordens e Famílias)."

    warning = ""
    if cleaned_parents and rkey != "species":
        if _norm_key(cleaned_parents[-1]) == key:
            warning = (
                f"Nome repetido com o nível acima ({cleaned_parents[-1]}); "
                "vale diferenciar Ordem e Família para evitar ambiguidade."
            )

    if entry is not None:
        return CladeExplanation(
            name=name,
            rank_key=rkey,
            rank_label=rmeta["label"],
            rank_latin=rmeta["latin"],
            etymology=entry["etymology"],
            why_this_name=entry["why"],
            role_in_prompt=entry["role"],
            linnaean_analogy=rmeta["meaning"],
            parent_logic=parent_logic,
            source_kind="curated",
            warning=warning,
            raw_subtitle=str(raw_subtitle or "").strip(),
            origin=origin,
        )

    roots = _auto_morph_roots(key)
    if roots:
        return CladeExplanation(
            name=name,
            rank_key=rkey,
            rank_label=rmeta["label"],
            rank_latin=rmeta["latin"],
            etymology="Raízes detectadas: " + "; ".join(roots) + ".",
            why_this_name=(
                "Análise morfológica automática — adicione um verbete explícito em "
                "src/synth_prompt/core/taxonomy_glossary.py para personalizar o motivo."
            ),
            role_in_prompt=rmeta["meaning"],
            linnaean_analogy=rmeta["meaning"],
            parent_logic=parent_logic,
            source_kind="auto_roots",
            warning=warning,
            raw_subtitle=str(raw_subtitle or "").strip(),
            origin=origin,
        )

    return CladeExplanation(
        name=name,
        rank_key=rkey,
        rank_label=rmeta["label"],
        rank_latin=rmeta["latin"],
        etymology="Termo sem verbete cadastrado no glossário atual.",
        why_this_name=(
            "Rótulo customizado ou ramo ainda não documentado em taxonomy_glossary.py."
        ),
        role_in_prompt=rmeta["meaning"],
        linnaean_analogy=rmeta["meaning"],
        parent_logic=parent_logic,
        source_kind="generic",
        warning=warning,
        raw_subtitle=str(raw_subtitle or "").strip(),
        origin=origin,
    )
