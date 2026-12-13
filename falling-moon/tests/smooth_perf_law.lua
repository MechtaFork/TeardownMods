-- Version 3 laws (Workshop comment 12.12.2026: "could you ples make it less glithy").
-- 1. Tremors: one ground motion for every body. In one physics step all pushes point the same
--    way (version 2 kicked each body in its own random direction: objects jittered), they do not
--    add up to a hop upwards (version 2 had an upward bias), and a single push is small.
-- 2. Performance setting: per-step work (holes, impact blasts, particles) follows the level,
--    Low still finishes the whole destruction, High keeps the version 2 load.
local function V(x, y, z) return { x, y, z } end
local function srv() return T.env().server end
local function sh() return T.sharedOf() end
local function hlen(v) return math.sqrt(v[1] * v[1] + v[3] * v[3]) end

H.addPlayer(1, V(0, 0, 0))
H.P(1).pitch = 0
H.addStaticBox(V(-30, 0, -70), V(30, 10, -69), "masonry")
math.randomseed(11)
local heavy = {}
for i = 1, 24 do
	local a = i / 24 * 6.2832
	heavy[H.addBody { pos = V(math.cos(a) * 12, 0.25, math.sin(a) * 12), mass = 100 + 8 * i }] = true
end
for i = 1, 60 do
	local a = math.random() * 6.28
	local r = 3 + math.random() * 100
	H.addBody { pos = V(math.cos(a) * r, 0.25, -69 + math.sin(a) * r), mass = 10 + math.random() * 200 }
end

T.load("main.lua", "main")
T.init("main")
T.frames(2)
T.select("fallingmoon"); T.frames(1)

-- record every impulse with the frame it came in (the server's own global, replaced in its env)
local env = T.env()
local realImpulse = env.ApplyBodyImpulse
local log = {}
env.ApplyBodyImpulse = function(b, pos, imp)
	log[#log + 1] = { f = H.frame, b = b, imp = { imp[1], imp[2], imp[3] } }
	return realImpulse(b, pos, imp)
end
local function massOf(b) return H.bodies[b].mass end

local function callMoon(perf)
	H.reg["savegame.mod.performance"] = perf
	T.press("usetool"); T.frames(2)
	T.check(sh().m.phase == "approach", "moon called (performance " .. perf .. ")")
	srv().ev.T = 20
	sh().m.T = 20
end

---------------------------------------------------------------------------
-- 1. tremors
---------------------------------------------------------------------------
callMoon(2)
T.runUntil(function() return sh().m.prog > 0.75 end, 2000)
local from = #log + 1
T.runUntil(function() return sh().m.prog > 0.98 end, 2000)
local byFrame, sumUp, sumAbs, maxDv, n = {}, 0, 0, 0, 0
for i = from, #log do
	local e = log[i]
	if heavy[e.b] then
		local m = massOf(e.b)
		local dv = { e.imp[1] / m, e.imp[2] / m, e.imp[3] / m }
		byFrame[e.f] = byFrame[e.f] or {}
		table.insert(byFrame[e.f], dv)
		sumUp = sumUp + dv[2]
		sumAbs = sumAbs + math.abs(dv[2])
		maxDv = math.max(maxDv, math.sqrt(dv[1] ^ 2 + dv[2] ^ 2 + dv[3] ^ 2))
		n = n + 1
	end
end
local worstCos, frames = 1, 0
for _, list in pairs(byFrame) do
	if #list >= 2 then
		frames = frames + 1
		for i = 2, #list do
			local a, b = list[1], list[i]
			local la, lb = hlen(a), hlen(b)
			if la > 1e-4 and lb > 1e-4 then
				worstCos = math.min(worstCos, (a[1] * b[1] + a[3] * b[3]) / (la * lb))
			end
		end
	end
end
print(string.format("tremors: %d pushes on heavy bodies in %d frames, worst cos %.3f, up/abs %.2f, max dv %.2f m/s",
	n, frames, worstCos, sumAbs > 0 and sumUp / sumAbs or 0, maxDv))
T.check(n > 100 and frames > 20, "tremors push the heavy bodies (" .. n .. ")")
T.check(worstCos > 0.95, string.format("all bodies are pushed the same way in one step (worst cos %.3f)", worstCos))
T.check(sumAbs > 0 and math.abs(sumUp) / sumAbs < 0.25, string.format("no hop upwards: vertical pushes cancel out (%.2f)", sumUp / sumAbs))
T.check(maxDv < 0.3, string.format("one push changes speed by less than 0.3 m/s (%.2f; version 2 up to 2.9)", maxDv))

---------------------------------------------------------------------------
-- 2. performance levels: per-frame work during the impact
---------------------------------------------------------------------------
local function impactRun(perf)
	if sh().m.phase ~= "approach" then callMoon(perf) end
	local ex0 = #H.explosions
	T.runUntil(function() return sh().m.phase == "impact" end, 2000)
	local blasts = #H.explosions - ex0
	local maxHoles, holes0, p0, f0, prevHoles = 0, H.calls.MakeHole or 0, H.particles, H.frame, H.calls.MakeHole or 0
	local hook = function()
		local h = H.calls.MakeHole or 0
		maxHoles = math.max(maxHoles, h - prevHoles)
		prevHoles = h
	end
	T.frameHooks[#T.frameHooks + 1] = hook
	T.runUntil(function() return sh().m.phase == "aftermath" end, 3000)
	local secs = (H.frame - f0) / 60
	local pps = (H.particles - p0) / math.max(secs, 1e-6)
	T.runUntil(function() return sh().m.phase == "idle" end, 6000)
	table.remove(T.frameHooks)
	local holes = (H.calls.MakeHole or 0) - holes0
	print(string.format("performance %d: impact blasts %d, max holes/frame %d, holes %d, particles/s on the front %.0f, idle %s",
		perf, blasts, maxHoles, holes, pps, tostring(sh().m.phase == "idle")))
	return { blasts = blasts, maxHoles = maxHoles, holes = holes, pps = pps, idle = sh().m.phase == "idle" }
end

local mid = impactRun(2)   -- the moon called above at Medium
local low = impactRun(1)
local high = impactRun(3)

T.check(low.blasts == 1 + 2 and mid.blasts == 1 + 4 and high.blasts == 1 + 6,
	string.format("impact blasts follow the level (%d / %d / %d)", low.blasts, mid.blasts, high.blasts))
T.check(low.maxHoles <= 20 and mid.maxHoles <= 35 and high.maxHoles <= 60,
	string.format("holes per frame within the level (%d / %d / %d)", low.maxHoles, mid.maxHoles, high.maxHoles))
T.check(low.maxHoles <= 0.7 * high.maxHoles, string.format("Low punches far fewer holes per frame than High (%d vs %d)", low.maxHoles, high.maxHoles))
T.check(low.idle and low.holes >= 50, "Low still finishes the destruction (" .. low.holes .. " holes)")
T.check(high.pps <= 360, string.format("particles at High stay under 360 a second (%.0f)", high.pps))
T.check(low.pps < 0.5 * high.pps, string.format("Low spawns far fewer particles (%.0f vs %.0f)", low.pps, high.pps))

-- options screen has the new row
T.loadOptions("options.lua")
T.drawOptions(1)
T.check(T.hasText("Performance (lower = smoother)"), "options: performance row")
