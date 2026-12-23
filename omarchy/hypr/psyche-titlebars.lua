-- Loaded before Omarchy adds its title bar buttons. The tile button is dropped: it
-- takes the title bar away, and with it every button that could bring it back.
-- Maximize switches between the full work area and the window's smaller size.
PSYCHE_TOGGLE_FILL = [[hyprctl eval 'psyche_toggle_fill("%WINDOW%")']]

local bars = hl.plugin and hl.plugin.hyprbars
if bars then
  local add_button = bars.add_button
  bars.add_button = function(button)
    if button.shape == "tile" then return end
    if button.shape == "maximize" then button.action = PSYCHE_TOGGLE_FILL end
    return add_button(button)
  end
end
