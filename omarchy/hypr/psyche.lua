-- Psyche desktop: ultrawide layout, evening color temperature and Windows-style keys.
-- Windows float by default (apply.sh). A workspace switched to tiling never has more
-- than two columns: the main window takes the left
-- half and the rest stack on the right; a lone window stays centered at 16:9
-- rather than stretched across 3440px.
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
  layout = {
    single_window_aspect_ratio = { 16, 9 },
  },
})

-- Click to focus, so overlapping windows stay put under the pointer.
hl.config({ input = { follow_mouse = 2 } })

-- Chromium's tab strip has no window buttons, so it takes a title bar too.
if hl.plugin and hl.plugin.hyprbars then
  hl.window_rule({ match = { class = o.chromium_browsers }, ["hyprbars:no_bar"] = false })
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

local function maximize_toggle()
  hl.dispatch(hl.dsp.window.fullscreen({ mode = "maximized" }))
end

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

-- Win+Down steps down like Windows: maximized -> normal -> minimized.
local function step_down()
  local window = hl.get_active_window()
  if not window then return end
  if window.fullscreen and window.fullscreen ~= 0 then
    hl.dispatch(hl.dsp.window.fullscreen({ mode = "maximized" }))
  else
    hl.exec_cmd("omarchy-hyprland-window-minimize")
  end
end

-- Win+Left/Right: a floating window takes that half of the screen, a tiled one swaps.
local GAP, TITLEBAR = 10, 30
local function fill_half(window, side)
  local monitor = window.monitor
  local reserved = monitor.reserved or {}
  local left = monitor.x + (reserved.left or 0)
  local top = monitor.y + (reserved.top or 0)
  local width = math.floor(monitor.width / monitor.scale) - (reserved.left or 0) - (reserved.right or 0)
  local height = math.floor(monitor.height / monitor.scale) - (reserved.top or 0) - (reserved.bottom or 0)
  local half = math.floor((width - GAP * 3) / 2)
  local target = "address:" .. window.address
  hl.dispatch(hl.dsp.window.resize({ x = half, y = height - GAP * 2 - TITLEBAR, relative = false, window = target }))
  hl.dispatch(hl.dsp.window.move({
    x = left + GAP + (side == "r" and half + GAP or 0),
    y = top + GAP + TITLEBAR,
    relative = false,
    window = target,
  }))
end

local function snap(side)
  return function()
    local window = hl.get_active_window()
    if not window then return end
    if not window.floating then
      hl.dispatch(hl.dsp.window.swap({ direction = side }))
      return
    end
    if window.fullscreen and window.fullscreen ~= 0 then maximize_toggle() end
    fill_half(window, side)
  end
end

-- Dragging a window against the left or right edge fills that half; the top edge
-- maximizes. Title bars keep the button release to themselves, so a drag shows only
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
    maximize_toggle()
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
o.rebind("SUPER + UP", "Maximize / restore window", maximize_toggle)
o.rebind("SUPER + DOWN", "Restore, then minimize window", step_down)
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

-- T3 Code is the coding agent.
o.rebind("SUPER + SHIFT + CTRL + A", "T3 Code", "omarchy-launch-or-focus com.t3tools.T3Code 'uwsm-app -- t3code.desktop'")
