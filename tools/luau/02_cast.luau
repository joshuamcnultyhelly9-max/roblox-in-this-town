-- cast: R6 characters built by code, drawn face card, floating "last words" sign, pose helpers
local ITT = _G.ITT
local Players = game:GetService("Players")
ITT.chars = (type(ITT.chars) == "table") and ITT.chars or {}

local function c3(t, d) if not t then return d end return Color3.fromRGB(t[1], t[2], t[3]) end

-- face card in front of the head (classic Weld, not WeldConstraint), drawn with frames: no uploads needed
local function makeFace(head, spec)
  local old = head:FindFirstChild("ITT_Face") if old then old:Destroy() end
  local dec = head:FindFirstChildOfClass("Decal") if dec then dec:Destroy() end
  local card = Instance.new("Part")
  card.Name = "ITT_Face" card.Size = Vector3.new(1.25, 1.25, 0.05) card.Transparency = 1
  card.CanCollide = false card.Massless = true card.Anchored = false
  local w = Instance.new("Weld") w.Part0 = head w.Part1 = card w.C0 = CFrame.new(0, 0, -0.62) w.Parent = card
  card.CFrame = head.CFrame * w.C0
  card.Parent = head
  local g = Instance.new("SurfaceGui") g.Name = "G" g.Face = Enum.NormalId.Front
  g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud g.PixelsPerStud = 400 g.LightInfluence = 1 g.Parent = card
  local ink = c3(spec and spec.ink, Color3.fromRGB(25, 20, 20))
  local function box(name, x, y, w2, h2, round)
    local f = Instance.new("Frame") f.Name = name f.BackgroundColor3 = ink f.BorderSizePixel = 0
    f.AnchorPoint = Vector2.new(0.5, 0.5) f.Position = UDim2.fromScale(x, y) f.Size = UDim2.fromScale(w2, h2)
    local c = Instance.new("UICorner") c.CornerRadius = UDim.new(round or 0.5, 0) c.Parent = f
    f.Parent = g
    return f
  end
  box("EyeL", 0.36, 0.40, 0.10, 0.17) box("EyeR", 0.64, 0.40, 0.10, 0.17)
  box("BrowL", 0.36, 0.25, 0.16, 0.035, 0.2) box("BrowR", 0.64, 0.25, 0.16, 0.035, 0.2)
  box("Mouth", 0.5, 0.68, 0.24, 0.04, 0.5)
  return card
end

-- mouth: 0 closed .. 1 open; mood "neutral" | "smile" | "shock" | "sad"
function ITT.setFace(id, open, mood)
  local c = ITT.chars[id] if not c then return end
  local g = c.face and c.face:FindFirstChild("G") if not g then return end
  local m = g.Mouth
  local w, h = 0.24, 0.04 + 0.16 * open
  if mood == "shock" then w, h = 0.16, 0.22 elseif mood == "smile" and open < 0.2 then w, h = 0.30, 0.06 end
  m.Size = UDim2.fromScale(w, h)
  local by = (mood == "shock") and 0.20 or ((mood == "sad") and 0.27 or 0.25)
  local rot = (mood == "sad") and 12 or 0
  g.BrowL.Position = UDim2.fromScale(0.36, by) g.BrowR.Position = UDim2.fromScale(0.64, by)
  g.BrowL.Rotation = -rot g.BrowR.Rotation = rot
end

-- floating words: a camera-facing part with a SurfaceGui (BillboardGuis are not captured by screen_capture)
local function makeSign(model)
  local p = Instance.new("Part") p.Name = "ITT_Sign" p.Anchored = true p.CanCollide = false p.CanQuery = false
  p.Transparency = 1 p.Size = Vector3.new(6, 1.4, 0.05) p.Parent = model
  local g = Instance.new("SurfaceGui") g.Name = "G" g.Face = Enum.NormalId.Front g.LightInfluence = 0
  g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud g.PixelsPerStud = 60 g.Parent = p
  local t = Instance.new("TextLabel") t.Name = "T" t.BackgroundTransparency = 1 t.Size = UDim2.fromScale(1, 1)
  t.Font = Enum.Font.FredokaOne t.TextScaled = true t.TextColor3 = Color3.new(1, 1, 1)
  t.TextStrokeTransparency = 0.2 t.Text = "" t.Parent = g
  return p
end

function ITT.makeChar(id, spec)
  spec = spec or {}
  local old = ITT.folder("Cast"):FindFirstChild(id) if old then old:Destroy() end
  local d = Instance.new("HumanoidDescription")
  local skin = c3(spec.skin, Color3.fromRGB(234, 184, 146))
  d.HeadColor = skin d.LeftArmColor = skin d.RightArmColor = skin
  d.TorsoColor = c3(spec.shirt, Color3.fromRGB(60, 90, 160))
  d.LeftLegColor = c3(spec.pants, Color3.fromRGB(40, 40, 50)) d.RightLegColor = d.LeftLegColor
  if spec.hair then d.HairAccessory = tostring(spec.hair) end
  if spec.hat then d.HatAccessory = tostring(spec.hat) end
  if spec.shirtId then d.Shirt = spec.shirtId end
  if spec.pantsId then d.Pants = spec.pantsId end
  local m = Players:CreateHumanoidModelFromDescription(d, Enum.HumanoidRigType.R6)
  m.Name = id
  for _, x in ipairs(m:GetDescendants()) do
    if x:IsA("LuaSourceContainer") or x:IsA("Sound") then x:Destroy() end
    if x:IsA("BasePart") then x.CanCollide = false end
  end
  local hum = m:FindFirstChildOfClass("Humanoid")
  hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
  m.HumanoidRootPart.Anchored = true
  local torso = m.Torso
  local joints = {}
  for _, n in ipairs({ "Right Shoulder", "Left Shoulder", "Right Hip", "Left Hip", "Neck" }) do
    local j = torso:FindFirstChild(n)
    if j then joints[n] = { j = j, c0 = j.C0 } end
  end
  m.Parent = ITT.folder("Cast")
  -- pivot height above the feet, measured (the rig's pivot is not always the root part)
  local leg = m:FindFirstChild("Right Leg")
  local feet = m:GetPivot().Position.Y - (leg and (leg.Position.Y - leg.Size.Y / 2) or (m:GetPivot().Position.Y - 3))
  local c = { id = id, model = m, joints = joints, spec = spec, feet = feet }
  c.face = makeFace(m.Head, spec.face)
  c.sign = makeSign(m)
  ITT.chars[id] = c
  local acc = 0 for _, x in ipairs(m:GetChildren()) do if x:IsA("Accessory") then acc += 1 end end
  return string.format("%s built, accessories=%d, joints=%d", id, acc, #(function() local t = {} for k in pairs(joints) do table.insert(t, k) end return t end)())
end

-- pose by angles (degrees); rArm/lArm: swing forward(+)/back (walk), rRaise/lRaise: sideways; legs: swing
function ITT.pose(id, p)
  local c = ITT.chars[id] if not c then return end
  p = p or {}
  local J = c.joints
  local function set(n, cf) if J[n] then J[n].j.C0 = J[n].c0 * cf end end
  local r = math.rad
  set("Right Shoulder", CFrame.Angles(0, 0, r(p.rArm or 0)) * CFrame.Angles(r(p.rRaise or 0), 0, 0))
  set("Left Shoulder", CFrame.Angles(0, 0, -r(p.lArm or 0)) * CFrame.Angles(r(p.lRaise or 0), 0, 0))
  set("Right Hip", CFrame.Angles(0, 0, r(p.rLeg or 0)))
  set("Left Hip", CFrame.Angles(0, 0, -r(p.lLeg or 0)))
  set("Neck", CFrame.Angles(r(p.nod or 0), 0, r(p.headTurn or 0)))
end

-- place a character by its feet at x,z facing yaw (degrees, 0 = looking along -Z)
function ITT.place(id, x, z, yaw, lift)
  local c = ITT.chars[id] if not c then return end
  local gy = ITT.ground(x, z)
  local hip = (c.feet or 3) + (lift or 0)
  c.model:PivotTo(CFrame.new(x, gy + hip, z) * CFrame.Angles(0, math.rad(yaw or 0), 0))
end

function ITT.sign(id, text, color, camPos)
  local c = ITT.chars[id] if not c then return end
  local s = c.sign
  s.G.T.Text = text or ""
  s.Size = Vector3.new(math.clamp(#(text or "") * 0.42, 2, 9), 1.1, 0.05)
  s.G.T.TextColor3 = color or Color3.new(1, 1, 1)
  local headPos = c.model.Head.Position + Vector3.new(0, 2.4, 0)
  if camPos then
    local flat = Vector3.new(camPos.X, headPos.Y, camPos.Z)
    if (flat - headPos).Magnitude < 0.01 then flat = headPos + Vector3.new(0, 0, 1) end
    s.CFrame = CFrame.lookAt(headPos, flat)
  else
    s.CFrame = CFrame.new(headPos)
  end
end

function ITT.hide(id, hidden)
  local c = ITT.chars[id] if not c then return end
  if hidden then c.model:PivotTo(CFrame.new(0, -500, 0)) end
end

return "cast ok"
