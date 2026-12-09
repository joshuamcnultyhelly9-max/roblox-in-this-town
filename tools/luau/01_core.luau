-- core helpers: namespace, math, folders, light reset, render settings, camera
if type(_G.ITT) ~= "table" then _G.ITT = {} end
local ITT = _G.ITT
ITT.version = "core-1"

function ITT.lerp(a, b, u) return a + (b - a) * u end
function ITT.smooth(u) u = math.clamp(u, 0, 1) return u * u * (3 - 2 * u) end
function ITT.v3(t) return Vector3.new(t[1], t[2], t[3]) end

function ITT.folder(name)
  local root = workspace:FindFirstChild("ITT")
  if not root then root = Instance.new("Folder") root.Name = "ITT" root.Parent = workspace end
  if not name then return root end
  local f = root:FindFirstChild(name)
  if not f then f = Instance.new("Folder") f.Name = name f.Parent = root end
  return f
end

-- ground height under x,z (ignores our own characters and effects)
function ITT.ground(x, z, fromY)
  local p = RaycastParams.new()
  p.FilterType = Enum.RaycastFilterType.Exclude
  p.FilterDescendantsInstances = { ITT.folder() }
  local ex = { ITT.folder() }
  local y = fromY or 200
  for _ = 1, 12 do
    p.FilterDescendantsInstances = ex
    local r = workspace:Raycast(Vector3.new(x, y, z), Vector3.new(0, -400, 0), p)
    if not r then return 0 end
    local inst = r.Instance
    local model = inst:FindFirstAncestorOfClass("Model")
    local isChar = model and model:FindFirstChildOfClass("Humanoid")
    if inst.Transparency < 1 and not isChar and not inst:FindFirstAncestorOfClass("Accessory") then return r.Position.Y end
    table.insert(ex, isChar and model or inst)
  end
  return 0
end

-- light reset: switch off every post effect our preset does not own (always DoF and Blur)
ITT.OURS = { ITT_CC = true, ITT_Bloom = true, ITT_Grade = true, ITT_Sun = true }
-- strict = also switch off foreign colour effects (only once our own light preset exists); DoF and Blur always go
function ITT.lightReset(strict)
  local off = {}
  for _, root in ipairs({ game.Lighting, workspace.CurrentCamera }) do
    for _, e in ipairs(root:GetDescendants()) do
      if e:IsA("PostEffect") and e.Enabled and ((strict and not ITT.OURS[e.Name]) or e:IsA("DepthOfFieldEffect") or e:IsA("BlurEffect")) then
        e.Enabled = false
        table.insert(off, e:GetFullName())
      end
    end
  end
  local atm = {}
  for _, e in ipairs(game.Lighting:GetChildren()) do if e:IsA("Atmosphere") then table.insert(atm, e) end end
  for i = 2, #atm do atm[i].Parent = ITT.folder("Parked") table.insert(off, "moved extra Atmosphere") end
  return off
end

function ITT.renderMode(on)
  local r = settings().Rendering
  local cam = workspace.CurrentCamera
  if on then
    r.EditQualityLevel = Enum.QualityLevel.Level21
    pcall(function() r.MeshPartDetailLevel = Enum.MeshPartDetailLevel.Level00 end)
    cam.CameraType = Enum.CameraType.Scriptable
  else
    cam.CameraType = Enum.CameraType.Fixed
    r.EditQualityLevel = Enum.QualityLevel.Automatic
    pcall(function() r.MeshPartDetailLevel = Enum.MeshPartDetailLevel.DistanceBased end)
  end
  return tostring(cam.CameraType)
end

-- camera: blend look directions as yaw/pitch angles, never as vectors
local function angles(d)
  return math.atan2(-d.X, -d.Z), math.asin(math.clamp(d.Y / d.Magnitude, -1, 1))
end
function ITT.blendView(pos1, look1, pos2, look2, u)
  local y1, p1 = angles(look1 - pos1)
  local y2, p2 = angles(look2 - pos2)
  local dy = ((y2 - y1 + math.pi) % (2 * math.pi)) - math.pi
  local yaw, pitch = y1 + dy * u, p1 + (p2 - p1) * u
  local dir = Vector3.new(-math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch))
  local pos = pos1:Lerp(pos2, u)
  local dist = ITT.lerp((look1 - pos1).Magnitude, (look2 - pos2).Magnitude, u)
  return pos, pos + dir * dist
end

function ITT.setCam(pos, look, fov)
  local cam = workspace.CurrentCamera
  cam.CameraType = Enum.CameraType.Scriptable
  cam.FieldOfView = fov or 70
  cam.CFrame = CFrame.lookAt(pos, look)
  cam.Focus = CFrame.new(look)            -- without this Studio re-aims the edit camera at the old Focus during capture
  return string.format("%.3f,%.3f,%.3f,%.3f,%.3f,%.3f", pos.X, pos.Y, pos.Z, look.X, look.Y, look.Z)
end

return "core ok"
