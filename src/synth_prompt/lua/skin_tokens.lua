-- skin_tokens.lua: resolve paleta real de qualquer skin QSS, contraste WCAG e métricas de HUD.
local M = {}

local function clamp(x, lo, hi)
  if x < lo then return lo end
  if x > hi then return hi end
  return x
end

local function parse_color(s)
  if not s or type(s) ~= "string" then return nil end
  local str = s:match("^%s*(.-)%s*$")
  local r, g, b = str:match("^#(%x%x)(%x%x)(%x%x)$")
  if r then
    return { tonumber(r, 16), tonumber(g, 16), tonumber(b, 16) }
  end
  local r1, g1, b1 = str:match("^#(%x)(%x)(%x)$")
  if r1 then
    return { tonumber(r1 .. r1, 16), tonumber(g1 .. g1, 16), tonumber(b1 .. b1, 16) }
  end
  local rr, gg, bb = str:match("rgba?%(%s*(%d+)%s*,%s*(%d+)%s*,%s*(%d+)")
  if rr then
    return { clamp(tonumber(rr), 0, 255), clamp(tonumber(gg), 0, 255), clamp(tonumber(bb), 0, 255) }
  end
  return nil
end

local function hex(c)
  return string.format("#%02X%02X%02X",
    math.floor(clamp(c[1], 0, 255) + 0.5),
    math.floor(clamp(c[2], 0, 255) + 0.5),
    math.floor(clamp(c[3], 0, 255) + 0.5))
end

local function rgba(c, a)
  return string.format("rgba(%d, %d, %d, %d)",
    math.floor(clamp(c[1], 0, 255) + 0.5),
    math.floor(clamp(c[2], 0, 255) + 0.5),
    math.floor(clamp(c[3], 0, 255) + 0.5),
    math.floor(clamp(a, 0, 255) + 0.5))
end

local function mix(a, b, t)
  t = clamp(t, 0, 1)
  return {
    a[1] + (b[1] - a[1]) * t,
    a[2] + (b[2] - a[2]) * t,
    a[3] + (b[3] - a[3]) * t,
  }
end

local function lum(c)
  return (0.2126 * c[1] + 0.7152 * c[2] + 0.0722 * c[3]) / 255.0
end

local function dist(a, b)
  local dr, dg, db = a[1] - b[1], a[2] - b[2], a[3] - b[3]
  return math.sqrt(dr * dr + dg * dg + db * db)
end

local function sat(c)
  local mx = math.max(c[1], c[2], c[3])
  local mn = math.min(c[1], c[2], c[3])
  if mx <= 0 then return 0 end
  return (mx - mn) / mx
end

-- Paletas de apoio por palavra-chave caso uma skin QSS venha incompleta ou mínima
local ARCHETYPES = {
  { match = "matrix|green|hacker|term|jade|emer", bg = "#06140D", surface = "#0C2418", accent = "#10B981", accent2 = "#34D399" },
  { match = "amber|gold|brass|retro|solar|warm|copper", bg = "#171108", surface = "#281D0D", accent = "#F59E0B", accent2 = "#FBBF24" },
  { match = "red|crimson|blood|rose|osint|danger|ruby", bg = "#18080D", surface = "#2A1019", accent = "#F43F5E", accent2 = "#FB7185" },
  { match = "purple|violet|synth|vapor|mag|dracula|neon", bg = "#110920", surface = "#1F1238", accent = "#A855F7", accent2 = "#E879F9" },
  { match = "light|paper|day|white|ivory|alab|cream", bg = "#F1F5F9", surface = "#FFFFFF", accent = "#0284C7", accent2 = "#4F46E5" },
  { match = "mono|oled|stealth|noir|carbon|gray|grey", bg = "#0A0A0B", surface = "#161618", accent = "#E4E4E7", accent2 = "#A1A1AA" },
  { match = "cyber|glass|nord|ocean|ice|blue|aqua", bg = "#061329", surface = "#0E254C", accent = "#38BDF8", accent2 = "#818CF8" },
}

local function pick_archetype(id_name)
  local key = (id_name or ""):lower()
  for i = 1, #ARCHETYPES do
    local a = ARCHETYPES[i]
    for pat in a.match:gmatch("[^|]+") do
      if key:find(pat, 1, true) then
        return a
      end
    end
  end
  return ARCHETYPES[#ARCHETYPES]
end

function M.resolve(input)
  local skin_id = input.skin_id or "cyber_glass"
  local skin_name = input.skin_name or skin_id
  local scale_pct = clamp(tonumber(input.scale_pct) or 110, 85, 145)
  local hc = input.high_contrast == true
  local opacity_pct = clamp(tonumber(input.opacity_pct) or 96, 75, 100)
  local hints = input.hints or {}
  local raw = input.raw_colors or {}

  local arch = pick_archetype(skin_id .. " " .. skin_name)
  local bg = parse_color(hints.bg) or parse_color(arch.bg)
  local surface = parse_color(hints.surface)
  local accent = parse_color(hints.accent)
  local accent2 = parse_color(hints.accent2)

  -- Se o CSS não entregouaccent distinto, garimpa a cor mais saturada das cores brutas
  if not accent then
    local best, best_score = nil, -1
    for i = 1, #raw do
      local c = parse_color(raw[i])
      if c and dist(c, bg) > 45 then
        local sc = sat(c) * 1.4 + (math.abs(lum(c) - lum(bg)) * 0.6)
        if sc > best_score then
          best_score = sc
          best = c
        end
      end
    end
    accent = best or parse_color(arch.accent)
  end

  local is_light = lum(bg) > 0.56
  if not surface or dist(surface, bg) < 10 then
    surface = is_light and mix(bg, { 255, 255, 255 }, 0.72) or mix(bg, accent, 0.14)
  end
  if not is_light and lum(surface) < 0.035 then
    surface = mix(bg, { 38, 48, 68 }, 0.45)
  end
  if not accent2 or dist(accent2, accent) < 28 then
    local shift_target = is_light and { 67, 56, 202 } or { 224, 242, 254 }
    accent2 = mix(accent, shift_target, 0.34)
  end

  local bg_alt = is_light and mix(bg, { 15, 23, 42 }, 0.06) or mix(bg, accent, 0.07)
  local text = is_light and { 15, 23, 42 } or { 241, 245, 249 }
  if hc then
    text = is_light and { 2, 6, 23 } or { 255, 255, 255 }
  end
  local muted = mix(text, bg, is_light and 0.42 or 0.38)
  local border = mix(surface, accent, hc and 0.78 or 0.52)
  local sel_bg = is_light and mix(accent, { 255, 255, 255 }, 0.12) or mix(accent, bg, 0.18)
  local sel_text = lum(sel_bg) > 0.56 and { 15, 23, 42 } or { 255, 255, 255 }

  local glass_alpha = math.floor(155 + (opacity_pct - 75) * 3.4)
  local card_alpha = math.floor(180 + (opacity_pct - 75) * 2.7)

  local font_px = math.floor(12 * (scale_pct / 100.0) + 0.5)
  local title_px = math.floor(16 * (scale_pct / 100.0) + 0.5)
  local pad_v = math.floor(5 * (scale_pct / 100.0) + 0.5)
  local pad_h = math.floor(10 * (scale_pct / 100.0) + 0.5)

  return {
    skin_id = skin_id,
    skin_name = skin_name,
    is_light = is_light,
    bg = hex(bg),
    bg_alt = hex(bg_alt),
    bg_deep = hex(is_light and mix(bg, { 226, 232, 240 }, 0.45) or mix(bg, { 0, 0, 0 }, 0.38)),
    surface = hex(surface),
    surface_alt = hex(is_light and mix(surface, { 15, 23, 42 }, 0.045) or mix(surface, { 255, 255, 255 }, 0.06)),
    surface_glass = rgba(surface, glass_alpha),
    card_glass = rgba(is_light and surface or mix(bg, surface, 0.65), card_alpha),
    accent = hex(accent),
    accent2 = hex(accent2),
    text = hex(text),
    muted = hex(muted),
    border = hex(border),
    border_w = hc and 2 or 1,
    btn_bg = hex(is_light and mix(surface, accent, 0.14) or mix(surface, accent, 0.22)),
    btn_hover = hex(is_light and mix(surface, accent, 0.26) or mix(surface, accent, 0.38)),
    btn_text = hex(text),
    sel_bg = hex(sel_bg),
    sel_text = hex(sel_text),
    good = is_light and "#059669" or "#34D399",
    warn = is_light and "#D97706" or "#FBBF24",
    danger = is_light and "#DC2626" or "#FB7185",
    font_px = clamp(font_px, 10, 18),
    title_px = clamp(title_px, 13, 24),
    pad_v = clamp(pad_v, 3, 10),
    pad_h = clamp(pad_h, 6, 16),
  }
end

return M
