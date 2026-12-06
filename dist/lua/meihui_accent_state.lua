-- 梅惠客拼設定（腔調、r、鍵盤）：存使用者目錄 meihui_accent.txt；梅惠音→本腔讀音的換算也在這裏。由 gen.py 生成。
local M = {}
local KEYS = {"s", "a", "m", "n", "y", "i", "u", "e", "c", "j", "r", "k"}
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
  {"Control+Alt+F9", "j", 2},
  {"Control+Alt+F10", "r", 0},
  {"Control+Alt+F11", "r", 1},
  {"Control+Alt+F12", "k", 0},
  {"Shift+Alt+F1", "k", 1},
  {"Shift+Alt+F2", "mode", "hakka"},
  {"Shift+Alt+F3", "mode", "putong"},
  {"Shift+Alt+F4", "y", 0},
  {"Shift+Alt+F5", "y", 1}
}
M.HAKKA = {[0] = "meihui_hakka", [1] = "meihui_hakka_k"}
M.PUTONG = "meihui_putong"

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

-- 梅惠音（詞庫碼，豪韻記作 ao）→ 本腔讀音
function M.transform(syl, o)
  local x = syl
  local chao = x:match("^[zcs]hau$") ~= nil   -- 朝超燒（先記下，s 題會把 zh 併成 z）
  local zhen = x:match("^[zcs]he[nd]$") ~= nil -- 戰纏善：不分 sh／s 或選 ian 的腔讀 an ad
  if o.s == 1 then
    x = x:gsub("^([zcs])hi$", "%1i"):gsub("^([zcs])h", "%1")
  elseif o.s == 2 then
    x = x:gsub("^([zcs])hi$", "%1ii"):gsub("^([zcs])h", "%1")
  end
  x = x:gsub("ao$", o.a == 1 and "o" or "au")
  if o.m == 1 then
    x = x:gsub("am$", "ang"):gsub("ab$", "ag"):gsub("([ie])m$", "%1n"):gsub("([ie])b$", "%1d")
  end
  -- 肩年煙（n）：牙喉音 g k ng h 和零聲母後的 ien ied 變 ian iad；唇音、舌尖音、齒音後不變
  -- 冤圓緣（y）：肩讀 ien 的腔，零聲母的可以單獨讀 ian iad
  if o.n == 1 or o.y == 1 then
    local ini = x:match("^(%a-)ie[nd]$")
    if ini and (ini == "" or o.n == 1 and (ini == "ng" or ini:match("^[gkh]$"))) then
      x = x:sub(1, -3) .. "a" .. x:sub(-1)
    end
  end
  if zhen and (o.s > 0 or o.n == 1) then x = x:sub(1, -3) .. "a" .. x:sub(-1) end
  if o.i == 1 then x = x:gsub("ii$", "u") end
  if o.u == 1 then x = x:gsub("^([bpmfv])ui$", "%1i") end
  if o.e == 1 and x:sub(-2) == "eu" and x:sub(-3, -3) ~= "i" then x = x:sub(1, -3) .. "ei" end
  if chao and o.c > 0 then x = x:sub(1, -3) .. (o.c == 1 and "eu" or "ei") end
  if x == "giai" then
    if o.j == 1 then x = "gai" elseif o.j == 2 then x = "ge" end
  end
  return x
end

-- 一姨影讀 r 的腔調：注音顯示 r
function M.display(x, r)
  if r and x:sub(1, 1) == "i" then
    if x:match("^i[aeo]") then return "r" .. x:sub(2) end
    return "r" .. x
  end
  return x
end

return M
