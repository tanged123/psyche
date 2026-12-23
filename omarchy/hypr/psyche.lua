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

-- Alt+Tab walks windows in most-recently-used order across all workspaces, like
-- Windows. The order is frozen while Alt is held; releasing Alt, or a two-second
-- pause, ends the walk.
local walk, position, last_step = nil, 1, 0

local function alt_tab(step)
  return function()
    if not walk or os.time() - last_step >= 2 then
      walk, position = {}, 1
      for _, window in ipairs(by_recent_use(hl.get_windows())) do
        local workspace = window.workspace
        if window.mapped and workspace and workspace.id > 0 then
          table.insert(walk, window.address)
        end
      end
    end
    last_step = os.time()
    if #walk < 1 then return end
    position = (position - 1 + step) % #walk + 1
    local target = "address:" .. walk[position]
    hl.dispatch(hl.dsp.focus({ window = target }))
    hl.dispatch(hl.dsp.window.bring_to_top())
  end
end

o.rebind("ALT + TAB", "Switch window (most recent first)", alt_tab(1))
o.rebind("ALT + SHIFT + TAB", "Switch window backwards", alt_tab(-1))
for _, key in ipairs({ "Alt_L", "Alt_R" }) do
  hl.bind("ALT + " .. key, function() walk = nil end, { release = true, ignore_mods = true, non_consuming = true, transparent = true })
end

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
local function snap(side)
  return function()
    local window = hl.get_active_window()
    if not window then return end
    if not window.floating then
      hl.dispatch(hl.dsp.window.swap({ direction = side }))
      return
    end
    if window.fullscreen and window.fullscreen ~= 0 then maximize_toggle() end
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
end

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
