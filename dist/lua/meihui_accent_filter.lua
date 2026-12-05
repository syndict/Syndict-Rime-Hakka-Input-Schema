-- 按腔調設定篩候選、改注音。詞庫碼是梅惠音（豪韻記作 ao）。由 gen.py 生成。
local state = require("meihui_accent_state")
local transform, display = state.transform, state.display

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
  local r = o.r == 1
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
