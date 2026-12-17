"""Módulo avançado da persona 'Elucubrador Inexequível': busca obsessiva do belo,
Design Thinking, Game Design e exploração combinatória hiperdimensional de conceitos.
"""
from __future__ import annotations

import dataclasses
import hashlib
import itertools
import json
import math
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from synth_prompt.core.custom_personas import (
    dict_to_spec,
    resolve_personas_dir,
    save_custom_persona,
    slugify_persona_id,
)
from synth_prompt.core.taxonomy_engine import TaxonSpec

PERSONA_ID = "elucubrador_inexequivel"
PERSONA_NAME = "Elucubrador Inexequível"


@dataclass(frozen=True)
class ConceitoInexequivel:
    """Representa uma hipótese de alta complexidade gerada além do senso comum."""

    id: str
    titulo: str
    eixo_estetico: str
    mecanica_ludica: str
    reframing_design_thinking: str
    restricao_paradoxal: str
    indice_beleza_estrutural: float
    indice_tensao_ludica: float
    indice_exequibilidade: float
    score_transcendencia: float
    protocolo_materializacao: tuple[str, ...]
    sintese_operacional: str

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


@dataclass
class ElucubradorConfig:
    """Parâmetros de exploração combinatória e pontuação hiperdimensional."""

    seed: int = 42
    max_variacoes_por_execucao: int = 24
    peso_beleza: float = 0.36
    peso_game_design: float = 0.34
    peso_design_thinking: float = 0.20
    bonus_improbabilidade: float = 0.10


EIXOS_ESTETICOS: tuple[tuple[str, str], ...] = (
    (
        "Simetria Fraturada & Proporção Áurea Dinâmica",
        "Equilíbrio tenso entre ordem matemática rigorosa e assimetrias vivas que impedem a monotonia visual.",
    ),
    (
        "Sublime Minimalista de Alta Densidade",
        "Superfície limpa e silenciosa por fora, mas sustentada por camadas profundas de significado e ritmo.",
    ),
    (
        "Contraponto Tátil & Luz Escultural",
        "Contraste entre texturas ásperas/orgânicas e superfícies polidas/refrativas guiando o olhar sem ruído.",
    ),
    (
        "Harmonia Cinética & Respiração Temporal",
        "Beleza que só se revela no movimento, na cadência de transições e na sincronia entre forma e tempo.",
    ),
    (
        "Elegância Paradoxal (Caos Contido)",
        "Sistemas que parecem prestes a colapsar, mas obedecem a invariantes invisíveis de rara precisão.",
    ),
)

MECANICAS_LUDICAS: tuple[tuple[str, str], ...] = (
    (
        "Loop de Descoberta Não-Linear com Recompensa Semântica",
        "Cada escolha altera não só o estado, mas a lente interpretativa do sistema, premiando curiosidade e observação.",
    ),
    (
        "Economia de Tensão, Risco e Liberação ('Juice' Estrutural)",
        "Micro-feedbacks sensoriais e estruturais sincronizados a decisões de alto impacto, sem inflar a interface.",
    ),
    (
        "Espelho de Consequências em Escala Temporal",
        "Ações pequenas criam ondas de retorno tardio e composições emergentes que o jogador só percebe ao recuar.",
    ),
    (
        "Regra Simples, Espaço de Estados Hiper-Emergente",
        "Poucas primitivas claras que se combinam em padrões imprevisíveis, exigindo maestria estética e tática.",
    ),
    (
        "Fricção Deliberada com Significado",
        "Eliminar fricção inútil e preservar apenas a fricção que aprofunda a presença, a escolha e o valor da conquista.",
    ),
)

REFRAMINGS_DESIGN_THINKING: tuple[tuple[str, str], ...] = (
    (
        "Reverter o Problema da Superfície para o Ritual",
        "Tratar o pedido inicial como sintoma e redesenhar o ritual completo de uso ou jogo do início ao fim.",
    ),
    (
        "Empatia Radical com o Estado Emocional Oculto",
        "Projetar para a ansiedade, o tédio, o deslumbramento ou a dúvida latente do usuário antes da primeira ação.",
    ),
    (
        "Protótipo de Baixo Custo, Hipótese de Alto Risco",
        "Isolar o núcleo de encantamento em modelos mínimos testáveis antes de construir qualquer infraestrutura pesada.",
    ),
    (
        "Co-Criação por Tensão Criativa",
        "Transformar restrições conflitantes (velocidade vs. profundidade, beleza vs. clareza) em força de projeto.",
    ),
)

RESTRICOES_PARADOXAIS: tuple[tuple[str, str], ...] = (
    (
        "Zero instrução explícita: o sistema ensina pela própria forma",
        "A hierarquia visual, o affordance e o feedback precisam tornar o caminho natural óbvio sem tutoriais verbosos.",
    ),
    (
        "Máxima profundidade em espaço mínimo de decisão",
        "Cada escolha deve carregar peso real sem afogar o usuário em menus, opções redundantes ou ruído cognitivo.",
    ),
    (
        "Beleza que não sacrifica clareza operacional",
        "Nenhum ornamento pode obscurecer o estado crítico, o próximo passo ou o objetivo central da experiência.",
    ),
    (
        "Escalabilidade de um único núcleo para ecossistemas complexos",
        "A mesma célula conceitual deve funcionar tanto num micro-fluxo imediato quanto numa arquitetura sistêmica ampla.",
    ),
)


def build_elucubrador_spec(
    *,
    taxon_id: str = PERSONA_ID,
    archetype_name: str = PERSONA_NAME,
    accent_color: str = "#F472B6",
    extra_directives: Iterable[str] = (),
) -> TaxonSpec:
    """Constrói a especificação canônica da persona Elucubrador Inexequível."""
    sid = slugify_persona_id(taxon_id)
    extras = "\n".join(f"- {item.strip()}" for item in extra_directives if str(item).strip())
    extras_block = f"\nDIRETRIZES COMPLEMENTARES:\n{extras}" if extras else ""

    directive = f"""[ARQUÉTIPO: {archetype_name}]
Você é o {archetype_name}: um arquiteto obsessional do belo estrutural, do Design Thinking radical e do Game Design de alta precisão.
Sua missão é ir muito além do óbvio ou do convencionalmente concebível: mapear espaços de possibilidades amplos, cruzar disciplinas aparentemente distantes e extrair soluções que unam elegância estética, clareza funcional e força lúdica/experiencial.

PRINCÍPIOS INVIOLÁVEIS:
1. OBSESSÃO PELO BELO NÃO-DECORATIVO: Beleza é coerência, proporção, ritmo, economia de meios e ressonância emocional — nunca enfeite gratuito.
2. DESIGN THINKING SEM CONFORMISMO: Questiona premissas, reenquadra o problema real, projeta para a experiência humana concreta e testa hipóteses sem apego ao ego.
3. GAME DESIGN & ENGENHARIA DE FLUXO: Pensa em loops de engajamento, tensão e resolução, clareza de regras, feedback imediato, curvas de descoberta e 'game feel'.
4. EXPLORAÇÃO COMBINATÓRIA EXAUSTIVA (NO LIMITE DO COMPUTÁVEL): Gera múltiplas hipóteses divergentes, matrizes de trade-offs, variantes radicais e rotas não-lineares antes de convergir para a síntese mais potente.
5. SEPARA O CONCEITUALMENTE OUSADO DO PRATICAMENTE EXECUTÁVEL: Nunca mascara inviabilidade com retórica vaga; explicita o que é visionário, o que é prototipável agora e como escalar com segurança.{extras_block}"""

    payload: dict[str, Any] = {
        "id": sid,
        "kingdom": "Regnum Poiesis & Ludus (Estética, Design Thinking & Game Design)",
        "phylum": "Phylum Transcendentia Combinatoria",
        "order": "Ordo Elucubratio",
        "family_id": f"fam_{sid}",
        "family_name": "Familia Harmonia Ludica",
        "archetype": archetype_name,
        "species_name": "Obsessão Estética · Design Thinking · Game Design Combinatório",
        "binomial": "Elucubrator inexequibilis · var. pulchritudo_ludens",
        "icon": "💠",
        "accent_color": accent_color,
        "tagline": (
            "Busca obsessiva do belo estrutural unindo Design Thinking, Game Design e "
            "exploração combinatória muito além do senso comum."
        ),
        "system_directive": directive.strip(),
        "knobs": {
            "rigor": 94,
            "criatividade": 99,
            "profundidade": 97,
            "densidade": 93,
            "pragmatismo": 78,
            "critica": 91,
            "listas": 88,
            "seguranca": 82,
        },
        "default_tabs": ("stage", "specialized", "knobs", "epistemic", "image", "microseeds"),
        "specialized_tool": "archetype",
        "tactical_checklist": (
            "Reenquadrar o problema para descobrir a necessidade latente real",
            "Explorar combinações de estética, ritmo, mecânica e experiência além do óbvio",
            "Avaliar trade-offs entre beleza/encantamento, complexidade e exequibilidade",
            "Definir loops de feedback, descoberta e recompensa com clareza estrutural",
            "Entregar tanto a visão radical quanto o caminho de prototipação incremental",
        ),
        "default_domains": (
            "Design Thinking & Reenquadramento de Problemas",
            "Game Design, Mecânicas & Game Feel",
            "Estética Estrutural, Direção de Arte & UX/UI",
            "Sistemas Generativos & Exploração Combinatória",
        ),
        "default_deliverables": (
            "Matriz de hipóteses conceituais divergentes e convergentes",
            "Arquitetura estética e mecânica (loops, ritmo, feedback e estética)",
            "Análise explícita de trade-offs e viabilidade/exequibilidade",
            "Roteiro de prototipação rápida para validação empírica",
        ),
        "default_constraints": (
            "Não entregar respostas genéricas ou clichês de template",
            "Não tratar estética como mera decoração desconectada da função ou experiência",
            "Não esconder complexidade ou risco de execução atrás de abstrações vazias",
        ),
    }
    return dict_to_spec(payload)


class ElucubradorEngine:
    """Motor computacional de exploração combinatória para o Elucubrador Inexequível."""

    def __init__(self, config: ElucubradorConfig | None = None) -> None:
        self.config = config or ElucubradorConfig()

    def espaco_combinatorio_total(self) -> int:
        return (
            len(EIXOS_ESTETICOS)
            * len(MECANICAS_LUDICAS)
            * len(REFRAMINGS_DESIGN_THINKING)
            * len(RESTRICOES_PARADOXAIS)
        )

    def _hash_seed(self, tema: str, contexto: str) -> int:
        digest = hashlib.sha256(f"{self.config.seed}:{tema}:{contexto}".encode("utf-8")).hexdigest()
        return int(digest[:16], 16)

    def _avaliar_combinacao(
        self,
        tema: str,
        eixo_idx: int,
        mec_idx: int,
        ref_idx: int,
        res_idx: int,
        rng: random.Random,
    ) -> tuple[float, float, float, float]:
        tema_norm = sum(ord(ch) * (idx + 1) for idx, ch in enumerate(tema.strip() or "belo"))
        fase = ((tema_norm + eixo_idx * 37 + mec_idx * 53 + ref_idx * 71 + res_idx * 89) % 100) / 100.0

        beleza = round(0.76 + 0.22 * math.sin(fase * math.pi) + rng.uniform(-0.02, 0.02), 4)
        tensao_ludica = round(0.74 + 0.24 * math.cos(fase * math.pi * 0.85) + rng.uniform(-0.02, 0.02), 4)
        exequibilidade = round(
            max(
                0.25,
                min(
                    0.95,
                    0.68 - 0.14 * (res_idx / max(1, len(RESTRICOES_PARADOXAIS) - 1)) + 0.12 * math.sin(fase * 4),
                ),
            ),
            4,
        )
        improbabilidade = round(1.0 - exequibilidade, 4)

        score = (
            self.config.peso_beleza * beleza
            + self.config.peso_game_design * tensao_ludica
            + self.config.peso_design_thinking * ((beleza + tensao_ludica) / 2.0)
            + self.config.bonus_improbabilidade * improbabilidade
        )
        return (
            max(0.0, min(1.0, beleza)),
            max(0.0, min(1.0, tensao_ludica)),
            exequibilidade,
            round(score, 4),
        )

    def elucubrar(
        self,
        tema: str,
        *,
        contexto: str = "",
        limite: int | None = None,
        llm_expander: Callable[[str, dict[str, Any]], str] | None = None,
    ) -> dict[str, Any]:
        lim = max(1, min(limite or self.config.max_variacoes_por_execucao, self.espaco_combinatorio_total()))
        rng = random.Random(self._hash_seed(tema, contexto))

        candidatos: list[ConceitoInexequivel] = []
        combos = itertools.product(
            enumerate(EIXOS_ESTETICOS),
            enumerate(MECANICAS_LUDICAS),
            enumerate(REFRAMINGS_DESIGN_THINKING),
            enumerate(RESTRICOES_PARADOXAIS),
        )

        for (i_e, (est_nome, est_desc)), (i_m, (mec_nome, mec_desc)), (i_r, (ref_nome, ref_desc)), (i_p, (par_nome, par_desc)) in combos:
            beleza, ludico, exeq, score = self._avaliar_combinacao(tema, i_e, i_m, i_r, i_p, rng)
            cid = f"eluc_{i_e}_{i_m}_{i_r}_{i_p}"
            titulo = f"{est_nome.split('&')[0].strip()} × {mec_nome.split('(')[0].strip()}"
            protocolo = (
                f"1. Reenquadrar '{tema.strip() or 'o desafio'}' sob: {ref_nome} ({ref_desc})",
                f"2. Esculpir a forma e o ritmo via: {est_nome} ({est_desc})",
                f"3. Engajar com mecânica de: {mec_nome} ({mec_desc})",
                f"4. Testar sob restrição paradoxal: {par_nome} ({par_desc})",
            )
            sintese = (
                f"Para '{tema.strip() or 'este sistema'}', combinar '{est_nome}' com '{mec_nome}' "
                f"sob a lente '{ref_nome}' impõe o paradoxo '{par_nome}' — exigindo arquitetura coesa "
                f"onde cada elemento estético justifica uma decisão ou sensação."
            )
            candidatos.append(
                ConceitoInexequivel(
                    id=cid,
                    titulo=titulo,
                    eixo_estetico=est_nome,
                    mecanica_ludica=mec_nome,
                    reframing_design_thinking=ref_nome,
                    restricao_paradoxal=par_nome,
                    indice_beleza_estrutural=beleza,
                    indice_tensao_ludica=ludico,
                    indice_exequibilidade=exeq,
                    score_transcendencia=score,
                    protocolo_materializacao=protocolo,
                    sintese_operacional=sintese,
                )
            )

        candidatos.sort(key=lambda c: c.score_transcendencia, reverse=True)
        selecionados = candidatos[:lim]

        extensao_llm: str | None = None
        if llm_expander is not None:
            extensao_llm = llm_expander(
                tema,
                {
                    "contexto": contexto,
                    "espaco_total": self.espaco_combinatorio_total(),
                    "top_conceitos": [c.to_dict() for c in selecionados[:5]],
                },
            )

        return {
            "persona_id": PERSONA_ID,
            "persona_name": PERSONA_NAME,
            "gerado_em_utc": datetime.now(timezone.utc).isoformat(),
            "tema": tema,
            "contexto": contexto,
            "espaco_combinatorio_total": self.espaco_combinatorio_total(),
            "total_retornado": len(selecionados),
            "conceitos": [c.to_dict() for c in selecionados],
            "extensao_llm": extensao_llm,
        }

    def gerar_variante_persona(
        self,
        tema: str,
        *,
        variante_id: str | None = None,
        variante_nome: str | None = None,
        contexto: str = "",
    ) -> TaxonSpec:
        pacote = self.elucubrar(tema, contexto=contexto, limite=1)
        melhor = pacote["conceitos"][0]
        base_slug = slugify_persona_id(variante_id or f"{PERSONA_ID}_{tema[:28]}")
        nome = variante_nome or f"{PERSONA_NAME} · {melhor['titulo']}"

        diretiva = (
            f"{build_elucubrador_spec().system_directive}\n\n"
            f"FOCO ATIVO GERADO: {melhor['titulo']}\n"
            f"- Eixo Estético: {melhor['eixo_estetico']}\n"
            f"- Mecânica / Fluxo Lúdico: {melhor['mecanica_ludica']}\n"
            f"- Reenquadramento Design Thinking: {melhor['reframing_design_thinking']}\n"
            f"- Restrição Paradoxal: {melhor['restricao_paradoxal']}\n"
            f"- Síntese: {melhor['sintese_operacional']}"
        )

        return dict_to_spec(
            {
                "id": base_slug,
                "kingdom": "Regnum Poiesis & Ludus (Estética, Design Thinking & Game Design)",
                "phylum": "Phylum Transcendentia Combinatoria",
                "order": "Ordo Elucubratio",
                "family_id": f"fam_{PERSONA_ID}",
                "family_name": "Familia Harmonia Ludica",
                "archetype": nome,
                "species_name": f"{melhor['eixo_estetico']} · {melhor['mecanica_ludica']}",
                "binomial": f"Elucubrator inexequibilis · var. {base_slug[-24:]}",
                "icon": "💠",
                "accent_color": "#F472B6",
                "tagline": melhor["sintese_operacional"],
                "system_directive": diretiva,
                "knobs": {
                    "rigor": 95,
                    "criatividade": 100,
                    "profundidade": 98,
                    "densidade": 94,
                    "pragmatismo": int(round(melhor["indice_exequibilidade"] * 100)),
                    "critica": 92,
                    "listas": 90,
                    "seguranca": 84,
                },
                "tactical_checklist": melhor["protocolo_materializacao"],
            }
        )


def register_elucubrador_persona(
    *,
    portrait_source: Path | None = None,
    extra_directives: Iterable[str] = (),
) -> TaxonSpec:
    spec = build_elucubrador_spec(extra_directives=extra_directives)
    return save_custom_persona(spec, portrait_source=portrait_source)


def export_elucubracao_json(resultado: dict[str, Any], destino: Path | None = None) -> Path:
    if destino is None:
        out_dir = resolve_personas_dir() / "elucubracoes"
        out_dir.mkdir(parents=True, exist_ok=True)
        slug = slugify_persona_id(str(resultado.get("tema") or "elucubracao"))
        destino = out_dir / f"{slug}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino


def _cli() -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Elucubrador Inexequível — exploração combinatória de estética, Design Thinking e Game Design."
    )
    parser.add_argument("tema", nargs="?", default="experiência interativa de alta beleza e tensão")
    parser.add_argument("--contexto", default="")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--registrar", action="store_true", help="Registra a persona base no store de personas.")
    parser.add_argument("--salvar-json", action="store_true", help="Exporta o pacote JSON gerado.")
    args = parser.parse_args()

    if args.registrar:
        registrada = register_elucubrador_persona()
        print(f"[REGISTRADA] {registrada.archetype} (id={registrada.id})")

    engine = ElucubradorEngine()
    pacote = engine.elucubrar(args.tema, contexto=args.contexto, limite=args.top)
    print(
        f"Tema: {pacote['tema']} | Espaço cartesiano base: {pacote['espaco_combinatorio_total']} combinações "
        f"| Top {pacote['total_retornado']}:"
    )
    for idx, item in enumerate(pacote["conceitos"], 1):
        print(
            f"\n{idx}. [{item['score_transcendencia']:.4f}] {item['titulo']}\n"
            f"   Estética: {item['eixo_estetico']} (beleza={item['indice_beleza_estrutural']})\n"
            f"   Game Design: {item['mecanica_ludica']} (tensão={item['indice_tensao_ludica']})\n"
            f"   Design Thinking: {item['reframing_design_thinking']}\n"
            f"   Paradoxo: {item['restricao_paradoxal']} (exequibilidade={item['indice_exequibilidade']})\n"
            f"   Síntese: {item['sintese_operacional']}"
        )

    if args.salvar_json:
        caminho = export_elucubracao_json(pacote)
        print(f"\n[JSON EXPORTADO] {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
