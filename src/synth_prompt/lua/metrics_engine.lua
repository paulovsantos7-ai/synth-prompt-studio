-- metrics_engine.lua: motor de pontuação gamificada, riscos, combos e arquitetura vertical/horizontal.
local M = {}

local function clamp(x, lo, hi)
  x = tonumber(x) or 0
  if x < lo then return lo end
  if x > hi then return hi end
  return x
end

local KNOB_ORDER = {
  "rigor", "listas", "densidade", "critica",
  "pragmatismo", "criatividade", "seguranca", "profundidade",
}

local EP_ORDER = {
  "mecanica", "cibernetica", "heuristica",
  "hermeneutica", "ontologica", "paradigmatica",
}

local COUPLINGS = {
  { a = "mecanica", b = "cibernetica", name = "Dinâmica de Controle", bonus = 18 },
  { a = "hermeneutica", b = "ontologica", name = "Crítica Conceitual", bonus = 16 },
  { a = "heuristica", b = "paradigmatica", name = "Ruptura de Busca", bonus = 20 },
  { a = "cibernetica", b = "ontologica", name = "Governança de Fronteira", bonus = 15 },
  { a = "mecanica", b = "heuristica", name = "Alavancagem Pareto", bonus = 14 },
  { a = "hermeneutica", b = "paradigmatica", name = "Arqueologia de Premissas", bonus = 16 },
}

local function tier_of(v)
  if v >= 85 then return "S" end
  if v >= 70 then return "A" end
  if v >= 50 then return "B" end
  if v >= 30 then return "C" end
  return "D"
end

function M.evaluate(input)
  local knobs = input.knobs or {}
  local base = input.baseline or knobs
  local ep = input.epistemic or {}
  local meta = input.meta or {}

  local k = {}
  local delta_sum = 0
  for i = 1, #KNOB_ORDER do
    local id = KNOB_ORDER[i]
    k[id] = clamp(knobs[id], 0, 100)
    local b = clamp(base[id] ~= nil and base[id] or k[id], 0, 100)
    delta_sum = delta_sum + math.abs(k[id] - b)
  end
  local mutation_pct = math.floor((delta_sum / (#KNOB_ORDER * 100)) * 100 + 0.5)

  local e = {}
  local ep_active_count = 0
  local ep_sum = 0
  for i = 1, #EP_ORDER do
    local id = EP_ORDER[i]
    e[id] = clamp(ep[id], 0, 100)
    if e[id] > 0 then
      ep_active_count = ep_active_count + 1
      ep_sum = ep_sum + e[id]
    end
  end
  local ep_avg = ep_active_count > 0 and (ep_sum / ep_active_count) or 0

  -- KPIs funcionais (0..100)
  local precisao = clamp(k.rigor * 0.40 + k.critica * 0.25 + k.seguranca * 0.20 + e.ontologica * 0.15, 0, 100)
  local cobertura = clamp(k.profundidade * 0.35 + k.densidade * 0.25 + ep_avg * 0.25 + (ep_active_count * 2.5), 0, 100)
  local concisao = clamp((100 - k.densidade) * 0.45 + k.pragmatismo * 0.30 + k.listas * 0.25, 0, 100)
  local resiliencia = clamp(k.seguranca * 0.35 + k.critica * 0.30 + e.cibernetica * 0.20 + e.mecanica * 0.15, 0, 100)
  local criatividade = clamp(k.criatividade * 0.55 + e.paradigmatica * 0.25 + e.hermeneutica * 0.20, 0, 100)

  -- Riscos reais de calibração
  local alucinacao = clamp(
    k.criatividade * 0.58 - k.rigor * 0.36 - k.seguranca * 0.28 - e.ontologica * 0.16 + 38,
    0, 100
  )
  local dispersao = clamp(
    k.densidade * 0.32 + k.criatividade * 0.26 + ep_active_count * 6.5 - k.pragmatismo * 0.36 - k.listas * 0.28 + 18,
    0, 100
  )

  -- Combos ativos
  local combos = {}
  local bonus_xp = 0
  if ep_active_count == 6 then
    combos[#combos + 1] = "HEXAGRAMA COMPLETO +35"
    bonus_xp = bonus_xp + 35
  end
  for i = 1, #COUPLINGS do
    local c = COUPLINGS[i]
    if e[c.a] >= 25 and e[c.b] >= 25 then
      combos[#combos + 1] = c.name .. " +" .. tostring(c.bonus)
      bonus_xp = bonus_xp + c.bonus
    end
  end
  if k.rigor >= 85 and k.critica >= 85 and k.seguranca >= 75 then
    combos[#combos + 1] = "BLINDAGEM ADVERSARIAL +24"
    bonus_xp = bonus_xp + 24
  end
  if k.listas >= 90 and k.pragmatismo >= 85 and k.densidade <= 45 then
    combos[#combos + 1] = "MÁQUINA ENXUTA +20"
    bonus_xp = bonus_xp + 20
  end

  -- Power Score (0..1000) & Rank
  local libs_loaded = clamp(meta.libs_loaded, 0, 99)
  local libs_total = math.max(1, clamp(meta.libs_total, 1, 99))
  local checkpoints = clamp(meta.checkpoints, 0, 99)
  local prompt_words = clamp(meta.prompt_words, 0, 50000)
  local has_img = meta.has_image and 1 or 0
  local has_stack = meta.has_stack and 1 or 0

  local raw_score = (precisao * 2.1 + cobertura * 1.9 + resiliencia * 1.7 + concisao * 1.1 + criatividade * 0.9)
    + bonus_xp
    + math.min(40, checkpoints * 8)
    + (has_img * 18) + (has_stack * 15)
    - (alucinacao * 0.9 + dispersao * 0.7)
  local power_score = math.floor(clamp(raw_score, 0, 1000) + 0.5)

  local rank = "C"
  if power_score >= 820 then rank = "S+"
  elseif power_score >= 700 then rank = "S"
  elseif power_score >= 560 then rank = "A"
  elseif power_score >= 420 then rank = "B"
  end

  -- Classe dinâmica da build
  local build_class = "ARQUITETO HÍBRIDO"
  if precisao >= 82 and resiliencia >= 80 then
    build_class = "AUDITOR BLINDADO"
  elseif criatividade >= 76 and e.paradigmatica >= 60 then
    build_class = "ORÁCULO DE RUPTURA"
  elseif concisao >= 78 and k.pragmatismo >= 85 then
    build_class = "EXECUTOR CIRÚRGICO"
  elseif cobertura >= 82 and ep_active_count >= 4 then
    build_class = "SISTEMATIZADOR TOTAL"
  elseif alucinacao >= 58 then
    build_class = "EXPLORADOR DE RISCO"
  end

  -- Alertas diagnósticos acionáveis
  local alerts = {}
  if alucinacao >= 55 then
    alerts[#alerts + 1] = { level = "crit", text = "Alucinação alta: eleve Rigor/Segurança ou reduza Criatividade." }
  end
  if dispersao >= 60 then
    alerts[#alerts + 1] = { level = "warn", text = "Risco de dispersão: ative Listas/Pragmatismo ou feche lentes." }
  end
  if ep_active_count == 0 then
    alerts[#alerts + 1] = { level = "info", text = "Nenhuma lente epistêmica ligada (use as chaves à direita)." }
  end
  if mutation_pct >= 30 then
    alerts[#alerts + 1] = { level = "ok", text = "Build mutada +" .. tostring(mutation_pct) .. "% além do baseline do táxon." }
  end
  if #alerts == 0 then
    alerts[#alerts + 1] = { level = "ok", text = "Calibração equilibrada e coerente com o táxon ativo." }
  end

  -- Cargas das 5 camadas verticais (para o modo TORRE e barra de arquitetura)
  local layer_loads = {
    kernel = 0.72 + math.min(0.28, (ep_active_count * 0.03 + checkpoints * 0.04)),
    libs = clamp(libs_loaded / libs_total, 0.15, 1.0),
    taxon = clamp((precisao + cobertura) / 200.0, 0.2, 1.0),
    epistemic = clamp(ep_active_count / 6.0, 0.08, 1.0),
    build = clamp((prompt_words / 320.0) * 0.75 + (has_img * 0.15) + (has_stack * 0.10), 0.12, 1.0),
  }

  local knob_tiers = {}
  for i = 1, #KNOB_ORDER do
    local id = KNOB_ORDER[i]
    knob_tiers[id] = tier_of(k[id])
  end

  return {
    knobs = k,
    epistemic = e,
    knob_tiers = knob_tiers,
    metrics = {
      precisao = math.floor(precisao + 0.5),
      cobertura = math.floor(cobertura + 0.5),
      concisao = math.floor(concisao + 0.5),
      resiliencia = math.floor(resiliencia + 0.5),
      criatividade = math.floor(criatividade + 0.5),
      alucinacao = math.floor(alucinacao + 0.5),
      dispersao = math.floor(dispersao + 0.5),
    },
    power_score = power_score,
    rank = rank,
    build_class = build_class,
    mutation_pct = mutation_pct,
    ep_active_count = ep_active_count,
    combos = combos,
    alerts = alerts,
    layer_loads = layer_loads,
  }
end

return M
