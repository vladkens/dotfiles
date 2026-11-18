-- Keep Codex and shell Ctrl shortcuts working across keyboard layouts.
rex.bind("ctrl+[KeyC]", "pane.send_key", { key = "ctrl+c" })
rex.bind("ctrl+[KeyD]", "pane.send_key", { key = "ctrl+d" })
rex.bind("ctrl+[KeyG]", "pane.send_key", { key = "ctrl+g" })
rex.bind("ctrl+[KeyL]", "pane.send_key", { key = "ctrl+l" })
rex.bind("ctrl+[KeyR]", "pane.send_key", { key = "ctrl+r" })
rex.bind("ctrl+[KeyT]", "pane.send_key", { key = "ctrl+t" })
rex.bind("ctrl+[KeyV]", "pane.send_key", { key = "ctrl+v" })
rex.bind("cmd+alt+[KeyK]", "session.switch")

local function clearable_process()
  local terminal = "com.superlogical.terminal"
  local modes = rex.block.call(terminal, "modes", {})
  local process = rex.block.call(terminal, "process", {})

  if not modes or modes.screen ~= "primary" or not process or not process.foreground then
    return nil
  end

  local foreground = process.foreground
  if foreground.name == "codex" or foreground.name == "claude" then
    return nil
  end

  return foreground
end

rex.bind("cmd+[KeyK]", function()
  if clearable_process() then
    rex.block.call("com.superlogical.terminal", "write", { data = "\12" })
  end

  return true
end)

rex.bind("cmd+shift+[KeyK]", function()
  local process = clearable_process()

  if process and process.pid then
    rex.block.call("com.superlogical.terminal", "reset", {})
    if process.name == "ssh" or process.name == "colima" then
      rex.block.call("com.superlogical.terminal", "write", { data = "\12" })
    else
      rex.exec({ "kill", "-WINCH", tostring(process.pid) })
    end
  end

  return true
end)
