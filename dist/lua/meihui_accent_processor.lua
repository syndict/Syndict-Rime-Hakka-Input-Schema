-- 收設置頁答案鍵送來的快捷鍵，存腔調設定。由 gen.py 生成。
local state = require("meihui_accent_state")

local function init(env)
  env.keys = {}
  for _, c in ipairs(state.CHORDS) do
    env.keys[#env.keys + 1] = {KeyEvent(c[1]), c[2], c[3]}
  end
  state.load()
end

local function func(key, env)
  if key:release() then return 2 end
  for _, c in ipairs(env.keys) do
    if key:eq(c[1]) then
      state.set(c[2], c[3])
      env.engine.context:clear()
      return 1
    end
  end
  return 2
end

return {init = init, func = func}
