-- 收設置頁、客／普／英鍵送來的快捷鍵：存設定、切方案。由 gen.py 生成。
-- 要排在 ascii_composer 前面：英文狀態下也得收到“切回客家話”。
local state = require("meihui_accent_state")

local function init(env)
  env.keys = {}
  for _, c in ipairs(state.CHORDS) do
    env.keys[#env.keys + 1] = {KeyEvent(c[1]), c[2], c[3]}
  end
  state.load()
end

-- 切到某方案並回到中文狀態；Trime 收到方案變更會換成同名鍵盤
local function go(env, id)
  local engine = env.engine
  engine.context:clear()
  if engine.schema.schema_id ~= id then
    engine:apply_schema(Schema(id))
  end
  engine.context:set_option("ascii_mode", false)
end

local function func(key, env)
  if key:release() then return 2 end
  for _, c in ipairs(env.keys) do
    if key:eq(c[1]) then
      if c[2] == "mode" then
        go(env, c[3] == "putong" and state.PUTONG or state.HAKKA[state.get().k] or state.HAKKA[0])
      else
        state.set(c[2], c[3])
        env.engine.context:clear()
        if c[2] == "k" then go(env, state.HAKKA[c[3]]) end
      end
      return 1
    end
  end
  return 2
end

return {init = init, func = func}
