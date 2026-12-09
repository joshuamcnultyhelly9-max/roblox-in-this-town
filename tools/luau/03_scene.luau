-- scene: frame(t) is a pure function of t over ITT.plan (resolved plan, all times in seconds)
local ITT = _G.ITT
local HS = game:GetService("HttpService")

function ITT.setPlan(json)
  ITT.plan = HS:JSONDecode(json)
  return "plan ok"
end

local function c3(t) return t and Color3.fromRGB(t[1], t[2], t[3]) or nil end

-- character state at time t: x, z, yaw, walking phase, pose, mood, sign, hidden
function ITT.charState(id, t)
  local keys = (ITT.plan.beats or {})[id] or {}
  local s = { x = 0, z = 0, yaw = 0, walk = nil, pose = nil, mood = "neutral", hidden = false, signText = nil, signColor = nil, talk = 0 }
  for _, k in ipairs(keys) do
    if k.at and (k.t or 0) <= t then
      s.x, s.z = k.at[1], k.at[2]
      if k.yaw then s.yaw = k.yaw end
      s.hidden = false
    end
    if k.hide ~= nil and (k.t or 0) <= t then s.hidden = k.hide end
    if k.walk and k.t0 <= t then
      local pts = k.walk
      local total = 0
      for i = 2, #pts do total += math.sqrt((pts[i][1] - pts[i - 1][1]) ^ 2 + (pts[i][2] - pts[i - 1][2]) ^ 2) end
      local u = math.clamp((t - k.t0) / math.max(k.t1 - k.t0, 0.01), 0, 1)
      local want = total * u
      for i = 2, #pts do
        local a, b = pts[i - 1], pts[i]
        local seg = math.sqrt((b[1] - a[1]) ^ 2 + (b[2] - a[2]) ^ 2)
        if want <= seg or i == #pts then
          local v = seg > 0 and math.min(want / seg, 1) or 1
          s.x, s.z = a[1] + (b[1] - a[1]) * v, a[2] + (b[2] - a[2]) * v
          if seg > 0 then s.yaw = math.deg(math.atan2(-(b[1] - a[1]), -(b[2] - a[2]))) end
          break
        end
        want -= seg
      end
      if t < k.t1 then s.walk = (t - k.t0) * (k.speed or 4) / 2.2 else s.walk = nil end
      if t >= k.t1 and k.endYaw then s.yaw = k.endYaw end
    end
    local inside = k.t0 and k.t1 and t >= k.t0 and t < k.t1
    if inside and k.pose then s.pose = k.pose end
    if inside and k.mood then s.mood = k.mood end
    if inside and k.sign then s.signText = k.sign end
    if inside and k.signColor then s.signColor = k.signColor end
    if inside and k.talk then s.talk = 0.5 + 0.5 * math.abs(math.sin((t - k.t0) * 13)) end
  end
  return s
end

local function headOf(id)
  local c = ITT.chars[id]
  return c and c.model.Head.Position or Vector3.zero
end

-- a camera station: explicit pos/look, or relative to a subject (dist, yaw deg around it, h height)
local function station(st, t)
  local pos, look
  if st.subject then
    local hp = headOf(st.subject)
    local yaw = math.rad(st.yaw or 0)
    local dist = st.dist or 10
    look = hp + Vector3.new(0, st.lookDy or -0.6, 0)
    pos = Vector3.new(hp.X - math.sin(yaw) * dist, (st.h and (ITT.ground(hp.X, hp.Z) + st.h)) or (hp.Y + 2.5), hp.Z - math.cos(yaw) * dist)
  else
    pos = ITT.v3(st.pos)
  end
  if st.look then
    if type(st.look) == "string" then look = headOf(st.look) + Vector3.new(0, -0.6, 0) else look = ITT.v3(st.look) end
  end
  look = look or (pos + Vector3.new(0, 0, -1))
  return pos, look, st.fov
end

function ITT.camAt(t)
  local shots = ITT.plan.shots or {}
  local shot = shots[1]
  for _, sh in ipairs(shots) do if t >= sh.t0 then shot = sh end end
  if not shot then return Vector3.new(0, 10, 20), Vector3.zero, 70 end
  local sts = shot.stations
  if #sts == 1 or t <= sts[1].t then
    local p, l, f = station(sts[1], t) return p, l, f or shot.fov
  end
  for i = 2, #sts do
    if t <= sts[i].t or i == #sts then
      local a, b = sts[i - 1], sts[i]
      local u = math.clamp((t - a.t) / math.max(b.t - a.t, 0.001), 0, 1)
      u = (b.ease == "linear") and u or ITT.smooth(u)
      local p1, l1, f1 = station(a, t)
      local p2, l2, f2 = station(b, t)
      local p, l = ITT.blendView(p1, l1, p2, l2, u)
      return p, l, ITT.lerp(f1 or shot.fov or 70, f2 or shot.fov or 70, u)
    end
  end
end

function frame(t)
  local plan = ITT.plan
  -- 1. pose every character
  for id, spec in pairs(plan.cast or {}) do
    local c = ITT.chars[id]
    if c then
      local s = ITT.charState(id, t)
      if s.hidden then
        ITT.hide(id, true)
      else
        ITT.place(id, s.x, s.z, s.yaw)
        local p = s.pose or {}
        if s.walk then
          local sw = math.sin(s.walk * math.pi) * 35
          p = { rArm = sw, lArm = sw, rLeg = 0, lLeg = 0 }
          ITT.pose(id, p)
          local J = c.joints
          if J["Right Hip"] then J["Right Hip"].j.C0 = J["Right Hip"].c0 * CFrame.Angles(0, 0, math.rad(-sw)) end
          if J["Left Hip"] then J["Left Hip"].j.C0 = J["Left Hip"].c0 * CFrame.Angles(0, 0, math.rad(-sw)) end
        else
          ITT.pose(id, p)
        end
        ITT.setFace(id, s.talk, s.mood)
        c.state = s
      end
    end
  end
  -- 2. camera
  local pos, look, fov = ITT.camAt(t)
  -- 3. signs face the camera
  for id, spec in pairs(plan.cast or {}) do
    local c = ITT.chars[id]
    if c and c.state and not c.state.hidden then
      local text = c.state.signText or spec.words or ""
      ITT.sign(id, text, c3(c.state.signColor or spec.wordsColor), pos)
    end
  end
  -- 4. per-story hook (pure function of t)
  if type(ITT.hook) == "function" then ITT.hook(t, pos, look) end
  return ITT.setCam(pos, look, fov)
end
_G.frame = frame

-- composition at t: people in the 9:16 crop, biggest head share of frame height
function ITT.compose(t)
  frame(t)
  local cam = workspace.CurrentCamera
  local vs = cam.ViewportSize
  local cw = vs.Y * 9 / 16
  local x0 = (vs.X - cw) / 2
  local rp = RaycastParams.new() rp.FilterType = Enum.RaycastFilterType.Exclude
  rp.FilterDescendantsInstances = { ITT.folder("Cast") }
  local n, big = 0, 0
  for id, c in pairs(ITT.chars) do
    if c.state and not c.state.hidden and c.model.Parent then
      local h = c.model.Head.Position
      local top = cam:WorldToViewportPoint(h + Vector3.new(0, 0.6, 0))
      local p, onScreen = cam:WorldToViewportPoint(h)
      if onScreen and p.Z > 0 and p.X >= x0 and p.X <= x0 + cw and p.Y >= 0 and p.Y <= vs.Y then
        local hit = workspace:Raycast(cam.CFrame.Position, h - cam.CFrame.Position, rp)
        if not hit then
          n += 1
          big = math.max(big, math.abs(p.Y - top.Y) * 2 / vs.Y)
        end
      end
    end
  end
  return n, big, cam.FieldOfView, cam.CFrame.Position.Y - ITT.ground(cam.CFrame.Position.X, cam.CFrame.Position.Z)
end

function ITT.composeRange(t0, t1, step)
  local rows = {}
  local t = t0
  while t <= t1 + 1e-6 do
    local n, big, fov, h = ITT.compose(t)
    table.insert(rows, string.format("%.2f,%d,%.3f,%.1f,%.2f", t, n, big, fov, h))
    t += step
  end
  return table.concat(rows, "\n")
end

-- rebuild the cast listed in the plan (only missing characters unless force)
function ITT.buildCast(force)
  local out = {}
  for id, spec in pairs(ITT.plan.cast or {}) do
    if force or not ITT.chars[id] or not ITT.chars[id].model.Parent then
      table.insert(out, ITT.makeChar(id, spec))
    end
  end
  return table.concat(out, "\n")
end

return "scene ok"
