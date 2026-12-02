-- 梅惠客拼腔調設定：存使用者目錄 meihui_accent.txt。由 gen.py 生成。
local M = {}
local KEYS = {"s", "a", "m", "n", "i", "u", "e", "c", "j"}
M.CHORDS = {
  {"Control+Shift+F1", "s", 0},
  {"Control+Shift+F2", "s", 1},
  {"Control+Shift+F3", "s", 2},
  {"Control+Shift+F4", "a", 0},
  {"Control+Shift+F5", "a", 1},
  {"Control+Shift+F6", "m", 0},
  {"Control+Shift+F7", "m", 1},
  {"Control+Shift+F8", "n", 0},
  {"Control+Shift+F9", "n", 1},
  {"Control+Shift+F10", "i", 0},
  {"Control+Shift+F11", "i", 1},
  {"Control+Shift+F12", "u", 0},
  {"Control+Alt+F1", "u", 1},
  {"Control+Alt+F2", "e", 0},
  {"Control+Alt+F3", "e", 1},
  {"Control+Alt+F4", "c", 0},
  {"Control+Alt+F5", "c", 1},
  {"Control+Alt+F6", "c", 2},
  {"Control+Alt+F7", "j", 0},
  {"Control+Alt+F8", "j", 1},
  {"Control+Alt+F9", "j", 2}
}

local function path()
  return rime_api.get_user_data_dir() .. "/meihui_accent.txt"
end

function M.load()
  local o = {}
  for _, k in ipairs(KEYS) do o[k] = 0 end
  local f = io.open(path(), "r")
  if f then
    for k, v in f:read("*a"):gmatch("(%a)=(%d)") do o[k] = tonumber(v) end
    f:close()
  end
  M.opts = o
  return o
end

function M.get()
  return M.opts or M.load()
end

function M.set(k, v)
  local o = M.get()
  o[k] = v
  local f = io.open(path(), "w")
  if f then
    for _, kk in ipairs(KEYS) do f:write(kk .. "=" .. o[kk] .. "\n") end
    f:close()
  end
end

return M
