"""把仿 Gboard 主題拼成 Trime 默認主題 trime.yaml（純文字拼接，不經 YAML 庫，顏色 0x… 保持原樣）。

底本：SoknyArtemis/Trime_Theme_like_Gboard_Colemak（MIT，2026-10 版，Gboard 亮色／深色配色）。
它的 default 鍵盤是 Colemak，換回上游 RzdPai/Trime_Theme 的 QWERTY default。
輸出：../apk-assets/assets/shared/trime.yaml
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
fork = (HERE / "like_gboard_colemak.trime.yaml").read_text(encoding="utf-8").splitlines(keepends=True)
up = (HERE / "upstream_rzdpai.trime.yaml").read_text(encoding="utf-8").splitlines(keepends=True)


def block(lines, start, end):
    k = next(n for n, l in enumerate(lines) if l.rstrip() == "preset_keyboards:")
    i = next(n for n in range(k, len(lines)) if lines[n].rstrip() == start)
    j = next(n for n in range(i + 1, len(lines)) if lines[n].rstrip() == end)
    return i, j


fi, fj = block(fork, "  default:", "  number:")
ui, uj = block(up, "  default:", "  number:")
qwerty = [l.replace("key_text_color: tb3", "key_text_color: tbs") for l in up[ui:uj]]  # 上游筆誤
assert any("click: q," in l for l in qwerty) and any("click: p," in l for l in qwerty)
out = fork[:fi] + qwerty + ["\n"] + fork[fj:]
text = "".join(out)
text = text.replace('name: "Gboard Like (Colemak)"', 'name: "客文輸入法·仿 Gboard"', 1)

# 默認配色換成淡化版薪典配色：黑白灰、無藍色，取 docs/ui-design-system.md 的色票再調淡。
# 只換調色板錨點的值，保留 0xffRRGGBB 寫法（顏色變十進制會閃退，見 repack.sh）。
# 淺色用 12–21 號錨點，深色用 1–11 號；17 號回車兩套共用。
SYNDICT = {
    # 淺色
    12: "F3F3F3",  # 鍵盤底（--gpt-bg-muted）
    13: "2A2A2A",  # 鍵字、候選字（#0d0d0d 調淡）
    14: "FFFFFF",  # 字母鍵（--gpt-bg-surface）
    16: "5D5D5D",  # 按下時鍵字（--gpt-text-secondary）
    17: "4A4A4A",  # 回車鍵、編碼字（站上導出鍵深灰，主按鈕 #0d0d0d 的淡化）
    20: "E4E4E4",  # 功能鍵、候選高亮
    21: "D1D1D1",  # 功能鍵按下（站上禁用底色）
    # 深色
    1: "E6E6E6",   # 鍵字
    2: "2E2E2E",   # 字母鍵、按鍵提示氣泡
    3: "1B1B1B",   # 鍵盤底
    4: "3A3A3A",   # 功能鍵
    6: "D1D1D1",   # 編碼字（原為青色）
    9: "5D5D5D",   # 按下時鍵字
    10: "333333",  # 候選高亮
    11: "6A6A6A",  # 功能鍵按下
}
# 回車鍵：全部換 Material 圖標（仿 Gboard：默認 ↵ 圖標，發送、搜索、前往、完成各自的圖標）。
ENTER_ICONS = {"go": "arrow_right", "done": "check", "next": "arrow_right", "pre": "arrow_left",
               "search": "magnify", "send": "send_outline", "default": "keyboard_return"}
for k, icon in ENTER_ICONS.items():
    text, hit = re.subn(rf"(\n    {k}:\s+)\S+", rf"\g<1>ic@{icon}", text, count=1)
    assert hit == 1, f"找不到 enter_labels 的 {k}"

# 仿 Gboard 的頂欄、emoji 頁、符號頁（見 gboard_parts.py）：整段替換底本。
import gboard_parts as gp


def swap(text, start, end, new):
    assert text.count(start) == 1, start
    i = text.index(start)
    j = text.index(end, i + len(start))
    return text[:i] + new + text[j:]


yw = re.search(r"\n  yanwenzi:\n(?:    .*\n)*?(    keys: \[.*\])\n", text)
assert yw, "找不到底本顏文字列表"
text = swap(text, "# 候選欄工具條", "\nliquid_keyboard:\n", gp.tool_bar())
text = swap(text, "\nliquid_keyboard:\n", "\n#鍵盤佈局\n", "\n" + gp.liquid_keyboard(yw.group(1)))
text = swap(text, "  bqfh1:\n", "  kao_happy:\n", gp.symbol_pages())
text, hit = re.subn(r"(\n  comment_height: )\d+", rf"\g<1>{gp.COMMENT_HEIGHT}", text, count=1)
assert hit == 1
# 長按彈出面板的鍵寬（底本沒設＝0，面板會看不見）；8 個一排在 360dp 手機也放得下
text, hit = re.subn(r"(\n  popup_key_height: 40 [^\n]*)",
                    r"\1\n  popup_width: 42 #長按彈出面板每格寬（dp）"
                    r"\n  popup_bottom_margin: 56 #長按面板、按鍵預覽氣泡整體抬到鍵上方（底本 0 會蓋住按着的鍵）", text, count=1)
assert hit == 1
# 預覽氣泡和長按面板共用字號；40 在 42dp 寬的格裏太大，兩端的字會被裁掉
text, hit = re.subn(r"(\n  popup_text_size: )40", r"\g<1>26", text, count=1)
assert hit == 1
for k, v in gp.preset_keys().items():
    text, hit = re.subn(rf"\n  {re.escape(k)}: [^\n]*", lambda m: f"\n  {k}: {v}", text, count=1)
    if not hit:
        text = text.replace("\npreset_keys:\n", f"\npreset_keys:\n  {k}: {v}\n", 1)
# 數字九宮格底排“返回”“符”：底排文字鍵一律 16（不寫字號，返回吃長標籤 22、符吃鍵字 24）
NUM_BACK = "      - {click: Keyboard_default, key_back_color: num, key_text_color: ntb, round_corner: *round3, hilited_key_back_color: gnb"
i = text.index("\n  number:\n")
j = text.index(NUM_BACK, i)
assert j < text.index("\n  numberb:\n")
text = text[:j] + NUM_BACK.replace("{click: Keyboard_default,", '{click: Keyboard_default, key_text_size: "16",') + text[j + len(NUM_BACK):]
NUM_SYM = "      - {click: Keyboard_bqrw, width: 12,"
j = text.index(NUM_SYM, i)
assert j < text.index("\n  numberb:\n")
text = text[:j] + NUM_SYM.replace("width: 12,", 'width: 12, key_text_size: "16",') + text[j + len(NUM_SYM):]
for n, rgb in SYNDICT.items():
    text, hit = re.subn(rf"(&color{n} )0x[0-9A-Fa-f]{{8}}", rf"\g<1>0xff{rgb}", text, count=1)
    assert hit == 1, f"找不到調色板 color{n}"
head = ("# 客文輸入法默認主題：仿 Gboard。由 rime-android/theme/build_theme.py 生成，別手改。\n"
        "# 底本 SoknyArtemis/Trime_Theme_like_Gboard_Colemak 與 RzdPai/Trime_Theme（MIT，見 LICENSE-gboard-theme.txt）。\n")
dest = HERE.parent / "apk-assets" / "assets" / "shared" / "trime.yaml"
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(head + text, encoding="utf-8")
print("寫出", dest, len(text.splitlines()), "行")
