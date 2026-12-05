"""仿 Gboard 的頂欄、符號頁、emoji 頁（2026-12-05 用戶定，參照 ~/syndict-archive/打字法/1.jpg–3.jpg）。

build_theme.py 用這裏的函數整段替換底本主題的 tool_bar、liquid_keyboard 和 bqfh1–3 符號頁。
純文字生成，不經 YAML 庫（顏色 0x… 變十進制會閃退，見 repack.sh）。
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ── 頂欄 ────────────────────────────────────────────────────────────
# 欄高＝style.candidate_view_height＋comment_height（Trime 3.3.13 InputBarDelegate）。
# 圖 1 的 Gboard 頂欄約為一排鍵行距的 0.89；本鍵盤行距約 61dp → 54dp。
# 候選塊高度仍是 candidate_view_height 28，只把 comment_height 從 14 加到 26
# （comment_position: right 時 comment_height 不參與候選條目佈局，只抬高整欄）。
BAR_HEIGHT = 54
COMMENT_HEIGHT = BAR_HEIGHT - 28
# 左端主按鈕、右端按鈕定寬；中間各鈕寬寫 -1（MATCH_PARENT），
# Flexbox 不換行時按 flex_shrink 1 平均收縮，等於平分中間的寬度。
# 411dp 寬時中間每格約 (411-2×68)/4≈69dp，與兩端 68dp 相近，圖標看起來等距。
EDGE_WIDTH = 68


def tool_bar():
    h = BAR_HEIGHT
    return f"""# 候選欄工具條（無編碼時顯示；2026-12-05 用戶定，仿 Gboard 圖 1）：
# 由左到右＝設置、emoji、光標左右移動（兩格寬的一組，按住連續移動）、剪貼板、收起鍵盤，均勻鋪滿。
# Trime 3.3.13：primary_button 固定在最左；buttons 第 1 個固定在最右，其餘從右向左排。
# 原本的簡繁、全半角、編輯鍵盤按鈕都撤掉。⚙ 點開設置頁（腔調、客家話鍵盤、App 設置），長按直接開 App 設置。
tool_bar:
  button_spacing: 0 # 間距為 0，靠各鈕平分寬度做出等距
  button_font: iconfont.ttf
  back_style: "ic@arrow-left"
  primary_button:
    size: [{EDGE_WIDTH}, {h}]
    background: &bar_bg
      type: circle
      normal: 0x00
      highlight: hilited_candidate_button_color
      vertical_inset: 7
      horizontal_inset: 7
    foreground:
      style: "ic@cog_outline"
      normal: candidate_text_color
      padding: 15
    action: Keyboard_settings # 點＝設置頁 meihui_settings（12-05 用戶定：⚙ 是整個輸入法的設置選單，腔調只是其中一項）
    long_press_action: Settings # 長按＝輸入法 App 設置
  hide_button: &hide_button
    size: [{EDGE_WIDTH}, {h}]
    background: *bar_bg
    foreground:
      style: "ic@keyboard_close"
      normal: candidate_text_color
      padding: 15
    action: Hide
  emoji_button: &emoji_button
    size: [-1, {h}]
    background: *bar_bg
    foreground:
      style: "ic@emoticon_outline"
      normal: candidate_text_color
      padding: 15
    action: liquid_keyboard_emoji
  clipboard_button: &clipboard_button
    size: [-1, {h}]
    background: *bar_bg
    foreground:
      style: "ic@clipboard_text_outline"
      normal: candidate_text_color
      padding: 15
    action: liquid_keyboard_clipboard # option 必須用英文值 clipboard
  # 光標模塊：兩個相鄰的圓角塊，合起來是一個兩格寬的鍵；Left／Right 是 repeatable，按住連續移動
  cursor_left_button: &cursor_left_button
    size: [-1, {h}]
    background: &cursor_bg
      type: rectangle
      corner_radius: 20
      normal: bgn
      highlight: hilited_off_key_back_color
      vertical_inset: 9
      horizontal_inset: 1
    foreground:
      style: "ic@menu_left"
      normal: candidate_text_color
      padding: 13
    action: Left
  cursor_right_button: &cursor_right_button
    size: [-1, {h}]
    background: *cursor_bg
    foreground:
      style: "ic@menu_right"
      normal: candidate_text_color
      padding: 13
    action: Right
  # 從右向左：收起（最右）、剪貼、→、←、emoji
  buttons: [ *hide_button, *clipboard_button, *cursor_right_button, *cursor_left_button, *emoji_button ]

"""


# ── emoji 頁 ────────────────────────────────────────────────────────
# 只要 emoji 和顏文字（12-05 用戶定，不要 GIF、貼圖）。emoji 取 Unicode emoji-test 14.0 全部
# fully-qualified 項（含 ZWJ 組合、國旗），去掉膚色變體和 Component 組；14.0 是 Android 13 起
# 系統字體完整支持的版本，再新的在舊手機上會顯示成方框。
EMOJI_GROUPS = [  # (emoji-test 組名, 頁籤 ID, 頁籤上顯示的字)
    ("Smileys & Emotion", "e_smileys", "😀"),
    ("People & Body", "e_people", "👋"),
    ("Animals & Nature", "e_animals", "🐻"),
    ("Food & Drink", "e_food", "🍔"),
    ("Travel & Places", "e_travel", "🚗"),
    ("Activities", "e_activities", "⚽"),
    ("Objects", "e_objects", "💡"),
    ("Symbols", "e_symbols", "🔣"),
    ("Flags", "e_flags", "🏳️"),
]
FIRST_EMOJI_TAB = EMOJI_GROUPS[0][2]  # 頂欄 emoji 鈕、底欄 😊 鈕打開這一頁（命令按頁籤名找）
KAOMOJI_TAB = ":-)"
SKIN_TONES = {0x1F3FB, 0x1F3FC, 0x1F3FD, 0x1F3FE, 0x1F3FF}


def load_emoji():
    groups, cur = {}, None
    for line in (HERE / "emoji-test-14.0.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("# group:"):
            cur = line.split(":", 1)[1].strip()
            groups.setdefault(cur, [])
            continue
        if not line or line.startswith("#") or "; fully-qualified" not in line:
            continue
        cps = [int(x, 16) for x in line.split(";")[0].split()]
        if SKIN_TONES & set(cps):
            continue
        groups[cur].append("".join(map(chr, cps)))
    return groups


def liquid_keyboard(yanwenzi_keys_line):
    groups = load_emoji()
    tabs = []
    for group, tab_id, label in EMOJI_GROUPS:
        items = groups[group]
        assert items, group
        keys = ", ".join(json.dumps(e, ensure_ascii=False) for e in items)
        tabs.append(f"  {tab_id}:\n    type: SINGLE\n    name: {json.dumps(label, ensure_ascii=False)}\n    keys: [{keys}]\n")
    ids = ["history"] + [t for _, t, _ in EMOJI_GROUPS] + ["yanwenzi"]
    return f"""liquid_keyboard:
  # emoji／顏文字面板（2026-12-05 用戶定，仿 Gboard 圖 3，只要 emoji 和顏文字）。
  # 頁籤在候選欄：🕘 最近用過、9 類 emoji、:-) 顏文字；底欄：返回、😊、:-)、⌫。
  author: "薪典"
  single_width: 44    #每個 emoji 格寬（411dp 寬一排 8 個）
  key_height: 44
  key_height_land: 40
  margin_x: 3
  fixed_key_bar:
    position: bottom
    keys:
      - liquid_keyboard_exit
      - lk_emoji
      - lk_kaomoji
      - BackSpace
  keyboards: [{", ".join(ids)}]
  history:
    name: "🕘"
    type: HISTORY
{"".join(tabs)}  yanwenzi:
    type: SINGLE
    name: {json.dumps(KAOMOJI_TAB)}
{yanwenzi_keys_line}

"""


# ── 符號頁（?123 九宮格裏的“符”）───────────────────────────────────
# 舊 bqfh1 一頁 50 個鍵太滿（12-05 用戶反映）。改成仿 Gboard 圖 1：每頁三排、每排最多 10 個，
# 第三排兩端是翻頁和 ⌫；底排 返回 ＿ 123 空格 ＿ 回車。三頁＝中文標點、英文（半形）、其他。
# 半形頁 ascii_mode: 1，否則 , . ? 等經 Rime 會被換成全形。
FH_PAGES = [
    {"id": "bqfh1", "name": "中文標點", "ascii": 0,
     "rows": [["、", "？", "！", "：", "；", "……", "——", "～", "·", "％"],
              ["“", "”", "‘", "’", "（", "）", "《", "》", "「", "」"],
              ["『", "』", "【", "】", "〈", "〉", "￥"]],
     "bottom": ("，", "。")},
    {"id": "bqfh2", "name": "英文標點", "ascii": 1,
     "rows": [["?", "!", ":", ";", "'", '"', "-", "_", "/", "\\"],
              ["(", ")", "[", "]", "{", "}", "@", "#", "&", "*"],
              ["+", "=", "%", "$", "^", "|", "~"]],
     "bottom": (",", ".")},
    {"id": "bqfh3", "name": "其他符號", "ascii": 0,
     "rows": [["`", "•", "√", "π", "÷", "×", "±", "§", "¶", "‰"],
              ["£", "¢", "€", "¥", "°", "℃", "≈", "≠", "≤", "≥"],
              ["©", "®", "™", "✓", "✗", "№", "※"]],
     "bottom": ("<", ">")},
]
FN = "key_back_color: bgn, key_text_color: tgn, hilited_key_back_color: gnb, hilited_key_text_color: tgn"


def yq(s):
    return json.dumps(s, ensure_ascii=False)


def symbol_pages():
    out = []
    n = len(FH_PAGES)
    for i, page in enumerate(FH_PAGES):
        r1, r2, r3 = page["rows"]
        assert len(r1) == len(r2) == 10 and len(r3) == 7
        left, right = page["bottom"]
        keys = [f"      - {{click: {yq(c)}}}" for c in r1 + r2]
        keys.append(f"      - {{label: {yq(f'{i + 1}/{n}')}, click: Fh_from{i + 1}, width: 15, key_text_size: \"16\", {FN}}}")
        keys += [f"      - {{click: {yq(c)}}}" for c in r3]
        keys.append(f"      - {{click: BackSpace, width: 15, {FN}}}")
        keys += [
            f"      - {{click: Keyboard_default, width: 15, key_text_size: \"16\", key_back_color: num, key_text_color: ntb, round_corner: 50, hilited_key_back_color: gnb, hilited_key_text_color: tgn}}",
            f"      - {{click: {yq(left)}, {FN}}}",
            f"      - {{label: \"123\", click: Keyboard_number, key_text_size: \"16\"}}",
            "      - {click: space1, width: 40}",
            f"      - {{click: {yq(right)}, {FN}}}",
            "      - {click: Return, width: 15, key_back_color: benter, key_text_color: tenter, round_corner: 50, hilited_key_back_color: benter, hilited_key_text_color: tenter}",
        ]
        out.append(f"  {page['id']}:\n    name: {page['name']}\n    ascii_mode: {page['ascii']}\n"
                   f"    label_transform: none\n    width: 10\n    height: 50\n    keys:\n" + "\n".join(keys) + "\n")
    return "#符號頁：仿 Gboard，三頁輪換（gboard_parts.py 生成）\n" + "\n".join(out) + "\n"


# ── 預設鍵（整行替換底本同名鍵，或新加）────────────────────────────
def preset_keys():
    return {
        "liquid_keyboard_emoji": f'{{ label: 🙂, send: function, command: liquid_keyboard, option: {yq(FIRST_EMOJI_TAB)} }}',
        "liquid_keyboard_switch": f'{{ label: 更多, send: function, command: liquid_keyboard, option: {yq(FIRST_EMOJI_TAB)} }}',
        "liquid_keyboard_tabs": f'{{ label: 更多, send: function, command: liquid_keyboard, option: {yq(FIRST_EMOJI_TAB)} }}',
        "lk_emoji": f'{{ label: "😊", send: function, command: liquid_keyboard, option: {yq(FIRST_EMOJI_TAB)} }}',
        "lk_kaomoji": f'{{ label: ":-)", send: function, command: liquid_keyboard, option: {yq(KAOMOJI_TAB)} }}',
        # 翻頁鍵：英文（ascii）狀態下 Trime 不用鍵上的 label，改顯示動作的 label（Key.getLabel），
        # 所以每頁用自己的動作，動作 label＝本頁頁碼。Keyboard_bqfh1 另有 26 鍵等在用，別改它。
        **{f"Fh_from{i + 1}": f'{{label: "{i + 1}/{len(FH_PAGES)}", functional: false, send: Eisu_toggle, '
                               f'select: {FH_PAGES[(i + 1) % len(FH_PAGES)]["id"]}}}' for i in range(len(FH_PAGES))},
    }
