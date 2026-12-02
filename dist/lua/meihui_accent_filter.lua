-- 按腔調設定篩候選、改注音。詞庫碼是梅惠音（豪韻記作 ao）。由 gen.py 生成。
local state = require("meihui_accent_state")

-- 梅惠音 → 本腔讀音
local function transform(syl, o)
  local x = syl
  local chao = x:match("^[zcs]hau$") ~= nil   -- 朝超燒（先記下，s 題會把 zh 併成 z）
  if o.s == 1 then
    x = x:gsub("^([zcs])hi$", "%1i"):gsub("^([zcs])h", "%1")
  elseif o.s == 2 then
    x = x:gsub("^([zcs])hi$", "%1ii"):gsub("^([zcs])h", "%1")
  end
  x = x:gsub("ao$", o.a == 1 and "o" or "au")
  if o.m == 1 then
    x = x:gsub("am$", "ang"):gsub("ab$", "ag"):gsub("([ie])m$", "%1n"):gsub("([ie])b$", "%1d")
  end
  if o.n == 1 then
    x = x:gsub("ien$", "ian"):gsub("ied$", "iad")
  end
  if o.i == 1 then x = x:gsub("ii$", "u") end
  if o.u == 1 then x = x:gsub("^([bpmfv])ui$", "%1i") end
  if o.e == 1 and x:sub(-2) == "eu" and x:sub(-3, -3) ~= "i" then x = x:sub(1, -3) .. "ei" end
  if chao and o.c > 0 then x = x:sub(1, -3) .. (o.c == 1 and "eu" or "ei") end
  if x == "giai" then
    if o.j == 1 then x = "gai" elseif o.j == 2 then x = "ge" end
  end
  return x
end

-- 本腔讀音可以怎麼打
local function spellings(x, o, r)
  local list = {x}
  if r and x:sub(1, 1) == "i" then
    if x:match("^i[aeo]") then list[#list + 1] = "r" .. x:sub(2) end
    list[#list + 1] = "r" .. x
  end
  local n = #list
  for k = 1, n do
    local y = list[k]
    if y == "ng" then list[#list + 1] = "n" end
    if y:match("^[zcs]ii$") then list[#list + 1] = y:sub(1, 1) end
    if o.e == 0 and y:sub(-2) == "eu" and y:sub(-3, -3) ~= "i" then list[#list + 1] = y:sub(1, -3) .. "ieu" end
  end
  return list
end

local function display(x, r)
  if r and x:sub(1, 1) == "i" then
    if x:match("^i[aeo]") then return "r" .. x:sub(2) end
    return "r" .. x
  end
  return x
end

local function match(s, pos, alts, idx)
  if idx > #alts then return pos > #s end
  for _, v in ipairs(alts[idx]) do
    if s:sub(pos, pos + #v - 1) == v and match(s, pos + #v, alts, idx + 1) then return true end
  end
  return false
end

local function init(env)
  state.load()
end

local function func(input, env)
  local o = state.get()
  local r = env.engine.schema.schema_id:sub(-2) == "_r"
  local text = env.engine.context.input
  for cand in input:iter() do
    local code = cand.comment
    if code == nil or not code:match("^[a-z]+[a-z ]*$") then
      yield(cand)
    else
      local seg = text:sub(cand.start + 1, cand._end):gsub("[' ]", "")
      local alts, shown = {}, {}
      for syl in code:gmatch("%S+") do
        local x = transform(syl, o)
        alts[#alts + 1] = spellings(x, o, r)
        shown[#shown + 1] = display(x, r)
      end
      if match(seg, 1, alts, 1) then
        yield(ShadowCandidate(cand, cand.type, cand.text, table.concat(shown, " ")))
      end
    end
  end
end

return {init = init, func = func}
