-- Psyche desktop: ultrawide layout, evening color temperature and Windows-style keys.
-- Windows float by default (apply.sh) and open filling the work area. A workspace
-- switched to tiling never has more than two columns.
hl.config({
  general = {
    layout = "master",
    gaps_in = 5,
    gaps_out = 10,
  },
  master = {
    orientation = "left",
    mfact = 0.5,
    new_status = "slave",
  },
})

-- Click to focus, so overlapping windows stay put under the pointer.
hl.config({ input = { follow_mouse = 2 } })

-- Chromium's tab strip has no window buttons, so it takes a title bar too.
if hl.plugin and hl.plugin.hyprbars then
  hl.window_rule({ match = { class = o.chromium_browsers }, ["hyprbars:no_bar"] = false })
  hl.config({ plugin = { hyprbars = { on_double_click = PSYCHE_TOGGLE_FILL } } })
end

o.launch_on_start("hyprsunset")


local MINIMIZED = "special:minimized"

local function by_recent_use(windows)
  table.sort(windows, function(a, b) return a.focus_history_id < b.focus_history_id end)
  return windows
end

local function restore(window)
  local here = hl.get_active_workspace()
  if not here then return end
  local target = "address:" .. window.address
  hl.dispatch(hl.dsp.window.move({ workspace = tostring(here.id), follow = false, window = target }))
  hl.dispatch(hl.dsp.focus({ window = target }))
end

-- Alt+Tab walks every window in most-recently-used order, minimized ones included,
-- like Windows. The psyche.window-switcher plugin shows the walk; releasing Alt
-- switches to the selected window and Escape cancels.
local walk, position = nil, 1
local ESCAPE, ALT_L, ALT_R = 9, 64, 108

local function alt_tab(step)
  return function()
    if not walk then
      walk, position = {}, 1
      for _, window in ipairs(by_recent_use(hl.get_windows())) do
        local workspace = window.workspace
        if window.mapped and workspace and (workspace.name == MINIMIZED or (workspace.id or 0) > 0) then
          table.insert(walk, window.address)
        end
      end
    end
    if #walk == 0 then
      walk = nil
      return
    end
    position = (position - 1 + step) % #walk + 1
    hl.dispatch(hl.dsp.event("psyche-switcher show " .. position - 1 .. " " .. table.concat(walk, " ")))
  end
end

o.rebind("ALT + TAB", "Switch window (most recent first)", alt_tab(1))
o.rebind("ALT + SHIFT + TAB", "Switch window backwards", alt_tab(-1))

hl.on("input.keyboard.key", function(keycode, _, state)
  if not walk then return end
  local released = state == 0 and (keycode == ALT_L or keycode == ALT_R)
  if not released and not (state == 1 and keycode == ESCAPE) then return end
  local window = released and hl.get_window("address:" .. walk[position])
  walk = nil
  hl.dispatch(hl.dsp.event("psyche-switcher hide"))
  if not window then return end
  if window.workspace and window.workspace.name == MINIMIZED then
    restore(window)
  else
    hl.dispatch(hl.dsp.focus({ window = "address:" .. window.address }))
  end
  hl.dispatch(hl.dsp.window.bring_to_top())
end)

local GAP, TITLEBAR = 10, 30

local function work_area(monitor)
  local reserved = monitor.reserved or {}
  local left, top = reserved.left or 0, reserved.top or 0
  return {
    x = monitor.x + left + GAP,
    y = monitor.y + top + GAP + TITLEBAR,
    w = math.floor(monitor.width / monitor.scale) - left - (reserved.right or 0) - GAP * 2,
    h = math.floor(monitor.height / monitor.scale) - top - (reserved.bottom or 0) - GAP * 2 - TITLEBAR,
  }
end

local function set_box(window, box)
  local target = "address:" .. window.address
  hl.dispatch(hl.dsp.window.resize({ x = box.w, y = box.h, relative = false, window = target }))
  hl.dispatch(hl.dsp.window.move({ x = box.x, y = box.y, relative = false, window = target }))
end

local function fills(window, area)
  return math.abs(window.at.x - area.x) <= 2 and math.abs(window.at.y - area.y) <= 2
    and math.abs(window.size.x - area.w) <= 2 and math.abs(window.size.y - area.h) <= 2
end

-- The size each filled window goes back to.
local smaller = {}

local function fill(window)
  local area = work_area(window.monitor)
  if window.size.x < area.w * 0.95 then
    smaller[window.address] = { x = window.at.x, y = window.at.y, w = window.size.x, h = window.size.y }
  end
  set_box(window, area)
end

local function unfill(window)
  local area = work_area(window.monitor)
  local w, h = math.floor(area.w * 0.5), math.floor(area.h * 0.75)
  set_box(window, smaller[window.address]
    or { x = area.x + math.floor((area.w - w) / 2), y = area.y + math.floor((area.h - h) / 2), w = w, h = h })
end

local function leave_fullscreen(window)
  if (window.fullscreen or 0) == 0 then return false end
  hl.dispatch(hl.dsp.window.fullscreen({ mode = "maximized", action = "unset", window = window }))
  return true
end

-- A tiled window has no title bar, so expanding one floats it again.
local function toggle_fill(window)
  if not window or leave_fullscreen(window) then return end
  if not window.floating then
    hl.dispatch(hl.dsp.window.float({ action = "on", window = window }))
    fill(window)
  elseif fills(window, work_area(window.monitor)) then
    unfill(window)
  else
    fill(window)
  end
end

function psyche_toggle_fill(address)
  toggle_fill(hl.get_window("address:" .. address))
end

hl.on("window.open", function(window)
  if window.floating and o.has_tag(window, "omarchy-mode-opened") then fill(window) end
end)
hl.on("window.destroy", function(window)
  if window then smaller[window.address] = nil end
end)

local function restore_last_minimized()
  local waiting = {}
  for _, window in ipairs(hl.get_windows()) do
    if window.workspace and window.workspace.name == MINIMIZED then
      table.insert(waiting, window)
    end
  end
  local last = by_recent_use(waiting)[1]
  if last then restore(last) end
end

-- Win+Down steps down like Windows: full -> smaller -> minimized.
local function step_down()
  local window = hl.get_active_window()
  if not window or leave_fullscreen(window) then return end
  if window.floating and fills(window, work_area(window.monitor)) then
    unfill(window)
  else
    hl.exec_cmd("omarchy-hyprland-window-minimize")
  end
end

-- Win+Left/Right: a floating window takes that half of the screen, a tiled one swaps.
local function fill_half(window, side)
  local box = work_area(window.monitor)
  local half = math.floor((box.w - GAP) / 2)
  if side == "r" then box.x = box.x + half + GAP end
  box.w = half
  set_box(window, box)
end

local function snap(side)
  return function()
    local window = hl.get_active_window()
    if not window then return end
    if not window.floating then
      hl.dispatch(hl.dsp.window.swap({ direction = side }))
      return
    end
    leave_fullscreen(window)
    fill_half(window, side)
  end
end

-- Dragging a window against the left or right edge fills that half; the top edge
-- fills the screen. Title bars keep the button release to themselves, so a drag shows only
-- as a window moving in step with the pointer, and the snap happens at the edge.
local EDGE, last = 3, nil
local function edge_snap()
  local cursor = hl.get_cursor_pos()
  if not cursor or (last and cursor.x == last.x and cursor.y == last.y) then return end
  local window = hl.get_active_window()
  if not window or not window.floating or (window.fullscreen or 0) ~= 0 then
    last = nil
    return
  end
  local now = { x = cursor.x, y = cursor.y, address = window.address, wx = window.at.x, wy = window.at.y, w = window.size.x, h = window.size.y }
  local before = last
  last = now
  if not before or before.address ~= now.address or before.w ~= now.w or before.h ~= now.h then return end
  local dx, dy = now.wx - before.wx, now.wy - before.wy
  local in_step = (dx ~= 0 or dy ~= 0)
    and math.abs(dx - (now.x - before.x)) <= 2 and math.abs(dy - (now.y - before.y)) <= 2
  if not in_step then return end

  local monitor = window.monitor
  local x, y = now.x - monitor.x, now.y - monitor.y
  local side = x <= EDGE and "l" or x >= monitor.width / monitor.scale - 1 - EDGE and "r" or nil
  if not side and y > EDGE then return end
  hl.dispatch(hl.dsp.window.drag()) -- Outside a key press this ends the drag.
  if side then
    fill_half(window, side)
  else
    fill(window)
  end
  last = nil
end
hl.timer(edge_snap, { type = "repeat", timeout = 40 })

-- Win+D goes to an empty workspace and back; nothing is moved or minimized.
local function show_desktop()
  local workspace = hl.get_active_workspace()
  if workspace and #hl.get_workspace_windows(tostring(workspace.id)) > 0 then
    hl.dispatch(hl.dsp.focus({ workspace = "empty" }))
  else
    hl.dispatch(hl.dsp.focus({ workspace = "previous" }))
  end
end

o.bind("ALT + F4", "Close window", hl.dsp.window.close())
o.rebind("SUPER + UP", "Fill the screen / smaller window", function() toggle_fill(hl.get_active_window()) end)
o.rebind("SUPER + DOWN", "Smaller window, then minimize", step_down)
o.rebind("SUPER + ALT + M", "Bring back last minimized window", restore_last_minimized)
o.rebind("SUPER + LEFT", "Snap window to the left half", snap("l"))
o.rebind("SUPER + RIGHT", "Snap window to the right half", snap("r"))
o.rebind("SUPER + SHIFT + LEFT", "Focus window to the left", hl.dsp.focus({ direction = "l" }))
o.rebind("SUPER + SHIFT + RIGHT", "Focus window to the right", hl.dsp.focus({ direction = "r" }))
o.rebind("SUPER + SHIFT + UP", "Focus window above", hl.dsp.focus({ direction = "u" }))
o.rebind("SUPER + SHIFT + DOWN", "Focus window below", hl.dsp.focus({ direction = "d" }))
o.rebind("SUPER + D", "Show desktop / go back", show_desktop)

o.rebind("SUPER + SHIFT + S", "Screenshot", "omarchy-capture-screenshot")
o.rebind("SUPER + E", "File manager", { omarchy = "files" })
o.rebind("SUPER + V", "Clipboard history", { panel = "omarchy.clipboard" })
o.rebind("SUPER + CTRL + V", "Universal paste", o.universal_paste)
o.rebind("SUPER + L", "Lock", "omarchy-system-lock")
o.rebind("SUPER + CTRL + L", "Cycle workspace layout", "omarchy-hyprland-workspace-layout-toggle")
o.rebind("CTRL + SHIFT + ESCAPE", "System monitor", { tui = "btop", focus = true })

-- Promote the focused window to the left half.
o.rebind("SUPER + J", "Make this the main (left) window", hl.dsp.layout("swapwithmaster"))

-- T3 Code is the coding agent everywhere: bin/omarchy-agent goes ahead of Omarchy's
-- own, for the menu, the agents panel, crash reports and the keys below.
local bin_dir = os.getenv("HOME") .. "/.local/share/psyche/bin"
local path = { bin_dir }
for entry in os.getenv("PATH"):gmatch("[^:]+") do
  if entry ~= bin_dir then table.insert(path, entry) end
end
hl.env("PATH", table.concat(path, ":"))
o.rebind("SUPER + SHIFT + CTRL + A", "T3 Code", "omarchy-agent")
o.rebind("SUPER + code:49", "T3 Code", "omarchy-agent")
