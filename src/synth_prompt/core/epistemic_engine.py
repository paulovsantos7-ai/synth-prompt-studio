"""Motor Epistêmico Experimental: Mecânica, Cibernética, Heurística, Hermenêutica, Ontológica e Paradigmática (v1.1.0)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class EpistemicAxis:
    id: str
    title: str
    icon: str
    color: str
    short_metaphor: str
    core_question: str
    default_intensity: int
    concepts: tuple[str, ...]


EPISTEMIC_AXES: tuple[EpistemicAxis, ...] = (
    EpistemicAxis(
        id="mecanica",
        title="Mecânica",
        icon="⚙️",
        color="#F59E0B",
        short_metaphor="Forças, massa, atrito, torque e pontos de ruptura.",
        core_question="Onde está a força motriz, o atrito oculto e o limite estrutural de carga?",
        default_intensity=65,
        concepts=(
            "Vetor resultante (forças pró vs. contra)",
            "Massa & inércia (o que resiste à mudança)",
            "Atrito & perdas dissipativas no processo",
            "Alavanca & torque (menor força, maior efeito)",
            "Graus de liberdade e restrições rígidas",
            "Ponto de ruptura / fadiga sob carga extrema",
            "Ressonância & amortecimento de oscilações",
        ),
    ),
    EpistemicAxis(
        id="cibernetica",
        title="Cibernética",
        icon="🔁",
        color="#10B981",
        short_metaphor="Feedback, controle, homeostase e variedade requisita.",
        core_question="Como o sistema se mede, corrige desvios e absorve perturbações externas?",
        default_intensity=70,
        concepts=(
            "Loop de feedback negativo (estabilização)",
            "Loop de feedback positivo (amplificação / runaway)",
            "Lei da Variedade Requisita (Ashby)",
            "Cadeia Sensor → Controlador → Atuador",
            "Atrasos / latência de sinal entre ação e resposta",
            "Razão Sinal vs. Ruído e filtragem",
            "Homeostase e mecanismos de auto-correção",
        ),
    ),
    EpistemicAxis(
        id="heuristica",
        title="Heurística",
        icon="🧭",
        color="#38BDF8",
        short_metaphor="Poda do espaço de busca, atalhos controlados e Pareto.",
        core_question="Qual atalho rigoroso entrega 80% do valor sem exaurir o espaço de busca?",
        default_intensity=75,
        concepts=(
            "Pareto 80/20 (cortar esforço de baixo retorno)",
            "Navalha de Occam (hipótese/solução mais simples)",
            "Satisficing (critério de suficiência verificável)",
            "Exploração vs. Explotação (calibrar descoberta)",
            "Inversão de Jacobi (resolver de trás para frente)",
            "Poda agressiva de ramos inviáveis",
            "Vieses conhecidos e regra de mitigação",
        ),
    ),
    EpistemicAxis(
        id="hermeneutica",
        title="Hermenêutica",
        icon="📜",
        color="#A855F7",
        short_metaphor="Círculo parte↔todo, contexto, polissemia e subtexto.",
        core_question="O que o texto/sinal realmente significa quando cruzado com seu contexto?",
        default_intensity=60,
        concepts=(
            "Círculo hermenêutico (parte explica o todo e vice-versa)",
            "Fusão de horizontes (traduzir jargões entre mundos)",
            "Pré-compreensão & pressupostos silenciosos",
            "Polissemia & ambiguidade lexical crítica",
            "Leitura em 3 camadas: literal / estrutural / subtextual",
            "Intenção do emissor vs. efeito real no receptor",
            "Silêncios & ausências significativas no discurso",
        ),
    ),
    EpistemicAxis(
        id="ontologica",
        title="Ontológica",
        icon="🔷",
        color="#22D3EE",
        short_metaphor="Entidades reais, relações, axiomas e fronteiras.",
        core_question="Quais objetos realmente existem aqui, como se relacionam e o que é invariante?",
        default_intensity=70,
        concepts=(
            "Inventário mínimo de entidades (o que existe)",
            "Grafo de relações, posse e dependências",
            "Axiomas e invariantes inegociáveis do domínio",
            "Fronteira clara de escopo (dentro vs. fora)",
            "Detectar reificação indevida (abstração tratada como coisa)",
            "Taxonomia enxuta sem categorias sobrepostas",
            "Condições de identidade, versão e mudança",
        ),
    ),
    EpistemicAxis(
        id="paradigmatica",
        title="Paradigmática",
        icon="🌌",
        color="#F43F5E",
        short_metaphor="Modelos mentais (Kuhn), anomalias e saltos de paradigma.",
        core_question="Qual dogma invisível governa a análise e que anomalia exige outro modelo?",
        default_intensity=55,
        concepts=(
            "Mapear o paradigma dominante atual",
            "Listar anomalias persistentes que o modelo não explica",
            "Expor premissas invisíveis / dogmas herdados",
            "Incomensurabilidade entre escolas concorrentes",
            "Inversão de Gestalt (re-enquadramento radical)",
            "Separar melhoria incremental vs. ruptura estrutural",
            "Definir o novo vocabulário operacional proposto",
        ),
    ),
)

EPISTEMIC_BY_ID: dict[str, EpistemicAxis] = {a.id: a for a in EPISTEMIC_AXES}

EPISTEMIC_PRESETS: dict[str, tuple[str, dict[str, int]]] = {
    "dinamico": (
        "⚙️🔁 Dinâmica (Mecânica+Cibernética)",
        {"mecanica": 90, "cibernetica": 95, "heuristica": 60, "hermeneutica": 0, "ontologica": 50, "paradigmatica": 0},
    ),
    "conceitual": (
        "🔷📜 Auditoria (Ontológica+Hermenêutica)",
        {"mecanica": 0, "cibernetica": 0, "heuristica": 45, "hermeneutica": 90, "ontologica": 95, "paradigmatica": 60},
    ),
    "ruptura": (
        "🌌🧭 Ruptura (Paradigmática+Heurística)",
        {"mecanica": 45, "cibernetica": 0, "heuristica": 90, "hermeneutica": 50, "ontologica": 40, "paradigmatica": 95},
    ),
    "hexagrama": (
        "HEX Hexagrama (Todas 6 Ativas)",
        {"mecanica": 75, "cibernetica": 80, "heuristica": 80, "hermeneutica": 70, "ontologica": 80, "paradigmatica": 70},
    ),
    "limpar": (
        "🧹 Desativar Todas",
        {"mecanica": 0, "cibernetica": 0, "heuristica": 0, "hermeneutica": 0, "ontologica": 0, "paradigmatica": 0},
    ),
}

COUPLING_RULES: tuple[tuple[frozenset[str], str, str], ...] = (
    (
        frozenset({"mecanica", "cibernetica"}),
        "Dinâmica de Controle",
        "Cruza forças e limites físicos com loops de feedback, latência e estabilização.",
    ),
    (
        frozenset({"hermeneutica", "ontologica"}),
        "Crítica Conceitual",
        "Separa coisas reais e invariantes de rótulos ambíguos, polissemia e reificação.",
    ),
    (
        frozenset({"heuristica", "paradigmatica"}),
        "Ruptura de Espaço de Busca",
        "Usa atalhos de poda para abandonar o modelo dominante e testar outro enquadramento.",
    ),
    (
        frozenset({"cibernetica", "ontologica"}),
        "Governança de Fronteiras",
        "Define quem observa, quem atua e quais invariantes nunca podem ser violados.",
    ),
    (
        frozenset({"mecanica", "heuristica"}),
        "Engenharia de Alavancagem",
        "Aplica Pareto diretamente sobre o ponto de maior torque e menor atrito.",
    ),
    (
        frozenset({"hermeneutica", "paradigmatica"}),
        "Arqueologia de Premissas",
        "Revela o que o discurso toma por óbvio apenas por causa do paradigma vigente.",
    ),
)

ENGINE_ONTOLOGY_LAYERS: tuple[tuple[str, str, str, str], ...] = (
    (
        "1. Motor (Kernel)",
        "Estúdio SYNTH-PROMPT",
        "App PyQt6",
        "Dono do conhecimento e da orquestração: gerencia estado, UI, compilação, histórico e acoplamentos.",
    ),
    (
        "2. Bibliotecas (Asset Packs)",
        "Pacotes Modulares .ZIP",
        "manifest.json em .zip",
        "Cada pacote é uma biblioteca independente de táxons/checklists. Pode ser carregada ou descarregada sem perder o projeto.",
    ),
    (
        "3. Agentes (Prefabs)",
        "Táxons / Arquétipos",
        "Entradas taxonômicas",
        "Interfaces executáveis que consultam uma ou mais bibliotecas e pré-calibram knobs, abas e protocolos.",
    ),
    (
        "4. Lentes (Physics/Shaders)",
        "Motor Epistêmico (6 eixos)",
        "Mecânica · Cibernética · ...",
        "Regras experimentais que distorcem e aprofundam como o agente raciocina sobre o mesmo problema.",
    ),
    (
        "5. Projeto (Scene / Save)",
        "Arquivo de Projeto",
        ".synthproj (ZIP)",
        "Estado completo salvável e recarregável com checkpoints (save-points), notas e bibliotecas requeridas.",
    ),
    (
        "6. Build (Runtime Output)",
        "Prompt Compilado",
        "Clipboard / Markdown",
        "Artefato final pronto para executar em um LLM e transformar conhecimento bruto em resultado verificável.",
    ),
)


def evaluate_couplings(active_ids: set[str]) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if len(active_ids) == len(EPISTEMIC_AXES):
        found.append((
            "Síntese Hiper-Epistêmica (Hexagrama Completo)",
            "Todas as 6 lentes operando acopladas: força, controle, atalho, sentido, ser e paradigma.",
        ))
    for req, title, desc in COUPLING_RULES:
        if req.issubset(active_ids):
            found.append((title, desc))
    return found


def intensity_tier(val: int) -> str:
    if val >= 85:
        return "DOMINANTE"
    if val >= 60:
        return "FORTE"
    if val >= 30:
        return "MODERADA"
    return "SUTIL"


def default_epistemic_state() -> dict[str, Any]:
    axes: dict[str, Any] = {}
    for axis in EPISTEMIC_AXES:
        default_on = axis.id in ("cibernetica", "heuristica", "ontologica")
        axes[axis.id] = {
            "enabled": default_on,
            "intensity": axis.default_intensity,
            "concepts": list(axis.concepts[:2]),
        }
    return {"axes": axes}


def compile_epistemic_directive(state: dict[str, Any]) -> str:
    axes_state = dict(state.get("axes", {}))
    active_ids: set[str] = set()
    segments: list[str] = []

    for axis in EPISTEMIC_AXES:
        entry = axes_state.get(axis.id, {})
        if not isinstance(entry, dict) or not entry.get("enabled"):
            continue
        intensity = max(0, min(100, int(entry.get("intensity", axis.default_intensity))))
        if intensity <= 0:
            continue
        active_ids.add(axis.id)
        concepts = [str(c) for c in entry.get("concepts", []) if str(c).strip()]
        c_txt = "; ".join(concepts) if concepts else axis.core_question
        segments.append(f"{axis.title.upper()}({intensity}%/{intensity_tier(intensity)}): {c_txt}")

    if not segments:
        return ""

    couplings = evaluate_couplings(active_ids)
    header = "[MOTOR EPISTÊMICO EXPERIMENTAL — APROXIMAÇÕES OPERACIONAIS]"
    body = " || ".join(segments)
    if couplings:
        c_names = ", ".join(name for name, _ in couplings[:4])
        return f"{header} {body} || ACOPLAMENTOS ATIVOS: {c_names}"
    return f"{header} {body}"
