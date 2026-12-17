"""Catálogo ampliado de Microseeds (32 lentes ortogonais) e Diretrizes de Design."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass(frozen=True)
class DesignGuideline:
    id: str
    group: str
    name: str
    rules: str


@dataclass(frozen=True)
class Microseed:
    id: str
    category: str
    label: str
    output_format: str
    prompt: str
    requires_design_list: bool = False
    tags: tuple[str, ...] = field(default_factory=tuple)


DESIGN_GUIDELINES: list[DesignGuideline] = [
    DesignGuideline(
        id="apple_hig",
        group="Design Systems",
        name="Apple Human Interface Guidelines (HIG)",
        rules="Priorize clareza, deferência ao conteúdo e hierarquia espacial; elimine cromo visual supérfluo, use controles reconhecíveis e feedback imediato.",
    ),
    DesignGuideline(
        id="material_3",
        group="Design Systems",
        name="Material Design 3 (M3)",
        rules="Use superfícies tonais em vez de sombras pesadas, tokens semânticos (primary/surface/outline), escala tipográfica consistente e estados explícitos (hover/focus/pressed/disabled).",
    ),
    DesignGuideline(
        id="fluent_2",
        group="Design Systems",
        name="Microsoft Fluent 2",
        rules="Equilibre densidade produtiva com profundidade sutil, foco nítido para navegação por teclado e consistência entre desktop e web sem comprometer contraste.",
    ),
    DesignGuideline(
        id="ibm_carbon",
        group="Design Systems",
        name="IBM Carbon (Enterprise / Dados)",
        rules="Otimize alta densidade informacional: grid de 16 colunas, tabelas escaneáveis, números tabulares, cor estritamente semântica e zero decoração gratuita.",
    ),
    DesignGuideline(
        id="shopify_polaris",
        group="Design Systems",
        name="Shopify Polaris (Fluxos Transacionais)",
        rules="1 CTA primário inequívoco por contexto, microcopy objetivo orientado à ação, alertas com recuperação clara de erro e cartões bem delimitados.",
    ),
    DesignGuideline(
        id="atlassian_ds",
        group="Design Systems",
        name="Atlassian Design System (Fluxos Complexos)",
        rules="Escaneabilidade em telas densas, skeletons de carregamento, feedback não bloqueante (toasts/flags) e separação nítida entre navegação e área de trabalho.",
    ),
    DesignGuideline(
        id="shadcn_radix",
        group="Design Systems",
        name="shadcn/ui + Radix Primitives",
        rules="Primitivas acessíveis com ARIA completo e navegação por teclado nativa, visual neutro de alto contraste, bordas sutis de 1px e tokens semânticos composáveis.",
    ),
    DesignGuideline(
        id="linear_craft",
        group="Design Systems",
        name="High-Craft SaaS (Linear / Stripe / Vercel)",
        rules="Tipografia limpa, espaçamento rigoroso em múltiplos de 4/8px, contraste calibrado (especialmente dark mode), atalhos de teclado de primeira classe e zero ruído visual.",
    ),
    DesignGuideline(
        id="nielsen_10",
        group="UX & Heurísticas",
        name="10 Heurísticas de Jakob Nielsen",
        rules="Visibilidade do status do sistema, linguagem do mundo real, controle e liberdade (undo/redo), prevenção de erros, reconhecimento em vez de memorização e ajuda contextual.",
    ),
    DesignGuideline(
        id="laws_of_ux",
        group="UX & Heurísticas",
        name="Laws of UX (Fitts, Hick, Jakob, Miller, Doherty)",
        rules="Reduza opções simultâneas (Hick), aproxime/amplie alvos frequentes (Fitts), respeite padrões conhecidos (Jakob), agrupe em blocos de 5±2 itens (Miller) e responda em <400ms (Doherty).",
    ),
    DesignGuideline(
        id="gestalt",
        group="UX & Heurísticas",
        name="Princípios da Gestalt",
        rules="Use proximidade, similaridade, continuidade, fechamento e figura-fundo para criar hierarquia visual natural sem depender de caixas ou divisórias excessivas.",
    ),
    DesignGuideline(
        id="wcag_22_aa",
        group="Acessibilidade",
        name="WCAG 2.2 Nível AA/AAA",
        rules="Contraste mínimo 4.5:1 (texto) e 3:1 (UI), foco de teclado sempre visível, alvos tocáveis >= 24x24px (ideal 44x44px), nunca comunique estado só por cor e respeite prefers-reduced-motion.",
    ),
    DesignGuideline(
        id="calm_tech",
        group="UX & Heurísticas",
        name="Calm Technology (Amber Case)",
        rules="Minimize interrupções e carga cognitiva: atenção periférica, estado padrão silencioso e comunicação apenas do que exige decisão humana.",
    ),
    DesignGuideline(
        id="dieter_rams",
        group="Princípios Clássicos",
        name="10 Princípios do Bom Design (Dieter Rams)",
        rules="Menos, porém melhor: remova tudo sem função real; produto autoexplicativo, honesto, discreto, consistente até o último detalhe e atemporal.",
    ),
    DesignGuideline(
        id="refactoring_ui",
        group="Sistemas Visuais",
        name="Refactoring UI (Hierarquia Prática)",
        rules="Combine peso, cor e tamanho para hierarquia; use escala fixa de espaçamento (4/8/16/24/32/48px); comece espaçoso e reduza; troque bordas pesadas por espaçamento ou contraste sutil de fundo.",
    ),
    DesignGuideline(
        id="atomic_design",
        group="Arquitetura de UI",
        name="Atomic Design (Brad Frost)",
        rules="Estruture em Átomos -> Moléculas -> Organismos -> Templates -> Páginas com tokens reutilizáveis, eliminando estilos ad-hoc.",
    ),
    DesignGuideline(
        id="swiss_grid",
        group="Direção de Arte",
        name="Swiss Grid (Estilo Tipográfico Internacional)",
        rules="Grid matemático rigoroso, alinhamento assimétrico limpo, sans-serif com forte contraste de escala, espaço negativo ativo e zero ornamento.",
    ),
    DesignGuideline(
        id="bauhaus",
        group="Direção de Arte",
        name="Bauhaus (Forma Segue Função)",
        rules="Geometria elementar, funcionalidade explícita, paleta contida com acentos primários intencionais e eliminação de adornos decorativos.",
    ),
    DesignGuideline(
        id="neobrutalism",
        group="Direção de Arte",
        name="Neo-Brutalismo Digital",
        rules="Honestidade estrutural, contraste extremo, bordas sólidas marcadas, sombras duras sem blur, tipografia de impacto e cores vibrantes preservando legibilidade.",
    ),
    DesignGuideline(
        id="bento_grid",
        group="Direção de Arte",
        name="Bento Grid Modular",
        rules="Blocos heterogêneos em grid modular de cartões com raios e espaçamentos uniformes, 1-2 módulos âncora maiores e leitura instantânea.",
    ),
    DesignGuideline(
        id="editorial_print",
        group="Direção de Arte",
        name="Design Editorial / Print-First",
        rules="Ritmo tipográfico expressivo, linhas de 55-75 caracteres, margens generosas, hierarquia editorial nítida e leitura confortável sem fadiga.",
    ),
    DesignGuideline(
        id="mobile_thumb_first",
        group="Mobile & Ergonomia",
        name="Thumb-Zone & Mobile-First",
        rules="Ações frequentes no terço inferior (zona do polegar), zero gestos ocultos sem alternativa explícita, uso confortável com uma mão e digitação mínima.",
    ),
]

DESIGN_GUIDELINES_BY_ID: dict[str, DesignGuideline] = {g.id: g for g in DESIGN_GUIDELINES}


MICROSEEDS: list[Microseed] = [
    # 1. Estado da Arte & Pesquisa
    Microseed(
        id="estado_da_arte_lacunas",
        category="Estado da Arte & Pesquisa",
        label="Quem já resolveu, ferramentas e o que segue sem solução (Lista)",
        output_format="lista",
        prompt=(
            "Quem já resolveu este problema, com quais ferramentas, e o que ainda "
            "permanece genuinamente sem solução? Retorne EXCLUSIVAMENTE em formato "
            "de lista estruturada separando: (1) quem já resolveu e qual abordagem usou, "
            "(2) ferramentas/tecnologias empregadas, e (3) o que ainda permanece "
            "genuinamente sem solução ou com limitações práticas reais."
        ),
        tags=("pesquisa", "lista", "lacunas"),
    ),
    Microseed(
        id="cemiterio_tentativas",
        category="Estado da Arte & Pesquisa",
        label="Cemitério de tentativas (por que soluções anteriores falharam)",
        output_format="lista",
        prompt=(
            "Liste as abordagens anteriores que tentaram resolver este problema e falharam "
            "ou foram abandonadas na prática. Para cada item, aponte a causa raiz da falha "
            "(técnica, econômica, ergonômica ou de adoção)."
        ),
        tags=("post-mortem", "pesquisa"),
    ),
    Microseed(
        id="consenso_vs_fronteira",
        category="Estado da Arte & Pesquisa",
        label="Mapa: Consenso vs. Controvérsia vs. Terra Incógnita",
        output_format="tabela",
        prompt=(
            "Classifique o tema em 3 blocos: (A) Consenso sólido comprovado na prática, "
            "(B) Pontos em disputa ativa entre especialistas (mostrando ambos os lados), "
            "e (C) O que genuinamente ninguém sabe ou mede bem ainda."
        ),
        tags=("epistemologia", "pesquisa"),
    ),
    Microseed(
        id="analogia_interdisciplinar",
        category="Estado da Arte & Pesquisa",
        label="Importar solução de outra indústria/área",
        output_format="lista",
        prompt=(
            "Identifique 3 áreas distintas (ex.: aviação, biologia, logística, finanças, jogos, "
            "manufatura) com problema estruturalmente isomórfico e adapte seus mecanismos vencedores."
        ),
        tags=("cross-domain", "inovacao"),
    ),
    # 2. Design & UX
    Microseed(
        id="siga_diretrizes_design_lista",
        category="Design & UX",
        label="Siga as diretrizes de design >lista<",
        output_format="diretrizes",
        requires_design_list=True,
        prompt=(
            "Siga rigorosamente as diretrizes de design: {design_guidelines_list} "
            "Antes de finalizar, declare eventuais conflitos entre as diretrizes escolhidas "
            "e como o trade-off foi resolvido."
        ),
        tags=("design", "ui", "ux", "lista"),
    ),
    Microseed(
        id="auditoria_friccao_ux",
        category="Design & UX",
        label="Caçador de fricção e carga cognitiva",
        output_format="lista",
        prompt=(
            "Audite o fluxo/interface listando cada ponto de fricção, clique desnecessário, "
            "ambiguidade visual ou estado não tratado (vazio, erro, carregamento, overflow) "
            "com correção cirúrgica para cada item."
        ),
        tags=("ux", "auditoria"),
    ),
    Microseed(
        id="design_tokens_spec",
        category="Design & UX",
        label="Especificação concreta de tokens (espaço, cor, tipo, estados)",
        output_format="spec",
        prompt=(
            "Proibido usar adjetivos vagos ('limpo', 'moderno'). Entregue valores concretos: "
            "escala tipográfica, paleta semântica com contraste verificado, espaçamento, raios "
            "e todos os estados (default, hover, focus, active, disabled, error)."
        ),
        tags=("tokens", "ui"),
    ),
    Microseed(
        id="anti_slop_visual",
        category="Design & UX",
        label="Filtro Anti-Genérico (eliminar clichês de UI de IA)",
        output_format="checklist",
        prompt=(
            "Elimine clichês visuais genéricos (gradientes roxos gratuitos, cards dentro de cards, "
            "ícones decorativos sem função, sombras nebulosas excessivas e copy inflado). "
            "Entregue direção visual com personalidade contida e intencional."
        ),
        tags=("estetica", "qualidade"),
    ),
    # 3. Red Team & Crítica
    Microseed(
        id="premortem_12m",
        category="Red Team & Crítica",
        label="Premortem: assuma que fracassou totalmente em 12 meses",
        output_format="lista",
        prompt=(
            "Assuma como fato que esta iniciativa fracassou em 12 meses. Liste as 7 causas "
            "mais plausíveis da mais silenciosa à mais óbvia e o sinal precoce detectável hoje."
        ),
        tags=("risco", "estrategia"),
    ),
    Microseed(
        id="detector_suposicoes",
        category="Red Team & Crítica",
        label="Raio-X de suposições ocultas",
        output_format="tabela",
        prompt=(
            "Extraia todas as premissas implícitas. Para cada uma: (1) fragilidade, "
            "(2) o que quebra se for falsa, e (3) teste mais barato para validar em <48h."
        ),
        tags=("logica", "critica"),
    ),
    Microseed(
        id="steelman_oposicao",
        category="Red Team & Crítica",
        label="Steelman da crítica mais forte possível",
        output_format="prosa",
        prompt=(
            "Construa o argumento MAIS forte, honesto e técnico CONTRA esta ideia (sem espantalhos). "
            "Só depois responda o que sobrevive intacto ao ataque."
        ),
        tags=("adversarial", "debate"),
    ),
    Microseed(
        id="detector_teatralidade",
        category="Red Team & Crítica",
        label="Detector de complexidade performática / bullshit",
        output_format="lista",
        prompt=(
            "Aponte sem suavizar o que é complexidade performática, buzzword ou over-engineering "
            "que não move o resultado real. Corte o supérfluo."
        ),
        tags=("candura", "enxugamento"),
    ),
    # 4. Engenharia & Código
    Microseed(
        id="diff_minimo_cirurgico",
        category="Engenharia & Código",
        label="Minimal Viable Diff (cirúrgico, causa raiz + regressão)",
        output_format="codigo",
        prompt=(
            "Resolva com o menor diff seguro possível, causa raiz comprovada e teste de regressão. "
            "Proibido criar abstrações especulativas ou refatorações fora de escopo."
        ),
        tags=("codigo", "bugfix"),
    ),
    Microseed(
        id="patch_atomico_sha",
        category="Engenharia & Código",
        label="Patch Atômico (backup SHA-256 + py_compile + rollback)",
        output_format="codigo",
        prompt=(
            "Entregue patch Python atômico com backup SHA-256, validação py_compile/testes "
            "e rollback automático garantido em caso de falha."
        ),
        tags=("patch", "seguro"),
    ),
    Microseed(
        id="fmea_falhas",
        category="Engenharia & Código",
        label="FMEA — Modos de falha, edge cases e fallback seguro",
        output_format="tabela",
        prompt=(
            "Monte matriz FMEA cobrindo entradas malformadas, race conditions, falha de disco/rede, "
            "OOM e permissões, com impacto, detecção e fallback seguro."
        ),
        tags=("confiabilidade", "edge-cases"),
    ),
    Microseed(
        id="stride_seguranca",
        category="Engenharia & Código",
        label="Auditoria STRIDE + superfície de ataque",
        output_format="lista",
        prompt=(
            "Avalie sob STRIDE (Spoofing, Tampering, Repudiation, Info Disclosure, DoS, EoP). "
            "Liste vetores concretos de exploração e mitigação exata em código/config."
        ),
        tags=("seguranca", "appsec"),
    ),
    Microseed(
        id="estresse_100x",
        category="Engenharia & Código",
        label="Teste de estresse 10x / 100x (onde quebra primeiro?)",
        output_format="lista",
        prompt=(
            "Simule carga/dados em 10x e 100x. Aponte em ordem cronológica qual gargalo estoura "
            "primeiro (CPU, RAM, I/O, DB, rede, custo, UX) e o que projetar hoje vs. depois."
        ),
        tags=("escala", "performance"),
    ),
    Microseed(
        id="build_vs_buy",
        category="Engenharia & Código",
        label="Build vs. Buy vs. Gambiarra Consciente",
        output_format="tabela",
        prompt=(
            "Compare: (1) Construir do zero, (2) Adotar lib/ferramenta pronta, (3) Solução rápida "
            "descartável para validar. Compare custo de manutenção em 1 ano, lock-in e risco."
        ),
        tags=("arquitetura", "decisao"),
    ),
    # 5. Decisão & Estratégia
    Microseed(
        id="anti_roadmap",
        category="Decisão & Estratégia",
        label="Anti-Roadmap (o que NÃO fazer agora)",
        output_format="lista",
        prompt=(
            "Liste explicitamente o que NÃO deve ser construído, otimizado ou discutido nesta fase "
            "e qual custo oculto ou distração cada exclusão evita."
        ),
        tags=("foco", "escopo"),
    ),
    Microseed(
        id="efeitos_2_3_ordem",
        category="Decisão & Estratégia",
        label="Consequências de 2ª e 3ª ordem",
        output_format="cadeia",
        prompt=(
            "Ignore os efeitos imediatos óbvios e trace a cadeia de consequências de 2ª e 3ª ordem "
            "(incentivos perversos, gargalos deslocados, dívida operacional e efeitos colaterais)."
        ),
        tags=("sistemas", "estrategia"),
    ),
    Microseed(
        id="teoria_restricoes",
        category="Decisão & Estratégia",
        label="Teoria das Restrições (encontre o ÚNICO gargalo real)",
        output_format="passos",
        prompt=(
            "Identifique qual é o ÚNICO gargalo que limita todo o sistema hoje. Mostre por que "
            "otimizar qualquer outro ponto antes dele é desperdício e dê o plano para aliviá-lo."
        ),
        tags=("gargalo", "execucao"),
    ),
    Microseed(
        id="decisao_tipo1_tipo2",
        category="Decisão & Estratégia",
        label="Reversibilidade (Porta 1 via vs. Porta 2 vias)",
        output_format="tabela",
        prompt=(
            "Separe decisões irreversíveis (alto custo de volta — rigor máximo agora) das "
            "reversíveis (decida rápido e itere). Aponte onde perfeccionismo está travando o avanço."
        ),
        tags=("decisao", "velocidade"),
    ),
    Microseed(
        id="pareto_brutal",
        category="Decisão & Estratégia",
        label="Pareto 80/20 Brutal (20% que entrega 80% do valor)",
        output_format="lista",
        prompt=(
            "Corte 80% do escopo e entregue apenas o núcleo mínimo de ações que gera a maior "
            "parte do resultado real, ordenado por retorno sobre esforço."
        ),
        tags=("priorizacao", "mvp"),
    ),
    # 6. Análise & Rigor
    Microseed(
        id="estimativa_fermi",
        category="Análise & Rigor",
        label="Decomposição de Fermi (ordem de grandeza na ponta do lápis)",
        output_format="calculo",
        prompt=(
            "Converta afirmações qualitativas em contas de ordem de grandeza (Fermi). Declare "
            "cada premissa numérica, calcule passo a passo e dê faixa pessimista/realista/otimista."
        ),
        tags=("quantitativo", "metricas"),
    ),
    Microseed(
        id="calibracao_incerteza",
        category="Análise & Rigor",
        label="Calibração de confiança + o que mudaria minha opinião",
        output_format="lista",
        prompt=(
            "Atribua confiança (Alto/Médio/Baixo) a cada afirmação central, cite a base de "
            "evidência e diga exatamente qual dado novo faria mudar de posição."
        ),
        tags=("epistemologia", "rigor"),
    ),
    Microseed(
        id="primeiros_principios",
        category="Análise & Rigor",
        label="Reconstrução por Primeiros Princípios",
        output_format="passos",
        prompt=(
            "Descarte convenções herdadas do mercado. Quebre o problema em restrições físicas, "
            "matemáticas ou econômicas irredutíveis e reconstrua a solução a partir delas."
        ),
        tags=("fundamentos", "inovacao"),
    ),
    Microseed(
        id="matriz_tradeoffs",
        category="Análise & Rigor",
        label="Matriz de Trade-offs Sem Camuflagem",
        output_format="tabela",
        prompt=(
            "Compare as alternativas reais em tabela explícita: o que ganha, o que PAGA em troca, "
            "quando escolher e quando fugir. Proibido dizer 'depende' sem regra objetiva."
        ),
        tags=("comparacao", "tradeoffs"),
    ),
    # 7. Execução & Entrega
    Microseed(
        id="checklist_criterio_aceite",
        category="Execução & Entrega",
        label="Plano executável com Critério de Aceite binário (Pass/Fail)",
        output_format="checklist",
        prompt=(
            "Transforme a solução em passos executáveis onde cada passo termina com teste "
            "objetivo Pass/Fail (comando, saída esperada ou comportamento verificável)."
        ),
        tags=("qa", "execucao"),
    ),
    Microseed(
        id="experimento_48h",
        category="Execução & Entrega",
        label="Experimento de validação em 48 horas",
        output_format="plano",
        prompt=(
            "Desenhe o experimento mais rápido e barato possível (máx. 48h) para provar ou "
            "refutar a hipótese central com dados reais e métrica de corte pré-definida."
        ),
        tags=("validacao", "lean"),
    ),
    Microseed(
        id="runbook_diagnostico",
        category="Execução & Entrega",
        label="Árvore de diagnóstico (Se X -> faça Y)",
        output_format="arvore",
        prompt=(
            "Entregue árvore diagnóstica determinística: sintoma -> comando/verificação -> "
            "causa raiz provável -> correção exata."
        ),
        tags=("debug", "ops"),
    ),
    # 8. Formato & Densidade
    Microseed(
        id="bluf_telegrafico",
        category="Formato & Densidade",
        label="BLUF Telegráfico (veredito na linha 1, zero gordura)",
        output_format="curto",
        prompt=(
            "Coloque o veredito completo na primeira frase. Frases curtas, densidade máxima, "
            "apenas parâmetros exatos, valores numéricos e zero introduções ou rodeios."
        ),
        tags=("conciso", "executivo"),
    ),
    Microseed(
        id="tres_camadas",
        category="Formato & Densidade",
        label="Explicação em 3 camadas (Intuição -> Técnico -> Casos de Borda)",
        output_format="camadas",
        prompt=(
            "Responda em 3 camadas progressivas: (1) Modelo mental intuitivo em 3 linhas, "
            "(2) Mecânica técnica exata, (3) Sutilezas e casos de borda que especialistas erram."
        ),
        tags=("didatica", "profundidade"),
    ),
    Microseed(
        id="so_artefato_pronto",
        category="Formato & Densidade",
        label="Artefato Pronto (sem palestra, só entregável utilizável)",
        output_format="artefato",
        prompt=(
            "Entregue diretamente o artefato final pronto para uso/cópia (código, prompt, JSON, "
            "spec ou comando). Restrinja explicações a no máximo 3 bullets curtos de alerta."
        ),
        tags=("direto", "producao"),
    ),
]

MICROSEEDS_BY_ID: dict[str, Microseed] = {m.id: m for m in MICROSEEDS}


def format_design_guidelines(selected_ids: Iterable[str], single_line: bool = False) -> str:
    items = [
        DESIGN_GUIDELINES_BY_ID[gid]
        for gid in selected_ids
        if gid in DESIGN_GUIDELINES_BY_ID
    ]
    if not items:
        fallback = "clareza visual, contraste WCAG 2.2 AA (4.5:1) e hierarquia tipográfica consistente."
        return fallback if single_line else f"- {fallback}"
    if single_line:
        return " | ".join(f"[{g.name}: {g.rules}]" for g in items)
    return "\n".join(f"- **{g.name}**: {g.rules}" for g in items)


def render_microseed(
    seed_id: str,
    selected_design_ids: Iterable[str] = (),
    single_line: bool = True,
) -> str:
    seed = MICROSEEDS_BY_ID[seed_id]
    if seed.requires_design_list:
        return seed.prompt.format(
            design_guidelines_list=format_design_guidelines(
                selected_design_ids,
                single_line=single_line,
            )
        )
    return seed.prompt


def get_microseeds_by_category() -> dict[str, list[Microseed]]:
    grouped: dict[str, list[Microseed]] = {}
    for seed in MICROSEEDS:
        grouped.setdefault(seed.category, []).append(seed)
    return grouped
