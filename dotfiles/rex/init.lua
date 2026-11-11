-- Keep Codex and shell Ctrl shortcuts working across keyboard layouts.
rex.bind("ctrl+[KeyC]", "pane.send_key", { key = "ctrl+c" })
rex.bind("ctrl+[KeyD]", "pane.send_key", { key = "ctrl+d" })
rex.bind("ctrl+[KeyG]", "pane.send_key", { key = "ctrl+g" })
rex.bind("ctrl+[KeyL]", "pane.send_key", { key = "ctrl+l" })
rex.bind("ctrl+[KeyR]", "pane.send_key", { key = "ctrl+r" })
rex.bind("ctrl+[KeyT]", "pane.send_key", { key = "ctrl+t" })
rex.bind("ctrl+[KeyV]", "pane.send_key", { key = "ctrl+v" })
