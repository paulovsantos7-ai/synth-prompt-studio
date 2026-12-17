-- attr_map_3d.lua: projeção 3D animada + mapa visual de atributos (Cristal, Torre, Radar).
local M = {}

local PI2 = math.pi * 2.0

local KNOB_DEFS = {
  { id = "rigor",        label = "RIGOR",   color = "accent" },
  { id = "listas",       label = "LISTAS",  color = "good" },
  { id = "densidade",    label = "DENS.",   color = "warn" },
  { id = "critica",      label = "CRÍTICA", color = "danger" },
  { id = "pragmatismo",  label = "PRAGM.",  color = "good" },
  { id = "criatividade", label = "CRIAT.",  color = "accent2" },
  { id = "seguranca",    label = "SEGUR.",  color = "accent" },
  { id = "profundidade", label = "PROF.",   color = "accent2" },
}

local EP_DEFS = {
  { id = "mecanica",      label = "MECÂNICA" },
  { id = "cibernetica",   label = "CIBERN." },
  { id = "heuristica",    label = "HEURÍST." },
  { id = "hermeneutica",  label = "HERMEN." },
  { id = "ontologica",    label = "ONTOL." },
  { id = "paradigmatica", label = "PARADIG." },
}

local EP_PAIRS = {
  { 1, 2 }, { 4, 5 }, { 3, 6 }, { 2, 5 }, { 1, 3 }, { 4, 6 },
}

local function clamp(x, lo, hi)
  if x < lo then return lo end
  if x > hi then return hi end
  return x
end

local function project(x, y, z, yaw, pitch, zoom, cx, cy, scale)
  local cyaw, syaw = math.cos(yaw), math.sin(yaw)
  local cp, sp = math.cos(pitch), math.sin(pitch)
  local x1 = x * cyaw + z * syaw
  local z1 = -x * syaw + z * cyaw
  local y2 = y * cp - z1 * sp
  local z2 = y * sp + z1 * cp
  local dist = 3.8
  local f = (dist / math.max(0.9, dist - z2)) * scale * zoom
  return {
    x = cx + x1 * f,
    y = cy - y2 * f,
    z = z2,
    f = f,
  }
end

local function build_cristal(params, cx, cy, scale)
  local knobs = params.knobs or {}
  local base = params.baseline or knobs
  local ep = params.epistemic or {}
  local yaw, pitch, zoom = params.yaw or 0.5, params.pitch or 0.35, params.zoom or 1.0
  local t = params.t or 0.0
  local show_ghost = params.show_ghost ~= false
  local show_particles = params.show_particles ~= false

  local faces, edges, nodes, pulses = {}, {}, {}, {}
  local ring_p, ghost_p = {}, {}
  local breathe = 1.0 + math.sin(t * 2.1) * 0.025

  local k_rigor = (tonumber(knobs.rigor) or 50) / 100.0
  local k_seg = (tonumber(knobs.seguranca) or 50) / 100.0
  local k_prof = (tonumber(knobs.profundidade) or 50) / 100.0
  local k_criat = (tonumber(knobs.criatividade) or 50) / 100.0

  local apex = project(0, (0.58 + k_rigor * 0.34 + k_prof * 0.16) * breathe, 0, yaw, pitch, zoom, cx, cy, scale)
  local nadir = project(0, -(0.58 + k_seg * 0.34 + k_prof * 0.14) * breathe, 0, yaw, pitch, zoom, cx, cy, scale)

  -- Anel dos 8 knobs (antiprisma alternado)
  for i = 1, 8 do
    local d = KNOB_DEFS[i]
    local val = clamp(tonumber(knobs[d.id]) or 50, 0, 100)
    local bval = clamp(tonumber(base[d.id]) or val, 0, 100)
    local ang = (i - 1) * (PI2 / 8.0)
    local rad = (0.28 + (val / 100.0) * 0.78) * breathe
    local y_off = (i % 2 == 1) and 0.14 or -0.14
    local p = project(math.cos(ang) * rad, y_off, math.sin(ang) * rad, yaw, pitch, zoom, cx, cy, scale)
    ring_p[i] = p

    local grad = 0.28 + (bval / 100.0) * 0.78
    ghost_p[i] = project(math.cos(ang) * grad, y_off, math.sin(ang) * grad, yaw, pitch, zoom, cx, cy, scale)

    local delta = math.floor(val - bval + 0.5)
    nodes[#nodes + 1] = {
      id = d.id,
      kind = "knob",
      label = d.label,
      value = math.floor(val + 0.5),
      delta = delta,
      x = p.x, y = p.y, z = p.z,
      active = true,
      color_key = d.color,
      radius = 5.5 + (val / 100.0) * 3.5,
    }
  end

  -- Faces triangulares sombreadas do cristal
  for i = 1, 8 do
    local ni = (i % 8) + 1
    local a, b = ring_p[i], ring_p[ni]
    local z_top = (apex.z + a.z + b.z) / 3.0
    local z_bot = (nadir.z + a.z + b.z) / 3.0
    faces[#faces + 1] = {
      pts = { { apex.x, apex.y }, { a.x, a.y }, { b.x, b.y } },
      z = z_top,
      color_key = (i % 2 == 1) and "accent" or "accent2",
      alpha = math.floor(clamp(52 + (z_top + 1.1) * 38, 30, 128)),
    }
    faces[#faces + 1] = {
      pts = { { nadir.x, nadir.y }, { b.x, b.y }, { a.x, a.y } },
      z = z_bot,
      color_key = (i % 2 == 0) and "accent" or "accent2",
      alpha = math.floor(clamp(36 + (z_bot + 1.1) * 30, 22, 100)),
    }
  end

  -- Arestas do Ghost Baseline do Táxon
  if show_ghost then
    for i = 1, 8 do
      local ni = (i % 8) + 1
      edges[#edges + 1] = {
        x1 = ghost_p[i].x, y1 = ghost_p[i].y, x2 = ghost_p[ni].x, y2 = ghost_p[ni].y,
        kind = "ghost", z = (ghost_p[i].z + ghost_p[ni].z) * 0.5,
      }
    end
  end

  -- Eixo vertical central (Nadir -> Apex)
  edges[#edges + 1] = { x1 = nadir.x, y1 = nadir.y, x2 = apex.x, y2 = apex.y, kind = "spine", z = 0 }
  nodes[#nodes + 1] = {
    id = "apex", kind = "pole", label = "SCORE",
    value = (params.metrics and params.metrics.power_score) or 0,
    delta = 0, x = apex.x, y = apex.y, z = apex.z,
    active = true, color_key = "accent", radius = 6.5,
  }
  nodes[#nodes + 1] = {
    id = "nadir", kind = "pole", label = "BASE",
    value = math.floor((k_seg * 100) + 0.5),
    delta = 0, x = nadir.x, y = nadir.y, z = nadir.z,
    active = true, color_key = "good", radius = 5.5,
  }

  -- Órbita inclinada das 6 Lentes Epistêmicas
  local ep_pts = {}
  local orbit_spin = t * (0.28 + k_criat * 0.25)
  for i = 1, 6 do
    local ed = EP_DEFS[i]
    local ev = clamp(tonumber(ep[ed.id]) or 0, 0, 100)
    local ang = (i - 1) * (PI2 / 6.0) + orbit_spin
    local r = 1.24 + (ev / 100.0) * 0.14
    local ox = math.cos(ang) * r
    local oz = math.sin(ang) * r
    local oy = math.sin(ang) * 0.42
    local p = project(ox, oy, oz, yaw, pitch, zoom, cx, cy, scale)
    ep_pts[i] = { p = p, val = ev, id = ed.id }
    local ni = (i % 6) + 1
    if i > 1 then
      edges[#edges + 1] = {
        x1 = ep_pts[i - 1].p.x, y1 = ep_pts[i - 1].p.y, x2 = p.x, y2 = p.y,
        kind = "orbit", z = (ep_pts[i - 1].p.z + p.z) * 0.5,
      }
    end
    nodes[#nodes + 1] = {
      id = ed.id, kind = "epistemic", label = ed.label,
      value = math.floor(ev + 0.5), delta = 0,
      x = p.x, y = p.y, z = p.z,
      active = ev > 0, color_key = ev > 0 and "accent2" or "muted",
      radius = ev > 0 and (5.0 + (ev / 100.0) * 3.0) or 3.6,
    }
  end
  if #ep_pts == 6 then
    edges[#edges + 1] = {
      x1 = ep_pts[6].p.x, y1 = ep_pts[6].p.y, x2 = ep_pts[1].p.x, y2 = ep_pts[1].p.y,
      kind = "orbit", z = (ep_pts[6].p.z + ep_pts[1].p.z) * 0.5,
    }
  end

  -- Feixes de ressonância entre lentes acopladas
  for i = 1, #EP_PAIRS do
    local ia, ib = EP_PAIRS[i][1], EP_PAIRS[i][2]
    local pa, pb = ep_pts[ia], ep_pts[ib]
    if pa and pb and pa.val >= 25 and pb.val >= 25 then
      edges[#edges + 1] = {
        x1 = pa.p.x, y1 = pa.p.y, x2 = pb.p.x, y2 = pb.p.y,
        kind = "resonance", z = (pa.p.z + pb.p.z) * 0.5,
      }
      if show_particles then
        local u = (t * 0.85 + i * 0.31) % 1.0
        pulses[#pulses + 1] = {
          x = pa.p.x + (pb.p.x - pa.p.x) * u,
          y = pa.p.y + (pb.p.y - pa.p.y) * u,
          color_key = "accent2",
        }
      end
    end
  end

  if show_particles then
    for i = 1, 3 do
      local u = (t * 0.55 + i * 0.33) % 1.0
      pulses[#pulses + 1] = {
        x = nadir.x + (apex.x - nadir.x) * u,
        y = nadir.y + (apex.y - nadir.y) * u,
        color_key = "good",
      }
    end
  end

  table.sort(faces, function(a, b) return a.z < b.z end)
  return { faces = faces, edges = edges, nodes = nodes, pulses = pulses, rings = {} }
end

local function build_torre(params, cx, cy, scale)
  local layers = (params.metrics and params.metrics.layer_loads) or {}
  local ep = params.epistemic or {}
  local yaw, pitch, zoom = params.yaw or 0.65, params.pitch or 0.36, params.zoom or 1.0
  local t = params.t or 0.0
  local show_particles = params.show_particles ~= false

  local specs = {
    { id = "kernel",    label = "L1 KERNEL",   y = -0.82, load = tonumber(layers.kernel) or 0.75,    ck = "accent" },
    { id = "libs",      label = "L2 BIBLIOT.", y = -0.41, load = tonumber(layers.libs) or 0.65,      ck = "good" },
    { id = "taxon",     label = "L3 AGENTE",   y =  0.00, load = tonumber(layers.taxon) or 0.70,     ck = "warn" },
    { id = "epistemic", label = "L4 EPISTÊM.", y =  0.41, load = tonumber(layers.epistemic) or 0.50, ck = "accent2" },
    { id = "build",     label = "L5 BUILD",    y =  0.82, load = tonumber(layers.build) or 0.55,     ck = "good" },
  }

  local faces, edges, nodes, pulses = {}, {}, {}, {}
  local centers = {}
  for i = 1, #specs do
    local sp = specs[i]
    local half = 0.42 + sp.load * 0.48
    local py = sp.y + math.sin(t * 1.8 + i * 0.9) * 0.025
    local c1 = project(-half, py, -half, yaw, pitch, zoom, cx, cy, scale)
    local c2 = project( half, py, -half, yaw, pitch, zoom, cx, cy, scale)
    local c3 = project( half, py,  half, yaw, pitch, zoom, cx, cy, scale)
    local c4 = project(-half, py,  half, yaw, pitch, zoom, cx, cy, scale)
    local ctr = project(0, py, 0, yaw, pitch, zoom, cx, cy, scale)
    centers[i] = ctr

    faces[#faces + 1] = {
      pts = { { c1.x, c1.y }, { c2.x, c2.y }, { c3.x, c3.y }, { c4.x, c4.y } },
      z = ctr.z,
      color_key = sp.ck,
      alpha = math.floor(42 + sp.load * 58),
    }

    local tag = project(half + 0.16, py, 0, yaw, pitch, zoom, cx, cy, scale)
    nodes[#nodes + 1] = {
      id = sp.id, kind = "layer", label = sp.label,
      value = math.floor(sp.load * 100 + 0.5), delta = 0,
      x = tag.x, y = tag.y, z = tag.z,
      active = true, color_key = sp.ck, radius = 5.0 + sp.load * 2.5,
    }
    edges[#edges + 1] = { x1 = ctr.x, y1 = ctr.y, x2 = tag.x, y2 = tag.y, kind = "branch", z = ctr.z }

    -- Ramificação horizontal na camada L4 (Epistêmico)
    if sp.id == "epistemic" then
      for j = 1, 6 do
        local ed = EP_DEFS[j]
        local ev = clamp(tonumber(ep[ed.id]) or 0, 0, 100)
        local ang = (j - 1) * (PI2 / 6.0) + t * 0.25
        local br = 1.05 + (ev / 100.0) * 0.22
        local bp = project(math.cos(ang) * br, py, math.sin(ang) * br, yaw, pitch, zoom, cx, cy, scale)
        edges[#edges + 1] = {
          x1 = ctr.x, y1 = ctr.y, x2 = bp.x, y2 = bp.y,
          kind = ev > 0 and "resonance" or "ghost", z = bp.z,
        }
        nodes[#nodes + 1] = {
          id = ed.id, kind = "epistemic", label = ed.label,
          value = math.floor(ev + 0.5), delta = 0,
          x = bp.x, y = bp.y, z = bp.z,
          active = ev > 0, color_key = ev > 0 and "accent2" or "muted",
          radius = ev > 0 and 5.2 or 3.3,
        }
      end
    end
  end

  -- Coluna vertebral vertical conectando L1..L5
  for i = 1, #centers - 1 do
    edges[#edges + 1] = {
      x1 = centers[i].x, y1 = centers[i].y,
      x2 = centers[i + 1].x, y2 = centers[i + 1].y,
      kind = "spine", z = 0,
    }
  end
  if show_particles then
    for p_i = 1, 4 do
      local u = (t * 0.45 + p_i * 0.25) % 1.0
      local p_bot, p_top = centers[1], centers[#centers]
      pulses[#pulses + 1] = {
        x = p_bot.x + (p_top.x - p_bot.x) * u,
        y = p_bot.y + (p_top.y - p_bot.y) * u,
        color_key = "good",
      }
    end
  end

  table.sort(faces, function(a, b) return a.z < b.z end)
  return { faces = faces, edges = edges, nodes = nodes, pulses = pulses, rings = {} }
end

local function build_radar(params, cx, cy, scale)
  local knobs = params.knobs or {}
  local base = params.baseline or knobs
  local yaw, pitch, zoom = params.yaw or 0.0, params.pitch or 0.92, params.zoom or 1.08
  local t = params.t or 0.0
  local show_ghost = params.show_ghost ~= false

  local faces, edges, nodes, pulses, rings = {}, {}, {}, {}, {}
  local center = project(0, 0, 0, yaw, pitch, zoom, cx, cy, scale)

  -- Anéis concêntricos 25 / 50 / 75 / 100%
  for lvl = 1, 4 do
    local rr = 0.28 * lvl
    local poly = {}
    for s = 0, 24 do
      local a = s * (PI2 / 24.0)
      local p = project(math.cos(a) * rr, 0, math.sin(a) * rr, yaw, pitch, zoom, cx, cy, scale)
      poly[#poly + 1] = { p.x, p.y }
    end
    rings[#rings + 1] = poly
  end

  local live_pts, ghost_pts = {}, {}
  for i = 1, 8 do
    local d = KNOB_DEFS[i]
    local val = clamp(tonumber(knobs[d.id]) or 50, 0, 100)
    local bval = clamp(tonumber(base[d.id]) or val, 0, 100)
    local ang = (i - 1) * (PI2 / 8.0)
    local spoke_end = project(math.cos(ang) * 1.12, 0, math.sin(ang) * 1.12, yaw, pitch, zoom, cx, cy, scale)
    edges[#edges + 1] = { x1 = center.x, y1 = center.y, x2 = spoke_end.x, y2 = spoke_end.y, kind = "orbit", z = 0 }

    local lr = 0.14 + (val / 100.0) * 0.98
    local lp = project(math.cos(ang) * lr, 0.04, math.sin(ang) * lr, yaw, pitch, zoom, cx, cy, scale)
    live_pts[#live_pts + 1] = { lp.x, lp.y }

    local gr = 0.14 + (bval / 100.0) * 0.98
    local gp = project(math.cos(ang) * gr, -0.02, math.sin(ang) * gr, yaw, pitch, zoom, cx, cy, scale)
    ghost_pts[i] = gp

    nodes[#nodes + 1] = {
      id = d.id, kind = "knob", label = d.label,
      value = math.floor(val + 0.5),
      delta = math.floor(val - bval + 0.5),
      x = lp.x, y = lp.y, z = lp.z,
      active = true, color_key = d.color, radius = 6.0,
    }
  end

  faces[#faces + 1] = { pts = live_pts, z = 0.1, color_key = "accent", alpha = 78 }
  if show_ghost then
    for i = 1, 8 do
      local ni = (i % 8) + 1
      edges[#edges + 1] = {
        x1 = ghost_pts[i].x, y1 = ghost_pts[i].y, x2 = ghost_pts[ni].x, y2 = ghost_pts[ni].y,
        kind = "ghost", z = -0.1,
      }
    end
  end

  -- Feixe de varredura animado
  local sweep = project(math.cos(t * 1.4) * 1.12, 0.05, math.sin(t * 1.4) * 1.12, yaw, pitch, zoom, cx, cy, scale)
  edges[#edges + 1] = { x1 = center.x, y1 = center.y, x2 = sweep.x, y2 = sweep.y, kind = "resonance", z = 0.2 }

  return { faces = faces, edges = edges, nodes = nodes, pulses = pulses, rings = rings }
end

function M.build_scene(params)
  local w = tonumber(params.width) or 640
  local h = tonumber(params.height) or 460
  local cx = w * 0.50
  local cy = h * 0.50
  local scale = math.min(w, h) * 0.29
  local mode = params.mode or "cristal"

  if mode == "torre" then
    return build_torre(params, cx, cy, scale)
  elseif mode == "radar" then
    return build_radar(params, cx, cy, scale)
  end
  return build_cristal(params, cx, cy, scale)
end

return M
