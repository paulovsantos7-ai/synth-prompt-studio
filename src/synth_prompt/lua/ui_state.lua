-- ui_state.lua: máquina de estados do Game Cockpit, progressive disclosure e catálogo semântico de rótulos.
local M = {}

local LABELS = {
  knobs = {
    rigor        = { label = "Rigor",        tip = "Exigência formal, precisão factual e verificação." },
    listas       = { label = "Listas",       tip = "Estruturação em tópicos objetivos e escaneáveis." },
    densidade    = { label = "Densidade",    tip = "Volume de detalhes técnicos por resposta." },
    critica      = { label = "Crítica",      tip = "Ceticismo, detecção de falhas e refutação." },
    pragmatismo  = { label = "Pragmatismo",  tip = "Foco em artefato executável e aplicabilidade direta." },
    criatividade = { label = "Criatividade", tip = "Amplitude exploratória e combinações fora do padrão." },
    seguranca    = { label = "Segurança",    tip = "Hardening, validação de entrada e defesa contra falhas." },
    profundidade = { label = "Profundidade", tip = "Cobertura de casos de borda e causas raiz." },
  },
  epistemic = {
    mecanica      = { label = "Mecânica",      tip = "Causas, componentes, invariantes e acoplamento." },
    cibernetica   = { label = "Cibernética",   tip = "Feedback loops, latência, controle e estabilidade." },
    heuristica    = { label = "Heurística",    tip = "Atalhos de busca, Pareto e exploração dirigida." },
    hermeneutica  = { label = "Hermenêutica",  tip = "Interpretação de intenções, ambiguidades e contexto." },
    ontologica    = { label = "Ontológica",    tip = "Definições, fronteiras conceituais e taxonomia." },
    paradigmatica = { label = "Paradigmática", tip = "Ruptura de premissas e modelos alternativos." },
  },
}

function M.label_catalog(_input)
  return LABELS
end

function M.compute_layout(input)
  local width = tonumber(input.width) or 1280
  local left_open = input.left_open == true
  local right_open = input.right_open == true
  local top_tools_open = input.top_tools_open == true
  local focus_mode = input.focus_mode == true
  local last_toggled = tostring(input.last_toggled or "none")

  local prompt_words = tonumber(input.prompt_words) or 0
  local dirty = input.dirty == true
  local has_crit = input.has_crit == true
  local ep_active = tonumber(input.ep_active) or 0

  local clamped = false

  if focus_mode then
    left_open = false
    right_open = false
    top_tools_open = false
  else
    -- Regra de exclusividade mútua em larguras < 1180px para preservar >=60% do 3D
    if width < 1180 and left_open and right_open then
      clamped = true
      if last_toggled == "left" then
        right_open = false
      else
        left_open = false
      end
    end
    if width < 920 and top_tools_open and (left_open or right_open) then
      top_tools_open = false
      clamped = true
    end
  end

  local visible_controls = 6 -- strip mínimo do cockpit
  if top_tools_open then visible_controls = visible_controls + 8 end
  if left_open then visible_controls = visible_controls + 11 end
  if right_open then visible_controls = visible_controls + 16 end

  local station_slots = (width >= 1040) and 4 or 3

  local badge
  if has_crit then
    badge = { code = "ALERTA", color_key = "danger", detail = "Risco alto de alucinação na calibração" }
  elseif dirty then
    badge = { code = "MODIFICADO", color_key = "warn", detail = "Alterações não salvas no projeto" }
  elseif prompt_words <= 0 then
    badge = { code = "VAZIO", color_key = "muted", detail = "Nenhum prompt sintetizado ainda" }
  else
    badge = {
      code = "PRONTO",
      color_key = "good",
      detail = tostring(prompt_words) .. " palavras · " .. tostring(ep_active) .. "/6 lentes",
    }
  end

  return {
    left_open = left_open,
    right_open = right_open,
    top_tools_open = top_tools_open,
    clamped = clamped,
    visible_controls = visible_controls,
    station_slots = station_slots,
    state_badge = badge,
  }
end

return M
