#!/usr/bin/env python3
"""產生梅惠客家話 Rime 方案：站上說法＋明月詞表自動注音。

編碼是通用客拼（不打聲調），任何 26 鍵鍵盤都能直接輸入。
自訂鍵盤只是一層按鍵：按 ng 鍵會依序送出 n、g，其餘按鍵各送一個字符。

輸入資料放在 data/。執行後產生 dist/、report/、keyboard.html、keymap.json。
不寫入使用者的 Rime 使用者目錄。
"""
from __future__ import annotations

import csv
import json
import itertools
import math
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "data"
DIST = HERE / "dist"
REPORT = HERE / "report"
SCHEMA_ID = "meihui_hakka"
VERSION = "2026.12.03"
LUNA_URL = "https://raw.githubusercontent.com/rime/rime-luna-pinyin/master/luna_pinyin.dict.yaml"
# 明月詞庫本身不帶字頻，明月拼音的詞頻來自 Rime 八股文 essay.txt（同為 LGPL-3.0，取自 Squirrel 內建）。
ESSAY_PATH = "essay.txt"


def load_char_freq():
    """八股文單字頻率 → 0–99 的對數分：單字候選按它排，生僻字（無頻率）一律 0、排在最後。"""
    freq = {}
    for line in (DATA / ESSAY_PATH).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and len(parts[0]) == 1 and parts[1].isdigit():
            freq[parts[0]] = int(parts[1])
    top = math.log1p(max(freq.values()))
    return {ch: round(99 * math.log1p(n) / top, 3) for ch, n in freq.items()}

INITIALS = ["v", "f", "t", "h", "sh", "s", "d", "n", "l", "zh", "z", "g", "ng", "b", "ch", "c", "k", "m", "p"]
# 韻母按鍵分組：y 排 i 介音、h 排單元音、b 排 u 介音、加排 a/o/e 加 i/u 尾。
I_MEDIALS = ["iau", "ia", "ie", "iu", "io", "ii"]
MONOPHTHONGS = ["a", "e", "i", "o", "u"]
U_MEDIALS = ["ui", "ua", "uo", "ue", "uai"]
DIPHTHONGS = ["au", "oi", "ai", "eu"]
BODIES = I_MEDIALS + MONOPHTHONGS + U_MEDIALS + DIPHTHONGS
TAILS = ["i", "u"]
COMBOS = sorted((b for b in BODIES if len(b) > 1 and b != "ii"), key=len, reverse=True)
FINALS = [
    "au", "iau", "eu", "ai", "iai", "uai", "a", "ia", "ua", "ii", "i", "e", "ie", "ue", "ui", "u", "iui", "iu",
    "oi", "o", "ioi", "io", "uo", "am", "iam", "im", "em", "an", "uan", "in", "en", "ien", "uen", "ang", "iang",
    "uang", "un", "iun", "on", "ion", "uon", "ung", "iung", "ong", "iong", "uong", "m", "ng", "ab", "iab", "ib",
    "eb", "ad", "uad", "id", "ed", "ied", "ued", "ag", "iag", "uag", "ud", "iud", "od", "iod", "ug", "iug", "og", "iog",
]
# 聲母按發音部位分直行（規律）；直行次序與行內次序依站上詞表加權
# 由中央往兩側排（常用近），由 design_keyboard 動態決定。
INITIAL_SERIES = [
    ["d", "t", "n", "l"],        # 舌尖音
    ["g", "k", "ng", "h"],       # 牙喉音
    ["b", "p", "m", "f"],        # 唇音
    ["z", "c", "s"],             # 齒音
    ["zh", "ch", "sh", "v"],     # 捲舌音與 v
]
RIGHT_COLS, RIGHT_ROWS = 6, 4
# 韻母專鍵共 25 個（右半 24＋左半空位 1）：單元音 a e i o u 必備，
# 其餘由貪心法按詞表加權總按鍵數選出；韻尾借左半同名聲母鍵，不佔韻母鍵位。
MANDATORY_FINALS = ["a", "e", "i", "o", "u"]
# 底排照 Gboard（主題用仿 Gboard 的 rime-android/theme）：
# ?123＝主題的九宮格數字鍵盤；🌐 選輸入法（放在，左邊，和 Gboard 不同）；
# ，長按出左側符號、。長按出右側符號和常用標點（彈出面板，仿 Gboard）；中英；空格長按＝腔調設置；。；回車。
# 數字、符號、emoji 鍵盤都用主題自帶的，“返回”（.default）回到與方案同名的本鍵盤。emoji 入口在頂欄。
FN_KEYS = [
    {"label": "?123", "action": "number"},
    {"label": "🌐", "action": "ime"},
    {"label": "，", "action": "comma"},
    {"label": "中英", "action": "mode"},
    {"label": "梅惠客家話", "action": "space"},
    {"label": "。", "action": "period"},
    {"label": "換行", "action": "enter"},
]
# 韻尾借左半同名聲母鍵。
CODAS = ["ng", "m", "n", "b", "d", "g"]
SEPARATOR = "'"
ALPHABET = "zyxwvutsrqponmlkjihgfedcba"
SYL_RE = re.compile(r"^(zh|ch|sh|ng|[bpmfvdtnlzcsgkh])?([aeiou]+?)(ng|m|n|b|d|g)?$")
PY_RE = re.compile(r"^[a-z]+[0-9]*(?:\s+[a-z]+[0-9]*)*$")
GRADE_WEIGHT = {"甲": 4.0, "乙": 3.0, "丙": 2.0, "": 1.0}


def toneless(syl: str):
    return re.sub(r"[0-9]+$", "", syl)


def tokens(syl: str):
    """把音節拆成聲母、韻母按鍵、韻尾，只用來檢查格式和統計常用度加權。"""
    m = re.fullmatch(r"([zcs])ii", syl)
    if m:
        return [("I", m.group(1)), ("V", "ii")]
    if syl in ("m", "ng"):
        return [("I", syl)]
    m = SYL_RE.match(syl)
    if not m:
        return None
    ini, vowels, coda = m.groups()
    out = [("I", ini)] if ini else []
    vs = re.findall("|".join(COMBOS) + "|[aeiou]", vowels)
    if "".join(vs) != vowels or len(vs) > 2 or (len(vs) == 2 and vs[1] not in TAILS):
        return None
    out += [("V", v) for v in vs]
    if coda:
        if len(vs) == 2:
            return None
        out.append(("C", coda))
    return out


# 輸入法只收漢字（含擴展區、相容區、〇）；私用區字在手機上多半顯示不出來，不收。
HAN_CHAR = re.compile(r"[〇㐀-䶿一-鿿豈-﫿\U00020000-\U000323af]")
# 句式模板：V／A 等佔位字母、省略號，不是能直接上屏的詞。
TEMPLATE_MARK = re.compile(r"[A-Za-z…⋯]|\.\.\.")


def clean_word(word: str):
    return re.sub(r"[*^>~|\s]", "", word).strip()


def is_han(ch: str):
    return bool(HAN_CHAR.fullmatch(ch))


def parse_pinyin(text: str):
    text = (text or "").strip().lower().replace("\u00a0", " ")
    if not text or not PY_RE.fullmatch(text):
        return None
    syls = text.split()
    return syls if all(valid_syllable(s) for s in syls) else None


def valid_syllable(syl: str):
    bare = toneless(syl)
    toks = tokens(bare)
    return bool(toks) and (bare in ("m", "ng") or any(k == "V" for k, _ in toks))


def grade_weight(grade: str):
    return GRADE_WEIGHT.get(grade, GRADE_WEIGHT[""])


# 明月本身的錯字詞，不收：天後宮→天后宮。
# 髮癬（頭癬）、臺風（臺上風度）是真詞，別加進來。
LUNA_BLOCK = {"天後宮"}


def load_inputs():
    luna_path = DATA / "luna_pinyin.dict.yaml"
    if not luna_path.exists():
        luna_path.write_bytes(urllib.request.urlopen(LUNA_URL).read())
    source_files = [
        "luna_pinyin.dict.yaml",
        "luna_pinyin_local.dict.yaml",
        "luna_pinyin_user.txt",
    ]
    luna_entries = {}
    source_counts = {}
    for name in source_files:
        path = DATA / name
        if not path.exists():
            continue
        started = not name.endswith(".yaml")
        count = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            if not started:
                started = line.strip() == "..."
                continue
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            try:
                weight = float(parts[2].rstrip("%")) if len(parts) > 2 and parts[2] else 0.0
            except ValueError:
                weight = 0.0
            if parts[0] in LUNA_BLOCK:
                continue
            luna_entries[parts[0]] = max(weight, luna_entries.get(parts[0], 0.0))
            count += 1
        source_counts[name] = count
    # 明月詞表檔設 use_preset_vocabulary: true，且沒設 max_phrase_length／min_phrase_weight：
    # Rime 會把八股文 essay.txt 的詞全部併進來，沒寫詞頻的詞也取 essay 的次數。
    # 明月的常用詞（記者、於是、制度…）大多只在這裏，不收就缺八成多。
    count = 0
    for line in (DATA / ESSAY_PATH).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) != 2 or not parts[0] or not parts[1].isdigit() or parts[0] in LUNA_BLOCK:
            continue
        luna_entries[parts[0]] = max(float(parts[1]), luna_entries.get(parts[0], 0.0))
        count += 1
    source_counts[ESSAY_PATH] = count
    with (DATA / "meihui_forms.tsv").open(encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t"))[1:]
    return luna_entries, rows, source_counts


def build_readings(rows):
    direct = Counter()
    char_scores = defaultdict(Counter)
    char_sources = defaultdict(lambda: defaultdict(set))
    initial_load = Counter()
    body_load = Counter()
    rejected = []

    def add_syllable_load(syl: str, weight: float):
        for kind, label in tokens(toneless(syl)):
            if kind in ("I", "C"):
                initial_load[label] += weight
            else:
                body_load[label] += weight

    for row in rows:
        if len(row) < 5:
            continue
        _, _, raw_word, raw_py, grade = row[:5]
        word = clean_word(raw_word)
        syls = parse_pinyin(raw_py)
        weight = grade_weight(grade)
        if not syls or not word or TEMPLATE_MARK.search(word) or not any(is_han(ch) for ch in word):
            rejected.append((raw_word, raw_py))
            continue
        code = " ".join(toneless(s) for s in syls)
        direct[(word, code)] = max(direct[(word, code)], weight)
        for syl in syls:
            add_syllable_load(syl, weight)
        if len(word) == len(syls):
            for ch, syl in zip(word, syls):
                if not is_han(ch):
                    continue
                char_scores[ch][syl] += weight
                char_sources[ch][syl].add("梅惠綜合詞表")

    # 梅惠字表正本＝站上字表重判表 mh_char_rejudge（全站只有這一張，翻譯也讀它）。
    # data/meihui_char_table.tsv 由 fetch_char_table.sh 導出，按取音優先序排；每個字的全部讀音都收，
    # 第一個讀音同網站翻譯的首選，用來給明月詞自動注音。
    first_readings = {}
    char_table = DATA / "meihui_char_table.tsv"
    with char_table.open(encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t"):
            if len(row) < 3 or row[0] == "id" or not row[1].strip() or not row[2].strip():
                continue
            chars = list(row[1].strip())
            first = row[2].strip().split("/")[0].strip()
            syls = first.split()
            pairs = zip(chars, syls) if len(chars) == len(syls) and len(syls) > 1 else ((ch, syls[0]) for ch in chars)
            for ch, raw_syl in pairs:
                if not is_han(ch):
                    continue
                parsed = parse_pinyin(raw_syl)
                if not parsed or len(parsed) != 1:
                    continue
                syl = parsed[0]
                char_scores[ch][syl] += 0.05
                char_sources[ch][syl].add("梅惠字表")
                if ch not in first_readings:
                    first_readings[ch] = syl

    defaults = {ch: min(v, key=lambda s: (-v[s], s)) for ch, v in char_scores.items()}
    for ch, syl in first_readings.items():
        defaults.setdefault(ch, syl)
    return direct, char_scores, char_sources, defaults, initial_load, body_load, rejected


def build_entries(luna_entries, direct, char_scores, defaults):
    direct_keys = set(direct)
    auto = Counter()
    auto_detail = {}
    poly_counts = Counter()

    def polyphonic(word: str):
        return [ch for ch in word if len(char_scores.get(ch, {})) > 1]

    for ch, syl in defaults.items():
        key = (ch, toneless(syl))
        if key not in direct_keys:
            auto[key] = 0
            auto_detail[key] = ("單字讀音推得", polyphonic(ch))
            poly_counts.update(set(polyphonic(ch)))

    # 字表和綜合詞表裏的其他讀音也都能打（多音字的又讀），排在該字首選讀音之後。
    for ch, syls in char_scores.items():
        for syl in syls:
            key = (ch, toneless(syl))
            if key not in direct_keys and key not in auto:
                auto[key] = 0
                auto_detail[key] = ("字表又讀", polyphonic(ch))

    for word, luna_weight in luna_entries.items():
        if not word or any(ch not in defaults for ch in word):
            continue
        code = " ".join(toneless(defaults[ch]) for ch in word)
        key = (word, code)
        if key in direct_keys:
            continue
        if key in auto:
            auto[key] = max(auto[key], luna_weight)
            continue
        auto[key] = luna_weight
        auto_detail[key] = ("明月詞表自動注音", polyphonic(word))
        poly_counts.update(set(polyphonic(word)))

    for ch, alias in {"美": "mui"}.items():
        default_key = (ch, toneless(defaults[ch]))
        alias_key = (ch, alias)
        auto[alias_key] = max(auto[alias_key], auto.get(default_key, direct.get(default_key, 0)))
        auto_detail[alias_key] = ("使用者指定別音", polyphonic(ch))

    return auto, auto_detail, poly_counts


def validate_syllables():
    bad = []
    syllables = set()
    for ini in [""] + INITIALS:
        for final in FINALS:
            if final in ("m", "ng") and ini:
                continue
            syl = ini + final
            if not valid_syllable(syl) or not re.fullmatch(r"[a-z]+", syl):
                bad.append(syl)
                continue
            syllables.add(syl)
    if bad:
        raise AssertionError(f"音節格式有誤：{bad[:10]}")
    return len(syllables)


def center_out(n: int):
    # 由中央往兩側的位置順序；同距離時左邊優先。
    return sorted(range(n), key=lambda c: (abs(c - (n - 1) / 2), c))


def split_syllable(bare: str):
    """回傳 (聲母, 韻母)；自成音節的 m、ng 韻母為空字串。"""
    if bare in ("m", "ng"):
        return bare, ""
    m = re.fullmatch(r"(zh|ch|sh|ng|[bpmfvdtnlzcsgkh])?(.*)", bare)
    return m.group(1) or "", m.group(2)


def key_token_counts(bare: str):
    """一個音節裏各個「按鍵字符」出現幾次；ng 視為一個鍵，不拆成 n+g。"""
    out = Counter()
    i = 0
    while i < len(bare):
        if bare.startswith("ng", i):
            out["ng"] += 1
            i += 2
        else:
            ch = bare[i]
            if ch in "mnbdg":
                out[ch] += 1
            i += 1
    return out


def load_weights(rows):
    """甲乙丙加權的按鍵出現次數：每個按鍵字串在音節任何位置出現都計入。"""
    ini_w, fin_w = Counter(), Counter()
    for row in rows:
        if len(row) < 4:
            continue
        syls = parse_pinyin(row[3])
        if not syls:
            continue
        weight = grade_weight(row[4])
        for syl in syls:
            bare = toneless(syl)
            ini, fin = split_syllable(bare)
            # b d g m n ng 這六個鍵：頭尾都算，ng 不拆。
            for key, count in key_token_counts(bare).items():
                ini_w[key] += count * weight
            if ini and ini not in CODAS:
                ini_w[ini] += weight
            source = fin or bare
            for final in FINALS:
                fin_w[final] += source.count(final) * weight
    return ini_w, fin_w


def final_event_weights(rows):
    """每個音節的韻母事件次數：u/i 不拆成單字計，純作統計按鍵數的分母。"""
    out = Counter()
    for row in rows:
        if len(row) < 4:
            continue
        syls = parse_pinyin(row[3])
        if not syls:
            continue
        for syl in syls:
            bare = toneless(syl)
            _, fin = split_syllable(bare)
            out[fin or bare] += 1
    return out


def taps(final: str, keys):
    """用韻母專鍵與借用的韻尾鍵拼出 final 的最少按鍵數。"""
    best = [99] * (len(final) + 1)
    best[0] = 0
    for i in range(len(final)):
        if best[i] == 99:
            continue
        for k in keys:
            if final.startswith(k, i):
                best[i + len(k)] = min(best[i + len(k)], best[i] + 1)
    return best[len(final)]


FIXED_ROWS = [
    (["sh", "s", "l", "n", "ng"], ["h", "m", "f", "v"]),
    (["zh", "z"], ["o", "i", "a", "u", "e", "'"]),
    (["⇧", "ch", "c", "t", "d", "g"], ["k", "b", "p", "⌫"]),
]


def design_keyboard(rows):
    """使用者指定的三排主鍵；鍵位固定，不按頻率重新排列。"""
    ini_w, fin_w = load_weights(rows)
    event_w = final_event_weights(rows)

    def key_cell(label):
        if label == SEPARATOR:
            return {"cls": "function", "label": SEPARATOR, "action": "separator"}
        if label in ROW_FN:
            return {"cls": "function", "label": label, "action": ROW_FN[label]}
        is_initial = label in INITIALS
        return {
            "cls": "initial" if is_initial else "body",
            "label": label,
            "out": label,
            "weight": round((ini_w if is_initial else fin_w)[label], 1),
        }

    rows_out = [
        {"left": [key_cell(label) for label in left],
         "right": [key_cell(label) for label in right]}
        for left, right in FIXED_ROWS
    ]
    rows_out.append({"left": [], "right": [dict(c) for c in FN_KEYS]})
    keymap = {
        "schema": SCHEMA_ID,
        "encoding": "通用客拼，不打聲調；每鍵送出 out 字串",
        "separator": SEPARATOR,
        "rows": rows_out,
    }

    labels = [c["out"] for row in rows_out[:3] for side in ("left", "right")
              for c in row[side] if "out" in c]
    assert set(INITIALS).issubset(labels), "固定鍵盤缺少聲母"
    assert set(MANDATORY_FINALS).issubset(labels), "固定鍵盤缺少單元音"
    final_keys = set(MANDATORY_FINALS)
    spell_keys = final_keys | set(CODAS)
    dist = Counter()
    for f in FINALS:
        if f in ("m", "ng"):
            continue
        t = taps(f, spell_keys)
        assert t < 99, f"韻母 {f} 無法輸入"
        dist[t] += event_w.get(f, 0)
    syllable_total = sum(len(parse_pinyin(r[3]) or []) for r in rows if len(r) > 3)
    press_w = sum(n * taps(f, spell_keys) for f, n in event_w.items())
    keymap["finalKeys"] = sorted(final_keys)
    keymap["pressStats"] = {
        "avgFinalTaps": round(press_w / sum(event_w.values()), 3),
        "avgPerSyllable": round((syllable_total + press_w) / syllable_total, 3),
        "finalDist": {str(k): round(100 * v / sum(event_w.values()), 1) for k, v in sorted(dist.items())},
    }
    keymap["widths"] = dict(WIDE)
    keymap["gaps"] = {}
    keymap["cells"] = build_cells(keymap)
    return keymap


def q(text: str):
    """Trime 補丁裏的字串值。"""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


ROW_FN = {"⇧": "shift", "⌫": "backspace"}
TRIME_FN = {
    "shift": "Shift_L",
    "mode": "Mode_switch",
    "symbols": "Keyboard_symbols",
    "number": "Keyboard_number",
    "comma": "','",
    "period": "'.'",
    "backspace": "BackSpace",
    "clear": "Escape",
    "separator": "'",
    "space": "space",
    "enter": "Return",
    "qwerty": "Keyboard_qwerty26",
    "accent": "Keyboard_accent",
    "ime": "IME_switch",
}
# 鍵面用 Material 圖標的功能鍵（網頁試打版仍顯示 FN_KEYS 的 label）
TRIME_LABEL = {"ime": "ic@web"}
FN_WIDTHS = {"?123": 1.4, "🌐": 1, "，": 1, "中英": 1, "梅惠客家話": 3.2, "。": 1, "換行": 1.4}
# 長按（鍵面上角小字，仿 Gboard）：第一排 1–9、zh 0；二三排常用符號；
# 空格進腔調設置；退格清空；中英長按切主題的 26 鍵；🌐 長按直接切回上一個輸入法。
LONG_CLICK = {**{k: str(i + 1) for i, k in enumerate(["sh", "s", "l", "n", "ng", "h", "m", "f", "v"])}, "zh": "0",
              "z": "@", "o": "#", "i": "$", "a": "&", "u": "-", "e": "+", "separator": "'/'",
              "ch": "(", "c": ")", "t": "、", "d": ":", "g": ";", "k": "!", "b": "?", "p": "~",
              "space": "Keyboard_accent", "backspace": "Escape", "mode": "Keyboard_qwerty26",
              "ime": "IME_last"}
# 長按彈出面板（仿 Gboard）：，＝左側符號一排；。＝下排常用標點、上排右側符號。
# 列表次序不是左到右：Trime 把第 1 項放在按住的鍵正上方（鬆手默認選它），之後按遠近右、左交替排，
# 每 8 項一排（引擎原本每排 5 項，patch_engine.sh 改成 8），第一排貼着鍵。
# 下面的次序在 411dp 寬手機上排出：，＝《 ＜ “ ‘ （ 「 『 【；
# 。＝下排 ％ ＿ ； ： 、 ！ …… ？（…… 在。正上方）、上排 】 』 」 ） ’ ” ＞ 》。
# 半形 % _ < > 經 Rime 會被標點規則換掉，所以用全形字。
POPUP = {
    "comma": ["“", "‘", "＜", "（", "《", "「", "『", "【"],
    "period": ["……", "？", "！", "、", "：", "；", "＿", "％",
               "＞", "》", "”", "’", "）", "」", "』", "】"],
}
# 滑動（仿 Gboard 手感）：字母鍵、分隔鍵上滑＝長按（出同一個數字／符號）；
# 空格左右滑移游標一格；退格左滑清空正在打的拼音（同長按）。
SWIPE = {"space": "swipe_left: Left, swipe_right: Right", "backspace": "swipe_left: Escape",
         "separator": "swipe_up: '/'"}
# 退格、中英、空格、🌐 的長按功能不在鍵面標小字（label_symbol 空白）。
# 各功能鍵用主題配色名（亮色＝Gboard 默認：白字母鍵、淺藍功能鍵、藍色膠囊回車；深色自動跟系統）。
FN_STYLE = {
    "ime": "label_symbol: ' ', key_back_color: bgn, key_text_color: tgn, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "shift": "key_back_color: bbs, key_text_color: tbs, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "backspace": "label_symbol: ' ', key_back_color: bbs, key_text_color: tbs, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "number": "key_back_color: num, key_text_color: ntb, round_corner: 50, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "comma": "key_back_color: bgn, key_text_color: tgn, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "period": "key_back_color: bgn, key_text_color: tgn, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "mode": "label_symbol: ' ', key_back_color: bgn, key_text_color: tgn, hilited_key_back_color: gnb, hilited_key_text_color: tgn",
    "space": "label_symbol: ' ', key_back_color: bkg, key_text_color: tkg, hilited_key_back_color: bgn, hilited_key_text_color: tgn",
    "enter": "key_back_color: benter, key_text_color: tenter, round_corner: 50, hilited_key_back_color: benter, hilited_key_text_color: tenter",
}

# 定稿鍵寬（格）：九個指定鍵各 1.5 格，其餘 1 格；三排各 10.5 格（b、m 加寬、v 移到 e 右），
# 等比縮放到滿寬，上下列仍對齊。標籤一律居中。
# 第一排 n、ng、m 1.5；第二排 i、a、u 1.5、分隔鍵 2（原 v 位與分隔合併）；第三排 ⇧、⌫ 各 1.25、字母 1。
WIDE = {"ng": 1.5, "n": 1.5, "a": 1.5, "i": 1.5, "u": 1.5, "m": 1.5, "'": 2.0, "⇧": 1.25, "⌫": 1.25}
ROW_UNITS = 10.5


def build_cells(keymap):
    """把固定鍵位轉成繪圖序列；右側分隔鍵補滿該列剩餘寬度。"""
    def cell(c):
        width = WIDE.get(c.get("out", c["label"]), 1.0)
        if "action" in c:
            return {"k": c["label"], "f": c["action"], "w": width, "rw": width, "t": "fn"}
        d = {"k": c["label"], "o": c["out"], "w": width, "rw": width,
             "t": "ini" if c.get("cls") == "initial" else "fin"}
        return d

    def scale(cells, target):
        total = sum(c["w"] for c in cells) or 1.0
        for c in cells:
            c["w"] = round(c["w"] * target / total, 2)

    out = []
    for row in keymap["rows"][:3]:
        cells = [cell(c) for side in ("left", "right") for c in row[side]]
        assert sum(c["rw"] for c in cells) == ROW_UNITS, f"主鍵列必須剛好 {ROW_UNITS} 格"
        scale(cells, 100.0)
        out.append(cells)
    fn = [{"k": c["label"], "f": c["action"], "w": FN_WIDTHS[c["label"]], "t": "fn"}
          for c in keymap["rows"][-1]["right"]]
    scale(fn, 100.0)
    out.append(fn)
    return out


# ── 腔調──────────────────────────────────────────────
# 詞庫、拼音表（prism）都只有一份：拼寫規則把各腔讀法全部收進來（derive），
# 再由 Lua 濾鏡按用戶設定只留合這個腔的候選、把注音改成這個腔。設定存在使用者目錄 meihui_accent.txt。
# 只有“一姨影讀 r”另開一個方案外殼 meihui_hakka_r（同一份拼音表、詞庫），因為鍵盤要換成 i/r 鍵。
# 豪韻系一等字的 au 在詞庫裏記成 ao（客拼本無 ao），由 Lua 按設定顯示成 au 或 o。
HAO = set((DATA / "hao_chars.txt").read_text(encoding="utf-8").splitlines()[1])
HAO_KEEP_SINGLE = set("惱燥躁澡藻")   # 單字詞照讀 au
HAO_AU = re.compile(r"^(zh|ch|sh|ng|[bpmfvdtnlzcsgkh])?au$")
QI = set((DATA / "qi_chars.txt").read_text(encoding="utf-8").splitlines()[1])   # 齊韻：e／ai 兩讀都能打
QI_FINAL = re.compile(r"^(zh|ch|sh|ng|[bpmfvdtnlzcsgkh])?e$")   # 只有讀 e 的兩讀（e／ai）

# 三種輸入，鍵盤上“客／普／英”鍵輪換。
#   客＝本方案。鍵盤默認 26 鍵（r→ng，j q x→zh ch sh），設置裏可換自定義鍵盤（oiaue 那套），
#       自定義鍵盤另開方案外殼 meihui_hakka_k（同一份詞庫、拼音表），因為 Trime 按方案 ID 選鍵盤。
#   普＝meihui_putong：明月拼音詞庫、標準 26 鍵，候選旁注客拼（Lua 查 meihui_putong_note.txt）。
#   英＝西文 26 鍵（Trime 鍵盤 meihui_en，ascii_mode）。
# 一姨影讀 r 原本也開外殼 meihui_hakka_r，現在改存腔調設定 r（只影響注音顯示，i／r 兩種打法本來都收）。
SCHEMA_K = SCHEMA_ID + "_k"
SCHEMA_PT = "meihui_putong"
# 設置頁問題；每題的選項各有一個快捷鍵（鍵盤答案鍵送出，Lua 處理器收下存設定）
ACCENT_QUESTIONS = [
    # (設定鍵, 頁名, 問題, [(答案標籤, 值)])
    ("s", "accent_s2", "是否區分 詩(shi)／師(sii)？", [("區分", 0), ("不區分", 2)]),
    ("a", "accent_a", "老、豪、寶的韻母讀？", [("au", 0), ("o", 1)]),
    ("m", "accent_m", "是否區分 三(sam)／生(sang)？", [("區分", 0), ("不區分", 1)]),
    ("n", "accent_n", "先、天、年的韻母讀？", [("ien", 0), ("ian", 1)]),
    ("i", "accent_i", "子、詞、思的韻母讀？", [("ii（同普通話）", 0), ("u", 1)]),
    ("u", "accent_u", "飛、杯、配的韻母讀？", [("ui", 0), ("i", 1)]),
    ("e", "accent_e", "頭、狗的韻母讀？", [("eu", 0), ("ei", 1)]),
    ("c", "accent_c", "朝、超、燒的韻母讀？", [("au", 0), ("eu", 1), ("ei", 2)]),
    ("j", "accent_j", "街、界、皆讀？", [("giai", 0), ("gai", 1), ("ge", 2)]),
]
# 設定鍵：九題腔調＋r（一姨影的聲母）＋k（客家話鍵盤 0＝26 鍵、1＝自定義）
ACCENT_KEYS = ["s", "a", "m", "n", "i", "u", "e", "c", "j", "r", "k"]
# 次序就是快捷鍵號，只能往後加（已裝的鍵盤送的是舊號）
ACCENT_STEPS = [("s", 0), ("s", 1), ("s", 2), ("a", 0), ("a", 1), ("m", 0), ("m", 1), ("n", 0), ("n", 1),
                ("i", 0), ("i", 1), ("u", 0), ("u", 1), ("e", 0), ("e", 1), ("c", 0), ("c", 1), ("c", 2), ("j", 0), ("j", 1), ("j", 2),
                ("r", 0), ("r", 1), ("k", 0), ("k", 1), ("mode", "hakka"), ("mode", "putong")]
CHORD_MODS = ["Control+Shift", "Control+Alt", "Shift+Alt", "Control+Shift+Alt"]


def accent_chord(key, val):
    n = ACCENT_STEPS.index((key, val))
    return f"{CHORD_MODS[n // 12]}+F{n % 12 + 1}"


# 從來都兩讀的字：另加讀音（含這些字的詞也各出一份）
def extra_readings(ch: str, syl: str):
    out = []
    if ch == "飛" and syl == "bui":
        out.append("fui")
    m = QI_FINAL.match(syl) if ch in QI else None
    if m:
        out.append((m.group(1) or "") + "ai")
    return out


def mark_hao(word: str, code: str):
    syls = code.split(" ")
    if len(word) != len(syls) or (len(word) == 1 and word in HAO_KEEP_SINGLE):
        return code
    keep = {i + 1 for i in range(len(word) - 1) if word[i:i + 2] == "愛好"}   # 愛好的好照讀 au
    return " ".join(
        syl[:-2] + "ao" if ch in HAO and i not in keep and HAO_AU.match(syl) else syl
        for i, (ch, syl) in enumerate(zip(word, syls))
    )


def extra_codes(word: str, code: str):
    syls = code.split(" ")
    if len(word) != len(syls):
        return [code]
    opts = [[syl] + extra_readings(ch, syl) for ch, syl in zip(word, syls)]
    return [" ".join(c) for c in itertools.product(*opts)]


def mark_entries(entries):
    out = Counter()
    for (word, code), weight in entries.items():
        for c in extra_codes(word, mark_hao(word, code)):
            key = (word, c)
            out[key] = max(out[key], weight)
    return out


# 拼音表：各腔讀法都能打（Lua 再按設定篩）
ACCENT_ALGEBRA = """    - xform/[0-9]+$//
    # 朝超燒：zh ch sh 後的 au → eu／ei（豪韻記作 ao，不動）
    - derive/^([zcs]h)au$/$1eu/
    - derive/^([zcs]h)au$/$1ei/
    # 詩＝西（zhi→zi）、詩＝師（zhi→zii）、zh ch sh → z c s
    - derive/^([zcs])hi$/$1i/
    - derive/^([zcs])hi$/$1ii/
    - derive/^([zcs])h/$1/
    # 豪韻字（詞庫記作 ao）：au／o
    - derive/ao$/o/
    - xform/ao$/au/
    # 三＝生：am ab → ang ag，im em ib eb → in en id ed
    - derive/am$/ang/
    - derive/ab$/ag/
    - derive/([ie])m$/$1n/
    - derive/([ie])b$/$1d/
    # 先天年：ien ied → ian iad
    - derive/ien$/ian/
    - derive/ied$/iad/
    # 子詞思：ii → u
    - derive/ii$/u/
    # 飛杯配：b p m f v 後的 ui → i
    - derive/^([bpmfv])ui$/$1i/
    # 頭狗：eu → ei；讀 eu 的也可寫 ieu
    - derive/(^|[^i])eu$/$1ei/
    - derive/(^|[^i])eu$/$1ieu/
    # 街界皆：giai → gai／ge
    - derive/^giai$/gai/
    - derive/^giai$/ge/
    # 一姨影讀 r：ia → ra、i → ri（腔調設定 r＝1 時 Lua 才放行、注音顯示 r）
    - derive/^i([aeo])/r$1/
    - derive/^i/ri/
    # 魚（自成音節的 ng）都能打 n
    - derive/^ng$/n/
    # 單打 z／c／s 即 zii／cii／sii
    - derive/^([zcs])ii$/$1/"""


def lua_val(v):
    return f'"{v}"' if isinstance(v, str) else str(v)


def write_lua():
    (DIST / "lua").mkdir(exist_ok=True)
    chords = ",\n".join(f'  {{"{accent_chord(k, v)}", "{k}", {lua_val(v)}}}' for k, v in ACCENT_STEPS)
    (DIST / "lua" / "meihui_accent_state.lua").write_text(f"""-- 梅惠客拼設定（腔調、r、鍵盤）：存使用者目錄 meihui_accent.txt；梅惠音→本腔讀音的換算也在這裏。由 gen.py 生成。
local M = {{}}
local KEYS = {{{", ".join(f'"{k}"' for k in ACCENT_KEYS)}}}
M.CHORDS = {{
{chords}
}}
M.HAKKA = {{[0] = "{SCHEMA_ID}", [1] = "{SCHEMA_K}"}}
M.PUTONG = "{SCHEMA_PT}"

local function path()
  return rime_api.get_user_data_dir() .. "/meihui_accent.txt"
end

function M.load()
  local o = {{}}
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
    for _, kk in ipairs(KEYS) do f:write(kk .. "=" .. o[kk] .. "\\n") end
    f:close()
  end
end

-- 梅惠音（詞庫碼，豪韻記作 ao）→ 本腔讀音
function M.transform(syl, o)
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

-- 一姨影讀 r 的腔調：注音顯示 r
function M.display(x, r)
  if r and x:sub(1, 1) == "i" then
    if x:match("^i[aeo]") then return "r" .. x:sub(2) end
    return "r" .. x
  end
  return x
end

return M
""", encoding="utf-8")
    (DIST / "lua" / "meihui_accent_processor.lua").write_text("""-- 收設置頁、客／普／英鍵送來的快捷鍵：存設定、切方案。由 gen.py 生成。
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
""", encoding="utf-8")
    (DIST / "lua" / "meihui_accent_filter.lua").write_text("""-- 按腔調設定篩候選、改注音。詞庫碼是梅惠音（豪韻記作 ao）。由 gen.py 生成。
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
""", encoding="utf-8")
    (DIST / "lua" / "meihui_putong_note.lua").write_text(f"""-- 普通話（明月）候選旁注客拼，按腔調設定顯示。由 gen.py 生成。
-- {NOTE_FILE}：每行“詞<Tab>讀音”，按 UTF-8 位元組排序；讀音音節空格分隔，單字多音用 / 分隔。
-- 檔案六七 MB，不整個載入：在檔內二分查找。查不到的詞拆成表裏最長的詞＋單字首選音拼出（都有音才拼）。
local state = require("meihui_accent_state")

local function open_note()
  for _, dir in ipairs({{rime_api.get_user_data_dir(), rime_api.get_shared_data_dir()}}) do
    local f = io.open(dir .. "/{NOTE_FILE}", "rb")
    if f then return f, f:seek("end") end
  end
end

local function find(env, key)
  local f = env.f
  local lo, hi = 0, env.size   -- 要找的行的起點在 [lo, hi) 裏；lo 永遠是行首
  while hi - lo > 512 do
    local mid = (lo + hi) // 2
    f:seek("set", mid - 1)
    f:read("l")                -- 跳到 mid 起第一個行首
    local pos = f:seek()
    local line = pos < hi and f:read("l") or nil
    if not line then
      hi = mid
    else
      local w = line:match("^[^\\t]*")
      if w == key then return line:match("\\t(.*)$") end
      if w < key then lo = pos + #line + 1 else hi = mid end
    end
  end
  f:seek("set", lo)
  for line in f:lines() do
    local w = line:match("^[^\\t]*")
    if w == key then return line:match("\\t(.*)$") end
    if w > key then return nil end
  end
end

local function lookup(env, text)
  local v = env.cache[text]
  if v ~= nil then return v end
  v = find(env, text)
  if not v and (utf8.len(text) or 0) > 1 then
    -- 查不到的詞從左往右取表裏最長的詞（最長 8 字），剩單字取首選音：你中國＝你＋中國
    local cps = {{}}
    for _, cp in utf8.codes(text) do cps[#cps + 1] = utf8.char(cp) end
    local parts, i = {{}}, 1
    while i <= #cps do
      local hit
      for j = math.min(#cps, i + 7), i, -1 do
        local r = not (i == 1 and j == #cps) and find(env, table.concat(cps, "", i, j))
        if r then
          hit = r:match("^[^/]*")
          parts[#parts + 1] = hit
          i = j + 1
          break
        end
      end
      if not hit then parts = nil break end
    end
    v = parts and table.concat(parts, " ")
  end
  env.n = env.n + 1
  if env.n > 3000 then env.cache, env.n = {{}}, 0 end
  env.cache[text] = v or false
  return v
end

local function init(env)
  state.load()
  env.f, env.size = open_note()
  env.cache, env.n = {{}}, 0
end

local function fini(env)
  if env.f then env.f:close() end
end

local function func(input, env)
  local o = state.get()
  local r = o.r == 1
  for cand in input:iter() do
    local v = env.f and lookup(env, cand.text)
    if v then
      local shown = v:gsub("[a-z]+", function(s) return state.display(state.transform(s, o), r) end)
      yield(ShadowCandidate(cand, cand.type, cand.text, shown))
    else
      yield(cand)
    end
  end
end

return {{init = init, func = func, fini = fini}}
""", encoding="utf-8")


NOTE_FILE = "meihui_putong_note.txt"


def write_putong_note(site_marked, auto_marked):
    """普通話方案的客拼旁注表：每個詞取權重最高的讀音（站上詞永遠在前），單字最多列三個有權重的讀音。
    （試過單字改按字表次序：好→vo、行→hong，比站上次序差，已撤回。
    查不到的詞由 Lua 按最長詞拆，“你中國”＝你＋中國，不靠單字首選音。）"""
    codes = defaultdict(list)
    for entries in (site_marked, auto_marked):
        for (word, code), weight in entries.items():
            codes[word].append((weight, code))
    lines = []
    for word, lst in codes.items():
        ordered = list(dict.fromkeys(c for _, c in sorted(lst, key=lambda x: -x[0])))   # 同權重保持原次序
        if len(word) == 1:
            weighted = [c for c in ordered if max(w for w, cc in lst if cc == c) > 0]
            ordered = (weighted or ordered)[:3]
        else:
            ordered = ordered[:1]
        lines.append((word.encode("utf-8"), f"{word}\t{'/'.join(ordered)}"))
    lines.sort()
    (DIST / NOTE_FILE).write_text("\n".join(l for _, l in lines) + "\n", encoding="utf-8")


def schema_text(sid, name, description, *, processors, translator, filters, algebra, alphabet=ALPHABET, key_binder_extra="", dependencies=()):
    deps = "".join(f"\n    - {d}" for d in dependencies)
    deps = f"\n  dependencies:{deps}" if deps else ""
    return f"""# Rime schema
# encoding: utf-8
#
# 由 gen.py 生成；修改請改產生器，不要只改本檔。

schema:
  schema_id: {sid}
  name: {name}
  version: "{VERSION}"
  author:
    - 薪典 c.syndict
  description: |
{description}{deps}

switches:
  - name: ascii_mode
    reset: 0
    states: [ 中文, 西文 ]
  - name: full_shape
    states: [ 半角, 全角 ]
  - name: simplification
    states: [ 漢字, 汉字 ]
  - name: ascii_punct
    states: [ 。，, ．， ]

engine:
  processors:
{processors}
  segmentors:
    - ascii_segmentor
    - matcher
    - abc_segmentor
    - punct_segmentor
    - fallback_segmentor
  translators:
    - punct_translator
    - script_translator
  filters:
{filters}

speller:
  alphabet: {alphabet}
  delimiter: " '"
  algebra:
{algebra}

translator:
{translator}

punctuator:
  import_preset: default
key_binder:
  import_preset: default
  bindings:
    __patch:
      - key_bindings:/emacs_editing
      - key_bindings:/move_by_word_with_tab
      - key_bindings:/paging_with_minus_equal
      - key_bindings:/paging_with_comma_period
      - key_bindings:/numbered_mode_switch
recognizer:
  import_preset: default
"""


PROCESSORS = """    - lua_processor@*meihui_accent_processor
    - ascii_composer
    - recognizer
    - key_binder
    - speller
    - punctuator
    - selector
    - navigator
    - express_editor"""

# 明月拼音的拼寫規則（rime-luna-pinyin luna_pinyin.schema.yaml，簡拼、容錯）
LUNA_ALGEBRA = """    - erase/^xx$/
    - abbrev/^([a-z]).+$/$1/
    - abbrev/^([zcs]h).+$/$1/
    - derive/^([nl])ve$/$1ue/
    - derive/^([jqxy])u/$1v/
    - derive/un$/uen/
    - derive/ui$/uei/
    - derive/iu$/iou/
    - derive/([aeiou])ng$/$1gn/
    - derive/([dtngkhrzcs])o(u|ng)$/$1o/
    - derive/ong$/on/
    - derive/ao$/oa/
    - derive/([iu])a(o|ng?)$/a$1$2/"""


def write_schemas():
    for old in DIST.glob(f"{SCHEMA_ID}*.schema.yaml"):   # 清掉舊版方案檔（含已撤的 meihui_hakka_r）
        if old.name not in (f"{SCHEMA_ID}.schema.yaml", f"{SCHEMA_K}.schema.yaml"):
            old.unlink()
    (DIST / "meihui_accent.yaml").unlink(missing_ok=True)   # 舊的 i／r 切方案快捷鍵表，改由 Lua 處理
    hakka_translator = f"""  dictionary: {SCHEMA_ID}
  # 各方案共用同一份拼音表
  prism: {SCHEMA_ID}
  # 注音＝詞庫碼，Lua 靠它篩候選，詞再長也要帶
  spelling_hints: 30
  always_show_comments: true
  # 只出完整音節：不拿半個音節（如只打 s）去聯想 sa、sab…的字
  enable_completion: false"""
    desc = ("    梅惠客家話：明月詞表自動注音＋薪典梅惠綜合詞表。\n"
            "    通用客拼，不打聲調，任何 26 鍵鍵盤都能直接輸入。{note}\n"
            "    各腔調共用同一份詞庫和拼音表，按使用者目錄 meihui_accent.txt 的設定篩候選、顯示注音；\n"
            "    按鍵盤頂欄的 ⚙（或長按空格）可設置。")
    for sid, name, note in [(SCHEMA_ID, "梅惠客家話", ""),
                            (SCHEMA_K, "梅惠客家話·自定義鍵盤", "本方案只是換成自定義鍵盤，詞庫、設定與「梅惠客家話」相同。")]:
        (DIST / f"{sid}.schema.yaml").write_text(schema_text(
            sid, name, desc.format(note=note), processors=PROCESSORS, translator=hakka_translator,
            filters="    - lua_filter@*meihui_accent_filter\n    - simplifier\n    - uniquifier",
            algebra=ACCENT_ALGEBRA,
            # 安卓：普、自定義鍵盤兩個方案靠客家話方案帶着編譯。手機上方案清單沒更新（舊版升級）時，
            # 只列 meihui_hakka 也會把它們建好；否則切到“普”是空方案，字母直接上屏。
            dependencies=(SCHEMA_K, SCHEMA_PT) if sid == SCHEMA_ID else ()), encoding="utf-8")
    (DIST / f"{SCHEMA_PT}.schema.yaml").write_text(schema_text(
        SCHEMA_PT, "普通話（明月）",
        "    普通話拼音，用明月拼音詞庫（luna_pinyin）；候選旁注梅惠客拼（按腔調設定顯示）。\n"
        "    鍵盤上的“普”鍵切到這裏，再按切英文、客家話。",
        processors=PROCESSORS,
        translator="  dictionary: luna_pinyin\n  prism: meihui_putong\n  preedit_format:\n    - xform/([nl])v/$1ü/\n    - xform/([nl])ue/$1üe/\n    - xform/([jqxy])v/$1u/",
        # 旁注要在簡化之前查（表裏是繁體）
        filters="    - lua_filter@*meihui_putong_note\n    - simplifier\n    - uniquifier",
        algebra=LUNA_ALGEBRA), encoding="utf-8")
    lines = ["# 方案清單。由 gen.py 生成。第一個是默認。", "patch:", "  schema_list:",
             f"    - schema: {SCHEMA_ID}", f"    - schema: {SCHEMA_K}", f"    - schema: {SCHEMA_PT}"]
    (DIST / "default.custom.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_lua()


def accent_keyboards():
    """設置頁：一題一頁按順序問；答案鍵送該答案的快捷鍵（None＝不送）再翻下一頁。"""
    pages = {"accent_s1": ("是否區分 詩(shi)／西(si)？", [("區分", None, "accent_s2"), ("不區分", ("s", 1), "accent_a")])}
    for idx, (key, name, question, answers) in enumerate(ACCENT_QUESTIONS):
        nxt = ACCENT_QUESTIONS[idx + 1][1] if idx + 1 < len(ACCENT_QUESTIONS) else "accent_r"
        pages[name] = (question, [(label, (key, val), nxt) for label, val in answers])
    pages["accent_r"] = ("一、姨、影的聲母是？", [("i", ("r", 0), "meihui_settings"), ("r", ("r", 1), "meihui_settings")])
    return pages


# ── Trime 鍵盤────────────────────────────────────
# 客 26 鍵：QWERTY，r→ng，j q x→zh ch sh；普、英：標準 QWERTY。
QWERTY = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
HAKKA26 = {"q": "ch", "r": "ng", "j": "zh", "x": "sh"}
# 長按／上滑（鍵面上角小字，仿 Gboard）：第一排數字，二三排常用符號
QWERTY_LONG = {**{c: str((i + 1) % 10) for i, c in enumerate("qwertyuiop")},
               **dict(zip("asdfghjkl", "@#$_&-+()")), **dict(zip("zxcvbnm", "*\"':;!?"))}
FN_COLORS = "key_back_color: bgn, key_text_color: tgn, hilited_key_back_color: gnb, hilited_key_text_color: tgn"
DARK_FN = "key_back_color: bbs, key_text_color: tbs, hilited_key_back_color: gnb, hilited_key_text_color: tgn"
ICON_SHIFT = "ic@apple_keyboard_shift"
ICON_BACK = "ic@backspace_outline"
# 底排各模式：語言鍵（鍵面＝當前語言，點＝下一個，長按＝再下一個，上角小字＝長按去哪）、空格字、，。
# 英文狀態下 Trime 鍵面不用鍵自己的 label，改顯示動作的 label，所以每個鍵面要有自己的動作（Lang_*、Space_*）。
MODES = {
    "hakka": {"lang": "Lang_hakka", "lang_long": "LangL_en", "space": "Space_hakka",
              "comma": ("，", ","), "period": ("。", ".")},
    "putong": {"lang": "Lang_putong", "lang_long": "LangL_hakka", "space": "Space_putong",
               "comma": ("，", ","), "period": ("。", ".")},
    "en": {"lang": "Lang_en", "lang_long": "LangL_putong", "space": "Space_en",
           "comma": (",", ","), "period": (".", ".")},
}
# 長按，。的彈出面板；英文另一套（半形）。上角小字＝面板第一項（正上方、鬆手默認那個）
POPUP_EN = {"comma": ['"', "'", ";", ":", "(", ")", "-", "/"],
            "period": ["?", "!", "@", "#", "&", "%", "*", "…"]}
SPACE_TEXT_SIZE = '"14"'   # 空格上的字（調小；主題鍵字 24、長標籤 22）


def bottom_row(mode):
    m = MODES[mode]
    pop = POPUP if mode != "en" else POPUP_EN
    out = [f'      - {{label: "?123", click: Keyboard_number, key_text_size: "16", key_back_color: num, key_text_color: ntb, round_corner: 50, hilited_key_back_color: gnb, hilited_key_text_color: tgn, width: 14}}',
           f'      - {{label: "ic@web", click: IME_switch, long_click: IME_last, label_symbol: " ", {FN_COLORS}, width: 10}}']
    for k in ("comma", "period"):
        label, send = m[k]
        items = pop[k]
        hint = "…" if items[0] == "……" else items[0]
        out.append(f"      - {{label: {q(label)}, click: {q(send)}, popup: [{', '.join(q(s) for s in items)}], "
                   f"label_symbol: {q(hint)}, {FN_COLORS}, width: 10}}")
        if k == "comma":
            out.append(f'      - {{click: {m["lang"]}, long_click: {m["lang_long"]}, {FN_COLORS}, width: 10}}')
            out.append(f'      - {{click: {m["space"]}, long_click: Keyboard_settings, swipe_left: Left, swipe_right: Right, '
                       f'label_symbol: " ", key_text_size: {SPACE_TEXT_SIZE}, key_back_color: bkg, key_text_color: tkg, '
                       f'hilited_key_back_color: bgn, hilited_key_text_color: tgn, width: 32}}')
    out.append("      - {click: Return, key_back_color: benter, key_text_color: tenter, round_corner: 50, "
               "hilited_key_back_color: benter, hilited_key_text_color: tenter, width: 14}")
    return out


def qwerty_keyboard(kid, name, mode, ascii_mode, letters=None):
    letters = letters or {}
    lines = [f'  "preset_keyboards/{kid}":', f"    name: {name}", "    author: 薪典 c.syndict",
             f"    ascii_mode: {ascii_mode}"]
    if not ascii_mode:
        lines.append("    ascii_keyboard: meihui_en")
    lines += ["    label_transform: none", "    width: 10", "    height: 50", "    keys:"]
    for r, row in enumerate(QWERTY):
        if r == 1:
            lines.append("      - {width: 5}")
        if r == 2:
            lines.append(f'      - {{label: "{ICON_SHIFT}", click: Shift_L, {DARK_FN}, width: 15}}')
        for c in row:
            out = letters.get(c, c)
            lc = QWERTY_LONG[c]
            lines.append(f"      - {{label: {q(out)}, click: {q(out)}, long_click: {q(lc)}, swipe_up: {q(lc)}, width: 10}}")
        if r == 1:
            lines.append("      - {width: 5}")
        if r == 2:
            lines.append(f'      - {{label: "{ICON_BACK}", click: BackSpace, long_click: Escape, swipe_left: Escape, '
                         f'label_symbol: " ", {DARK_FN}, width: 15}}')
    return lines + bottom_row(mode)


def write_trime(keymap):
    hakka = f"{{{accent_chord('mode', 'hakka')}}}"
    putong = f"{{{accent_chord('mode', 'putong')}}}"
    lines = [
        "# Rime trime.custom.yaml",
        "# 由 gen.py 生成；同文 Trime 及採同文主題格式的 Rime 前端使用。",
        "#",
        "# 佈局 ID 等於方案 schema_id，Trime 切到該方案就換該鍵盤：",
        f"#   {SCHEMA_ID}＝客家話 26 鍵（r→ng，j q x→zh ch sh）；{SCHEMA_K}＝客家話自定義鍵盤；",
        f"#   {SCHEMA_PT}＝普通話（明月）26 鍵；meihui_en＝英文 26 鍵（ascii_mode）。",
        "# 底排：?123 🌐 ， 客／普／英 空格 。 回車。語言鍵點＝下一個（客→普→英→客），長按＝再下一個。",
        "# 頂欄 ⚙ 與長按空格開設置頁 meihui_settings：腔調設置、客家話鍵盤（26 鍵／自定義）、輸入法 App 設置。",
        "# 主題＝仿 Gboard（rime-android/theme），數字九宮格用主題自帶，頂欄、符號頁、emoji 頁由 rime-android/theme/gboard_parts.py 生成。",
        "patch:",
    ]
    lines += qwerty_keyboard(SCHEMA_ID, "客家話·26鍵", "hakka", 0, HAKKA26)
    lines += qwerty_keyboard(SCHEMA_PT, "普通話·26鍵", "putong", 0)
    lines += qwerty_keyboard("meihui_en", "English", "en", 1)
    # 自定義鍵盤：keymap 的三排主鍵（oiaue 那套），底排同上
    lines += [f'  "preset_keyboards/{SCHEMA_K}":', "    name: 客家話·自定義鍵盤", "    author: 薪典 c.syndict",
              "    ascii_mode: 0", "    ascii_keyboard: meihui_en", "    label_transform: none", "    width: 10",
              "    height: 50", "    keys:"]
    for row in keymap["cells"][:3]:
        for c in row:
            if c.get("g"):
                lines.append(f"      - {{width: {c['w']}}}")
            elif c["t"] == "fn":
                f = c["f"]
                if f == "shift":
                    lines.append(f'      - {{label: "{ICON_SHIFT}", click: Shift_L, {DARK_FN}, width: {c["w"]}}}')
                elif f == "backspace":
                    lines.append(f'      - {{label: "{ICON_BACK}", click: BackSpace, long_click: Escape, swipe_left: Escape, '
                                 f'label_symbol: " ", {DARK_FN}, width: {c["w"]}}}')
                elif f == "separator":
                    lc = LONG_CLICK["separator"]
                    lines.append(f"      - {{label: \"'\", click: \"'\", long_click: {lc}, swipe_up: {lc}, width: {c['w']}}}")
                else:
                    raise AssertionError(f"自定義鍵盤主鍵區有未知功能鍵 {f}")
            else:
                lc = LONG_CLICK.get(c["o"])
                extra = f", long_click: {q(lc)}, swipe_up: {q(lc)}" if lc else ""
                lines.append(f"      - {{label: {q(c['k'])}, click: {q(c['o'])}{extra}, width: {c['w']}}}")
    lines += bottom_row("hakka")
    # 語言鍵、空格的動作（label＝鍵面字）
    lines += [
        "  # 語言鍵：客→普→英→客。切方案靠 Lua（meihui_accent_processor）收快捷鍵；再補一個“返回”讓 Trime 換回該方案的鍵盤",
        f'  "preset_keys/Lang_hakka": {{label: "客", functional: false, text: "{putong}{{Keyboard_default}}"}}',
        f'  "preset_keys/Lang_putong": {{label: "普", functional: false, send: Eisu_toggle, select: meihui_en}}',
        f'  "preset_keys/Lang_en": {{label: "英", functional: false, text: "{hakka}{{Keyboard_default}}"}}',
        f'  "preset_keys/LangL_en": {{label: "英", functional: false, send: Eisu_toggle, select: meihui_en}}',
        f'  "preset_keys/LangL_hakka": {{label: "客", functional: false, text: "{hakka}{{Keyboard_default}}"}}',
        f'  "preset_keys/LangL_putong": {{label: "普", functional: false, text: "{putong}{{Keyboard_default}}"}}',
        '  "preset_keys/Space_hakka": {label: "梅惠客家話", functional: false, repeatable: false, send: space}',
        '  "preset_keys/Space_putong": {label: "普通話", functional: false, repeatable: false, send: space}',
        '  "preset_keys/Space_en": {label: "English", functional: false, repeatable: false, send: space}',
        "  # 🌐：主題自帶 IME_switch（不寫 select）彈系統“選擇輸入法”框，IME_last（select: .last）切回上一個；",
        "  # 模擬器實測，別信 jadx 反編譯出來的條件（是反的）。英文狀態鍵面顯示動作 label，所以動作也要圖標",
        '  "preset_keys/IME_switch/label": "ic@web"',
        f'  "preset_keys/BackSpace/label": "{ICON_BACK}"',
        f'  "preset_keys/Shift_L/label": "{ICON_SHIFT}"',
        '  "preset_keys/space/label": " "',
        '  "preset_keys/Keyboard_number/label": "?123"  # 英文鍵盤上 ?123 鍵顯示的是動作 label',
        "  # 設置頁（頂欄 ⚙、長按空格）",
        '  "preset_keys/Keyboard_settings": {label: "設置", send: Eisu_toggle, select: meihui_settings}',
        '  "preset_keyboards/meihui_settings":',
        "    name: 設置",
        "    ascii_mode: 0   # 不寫的話按西文鍵盤處理，鍵面會顯示動作名（“腔調”“設置”）而不是下面的字",
        "    label_transform: none",
        "    width: 50",
        "    height: 50",
        "    keys:",
        '      - {label: "腔調設置", click: Keyboard_accent, key_text_size: "18", width: 100}',
        '      - {label: "客家話鍵盤：26 鍵", click: Kb_hakka26, key_text_size: "18", width: 50}',
        '      - {label: "客家話鍵盤：自定義", click: Kb_hakka_custom, key_text_size: "18", width: 50}',
        '      - {label: "輸入法 App 設置（主題、按鍵音等）", click: Settings, key_text_size: "18", width: 100}',
        '      - {label: "返回", click: Keyboard_default, key_text_size: "18", width: 100}',
        f'  "preset_keys/Kb_hakka26": {{label: "客家話鍵盤：26 鍵", text: "{{{accent_chord("k", 0)}}}{{Keyboard_default}}"}}',
        f'  "preset_keys/Kb_hakka_custom": {{label: "客家話鍵盤：自定義", text: "{{{accent_chord("k", 1)}}}{{Keyboard_default}}"}}',
        "  # 腔調設置頁",
        '  "preset_keys/Keyboard_accent":',
        '    label: "腔調"',
        "    send: Eisu_toggle",
        "    select: accent_s1",
        '  "preset_keys/Keyboard_accent_back":',
        '    label: "返回"',
        "    send: Eisu_toggle",
        "    select: meihui_settings",
    ]
    go_keys = set()
    for name, (question, answers) in accent_keyboards().items():
        lines += [f'  "preset_keyboards/{name}":',
                  f"    name: 腔調設置",
                  "    ascii_mode: 0",
                  "    label_transform: none",
                  "    width: 50",
                  "    height: 64",
                  "    keys:",
                  f"      - {{label: {q(question)}, click: AccentQ_{name}, width: 100}}"]
        for k, (label, step, nxt) in enumerate(answers):
            pk = f"Accent_{name}_{k}"
            w = [50, 50] if len(answers) == 2 else [34, 33, 33]   # 一排放下全部答案
            lines.append(f"      - {{label: {q(label)}, click: {pk}, width: {w[k]}}}")
        lines.append("      - {label: \"返回\", click: Keyboard_accent_back, width: 100}")
        # 問題行：Trime 不畫沒有動作的鍵，給它一個空動作（VoidSymbol，Rime 不處理）
        lines += [f'  "preset_keys/AccentQ_{name}":', f"    label: {q(question)}", "    send: VoidSymbol"]
        for k, (label, step, nxt) in enumerate(answers):
            # Trime 只有 Eisu_toggle 鍵會換鍵盤：先送快捷鍵，再觸發翻頁鍵 AccentGo_<下一頁>
            go = f"AccentGo_{nxt.lstrip('.')}"
            lines += [f'  "preset_keys/Accent_{name}_{k}":',
                      f"    label: {q(label)}"]
            lines += ([f'    text: "{{{accent_chord(*step)}}}{{{go}}}"'] if step else
                      ["    send: Eisu_toggle", f"    select: {nxt}"])
            if go not in go_keys:
                go_keys.add(go)
                lines += [f'  "preset_keys/{go}":', "    send: Eisu_toggle", f"    select: {nxt}"]
    lines += [
        "  # 多字元標籤（sh、ng…）與單字母同一字號；鍵盤層級的 key_long_text_size Trime 不認，只能改全局",
        '  "style/key_long_text_size": 22',
    ]
    (DIST / "trime.custom.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_dict(path: Path, name: str, entries):
    lines = [
        "# Rime dictionary",
        "# encoding: utf-8",
        "# 由 gen.py 生成；請勿手改。編碼為通用客拼，不含聲調。",
        "---",
        f"name: {name}",
        f'version: "{VERSION}"',
        "sort: by_weight",
        "use_preset_vocabulary: false",
        "...",
        "",
    ]
    for (word, code), weight in sorted(entries.items(), key=lambda x: (-x[1], x[0][0], x[0][1])):
        lines.append(f"{word}\t{code}\t{weight}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_tsv(path: Path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(header)
        w.writerows(rows)


def write_keyboard_html(keymap, site_entries):
    template = (HERE / "keyboard.tpl.html").read_text(encoding="utf-8")
    lex = [[w, c] for (w, c), _ in sorted(site_entries.items(), key=lambda x: -x[1])]
    data = json.dumps({"cells": keymap["cells"], "lex": lex}, ensure_ascii=False,
                      separators=(",", ":")).replace("</", "<\\/")
    (HERE / "keyboard.html").write_text(template.replace("/*DATA*/null", data), encoding="utf-8")


def main():
    for d in (DIST, REPORT):
        if not d.exists():
            d.mkdir()
    luna_entries, rows, source_counts = load_inputs()
    direct, char_scores, char_sources, defaults, initial_load, body_load, rejected = build_readings(rows)
    auto, auto_detail, poly_counts = build_entries(luna_entries, direct, char_scores, defaults)
    code_count = validate_syllables()
    for word, code in list(direct) + list(auto):
        if not re.fullmatch(r"[a-z ]+", code):
            raise AssertionError(f"編碼不是標準拼音：{word} {code}")
    # 方案 alphabet 必須涵蓋詞庫用到的每個字母，否則 Rime 會把該字母當成非輸入鍵吃掉
    # （曾漏 c：cai 被打成 ai，c／ch 母整排打不出）。
    used_letters = {ch for _, code in list(direct) + list(auto) for ch in code if ch != " "}
    missing_letters = used_letters - set(ALPHABET)
    if missing_letters:
        raise AssertionError(f"alphabet 缺字母：{''.join(sorted(missing_letters))}")
    keymap = design_keyboard(rows)

    # 單字排序：站上詞永遠在前，同級內按八股文字頻；自動那層的單字也按字頻，
    # 該字的首選讀音（字表第一個音／綜合詞表最常用的音）全分，又讀打對折，排在常用字後面。
    char_freq = load_char_freq()
    direct_out = Counter({
        key: 1_000_000 + round(score * 100) + 100 + (char_freq.get(key[0], 0) if len(key[0]) == 1 else 0)
        for key, score in direct.items()})
    auto_out = Counter(auto)
    for (word, code) in list(auto_out):
        if len(word) == 1:
            f = char_freq.get(word, 0)
            auto_out[(word, code)] = f if toneless(defaults.get(word, "")) == code else round(f / 2, 3)

    site_marked = mark_entries(direct_out)
    auto_marked = mark_entries(auto_out)
    # 好：單字“好”讀 o 的腔調裏照樣能用 hau 打出（愛好的好）
    if ("好", "hao") in site_marked or ("好", "hao") in auto_marked:
        auto_marked[("好", "hau")] = max(auto_marked.get(("好", "hau"), 0), 1)
    write_dict(DIST / "meihui_hakka_site.dict.yaml", "meihui_hakka_site", site_marked)
    write_dict(DIST / "meihui_hakka_auto.dict.yaml", "meihui_hakka_auto", auto_marked)
    (DIST / "LICENSE-luna-pinyin.txt").write_bytes((DATA / "LICENSE-luna-pinyin.txt").read_bytes())
    main_dict = f"""# Rime dictionary
# encoding: utf-8
---
name: {SCHEMA_ID}
version: "{VERSION}"
sort: by_weight
use_preset_vocabulary: false
import_tables:
  - meihui_hakka_site
  - meihui_hakka_auto
...
"""
    (DIST / "meihui_hakka.dict.yaml").write_text(main_dict, encoding="utf-8")

    write_schemas()
    write_putong_note(site_marked, auto_marked)
    (HERE / "keymap.json").write_text(json.dumps(keymap, ensure_ascii=False, indent=2), encoding="utf-8")
    write_trime(keymap)
    write_keyboard_html(keymap, direct_out)

    covered_missing = {}
    for word in dict.fromkeys(luna_entries):
        missing = [ch for ch in word if ch not in defaults]
        if missing:
            covered_missing[word] = "".join(dict.fromkeys(missing))
    write_tsv(REPORT / "無法注音.tsv", ["明月詞", "缺讀音字"], covered_missing.items())
    write_tsv(REPORT / "站上未收說法.tsv", ["原用字", "原拼音"], rejected)
    write_tsv(REPORT / "自動注音明細.tsv", ["詞", "注音", "多音字", "來源"], [
        [w, c, "".join(poly), src] for (w, c), (src, poly) in sorted(auto_detail.items())
    ])
    poly_rows = []
    for ch in sorted(poly_counts):
        candidates = " / ".join(f"{s}:{char_scores[ch][s]:g}" for s in sorted(char_scores[ch], key=lambda s: -char_scores[ch][s]))
        poly_rows.append([ch, defaults[ch], candidates, poly_counts[ch]])
    write_tsv(REPORT / "多音字待審.tsv", ["字", "暫用讀音", "候選讀音:詞表加權", "受影響自動詞數"], poly_rows)
    ini_w_all, fin_w_all = load_weights(rows)
    write_tsv(REPORT / "聲母詞頻.tsv", ["聲母", "詞表出現次數"], [
        [k, v] for k, v in ini_w_all.most_common()
    ])
    write_tsv(REPORT / "韻母詞頻.tsv", ["韻母", "詞表出現次數", "目前是否專鍵"], [
        [f, n, "是" if f in keymap["finalKeys"] else "否"] for f, n in fin_w_all.most_common()
    ])

    stats = {
        "encoding": "通用客拼，不打聲調",
        "lunaRecords": sum(source_counts.values()),
        "lunaUniqueWords": len(set(luna_entries)),
        "lunaSources": source_counts,
        "siteForms": len(rows),
        "siteValidRows": len(rows) - len(rejected),
        "siteUniqueValidForms": len(direct),
        "siteRejectedForms": len(rejected),
        "siteGrades": {grade: sum(row[4] == grade for row in rows) for grade in ("甲", "乙", "丙", "")},
        "siteDictionaryEntries": len(direct_out),
        "autoDictionaryEntries": len(auto_out),
        "lunaAutoWords": sum(1 for (w, _), (src, _) in auto_detail.items() if src == "明月詞表自動注音"),
        "lunaMissingUniqueWords": len(covered_missing),
        "readableCharacters": len(char_scores),
        "polyphonicCharacters": len(poly_counts),
        "syllables": code_count,
        "pressStats": keymap["pressStats"],
        "finalKeys": keymap["finalKeys"],
        "keyboardRows": [
            {"left": " ".join(c["label"] for c in row["left"]), "right": " ".join(c["label"] for c in row["right"])}
            for row in keymap["rows"]
        ],
    }
    (REPORT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    keys = "\n".join(
        "- " + " ".join(c["label"] for side in ("left", "right") for c in row[side])
        for row in keymap["rows"]
    )
    readme = f"""# 梅惠客家話 Rime 方案

梅惠客家話 Rime 輸入方案，用通用客拼（不打聲調），附安卓版“客文輸入法”（下載：https://www.syndict.com/shuru/ ）。

- **拼音**：可參考本倉庫的《通用客拼》`syndict-hakka-general-pinyin-2021.pdf` 及 https://syndict.com/bpmf。
- **方言詞**：來自梅惠客家話詞表（Meizhou–Huizhou Hakka Wordlist），網站實時更新，歷史見 https://zenodo.org/records/24754884。
- **方言**：詞表使用梅惠參考音（音系：https://syndict.com/bpmf?s=kejia）。
- **授權**：代碼 MIT，詞表數據 CC BY-SA 4.0，分開聲明，見文末“授權”。

## 編碼

**通用客拼，不打聲調。** 任何 26 鍵鍵盤都能直接輸入，例如“我”打 `ngai`、“水”打 `shui`。
自定義鍵盤與 26 鍵使用同一套拼音和詞庫，可隨時互換。

## 安裝

把 `dist/` 裏的 `meihui_hakka.schema.yaml`、三個 `meihui_hakka*.dict.yaml` 和 `lua/` 文件夾複製到 Rime 用戶目錄，重新部署，再選“梅惠客家話”。

- macOS：`~/Library/Rime/`
- Windows：`%APPDATA%\\Rime\\`
- Linux：`~/.config/ibus/rime/`（IBus；其他前端按其設置）

**本生成器不會自動安裝，也不會覆蓋現有方案。**

## 自定義鍵盤

三排主鍵加一排功能鍵，鍵位固定，不按頻率重新排列；底排照 Gboard；安卓版主題仿 Gboard 的形狀與手感，默認配色是淡化的薪典黑白灰（白字母鍵、淺灰功能鍵、深灰膠囊回車鍵，深色跟系統）：

{keys}

- 主鍵盤不留空白；`n / ng / m / i / a / u` 各占 1.5 格，第二排分隔鍵 `'` 2 格（原 v 位與分隔合併，v 在 f 右），第三排兩端 ⇧、⌫ 各 1.25 格，其餘 1 格；每排 10.5 格等比鋪滿，標籤居中。
- 長按（鍵面上方小字）：第一排出 1–9、zh 出 0，二三排出常用符號；長按 ⌫ 清空；長按空格開設置頁。
- 安卓版底排語言鍵：客 → 普 → 英 → 客，長按跳到上角小字那個。客＝本方案，默認 26 鍵（r 鍵打 ng，j q x 鍵打 zh ch sh），設置裏可換本節的自定義鍵盤（方案外殼 meihui_hakka_k）；普＝meihui_putong，明月拼音詞庫，候選旁注客拼（meihui_putong_note.txt，按腔調顯示）；英＝西文 26 鍵。
- 長按 ， 彈出左側符號一排（《＜“‘（「『【），長按 。 彈出兩排：下排 ％＿；：、！……？、上排右側符號（】』」）’”＞》），仿 Gboard，鬆手默認選正上方那個（“、……）。
- 🌐（，左邊）彈出系統“選擇輸入法”框，長按直接切回上一個輸入法。
- 滑動：字母鍵、分隔鍵往上滑＝長按（出同一個數字／符號）；⌫ 往左滑清空正在打的拼音。空格左右滑動移光標已寫進配置，但模擬器實測不生效，待查。
- 頂欄（沒在打字時）由左到右：⚙ 設置頁（腔調設置、客家話鍵盤 26 鍵／自定義、輸入法 App 設置；長按直接開 App 設置）、emoji、◀▶ 光標左右移動（按住連續移動）、剪貼板、收起鍵盤，均勻鋪滿。
- ?123 是九宮格數字鍵盤（長按出大寫數字），裏面“符”進符號頁：仿 Gboard 三排一頁，共三頁（中文標點／英文半寬／其他），左下翻頁。按“返回”回到本鍵盤。
- 回車、Shift、退格是圖標；回車圖標隨輸入框變（搜索框放大鏡、發送框紙飛機等）。
- emoji 面板只有 emoji（Unicode 14.0 全部，不含膚色變體，9 類標籤頁＋最近用過）和顏文字，沒有 GIF、貼紙。
- 主題底本：SoknyArtemis/Trime_Theme_like_Gboard_Colemak、RzdPai/Trime_Theme（MIT），見 rime-android/theme；配色在 theme/build_theme.py 的 SYNDICT。
- 韻尾 -m -n -ng -b -d -g 使用同名聲母鍵。
- 每音節平均約 {keymap['pressStats']['avgPerSyllable']} 下：韻母 {keymap['pressStats']['finalDist']['1']}% 一鍵、{keymap['pressStats']['finalDist']['2']}% 兩鍵、{keymap['pressStats']['finalDist']['3']}% 三鍵。
- 按鍵次數來自站上客家話綜合詞表，套甲 ×4、乙 ×3、丙 ×2、未標 ×1；聲母、介音、韻尾都計入，ng 不拆成 n+g。

- `keymap.json`：固定鍵位、加權次數及 `cells` 寬度數據，是 APK 與 Trime 的佈局來源。
- `rime-android/meihui_hakka_trime.apk`：以官方 Trime 3.3.13／librime 為引擎的整合安裝包，內置本方案、站上梅惠字表、綜合詞表、明月詞庫及指定鍵盤。分詞、候選、詞頻與剩碼續選全部由 Rime 處理，不使用自定義分詞程序；已在 Android 模擬器試過安裝、打字、長按與滑動，**尚未在真手機測試**。
- `trime.custom.yaml`：同文 Trime 補丁，佈局 ID 等於方案 ID，選本方案時自動應用；**尚未在 Trime 真機測試**。
- `keyboard.html`：可點擊試打，並切換自定義鍵盤與 26 鍵。

## 詞庫與排序

- `meihui_hakka_site.dict.yaml`：網站數據庫 `REFERENCE＋ENABLED` 共 {len(rows):,} 條，{len(rows)-len(rejected):,} 條有效說法，去重後 {len(direct_out):,} 條；另有 {len(rejected)} 條格式無法直接轉換。
- 網站甲乙丙及未標詞永遠排在自動注音詞前；自動詞原詞頻不縮放、不截斷，同詞取各來源最高值。
- 自動標音以綜合詞表的實際詞音優先；缺字再用站上梅惠字表（字表重判表 `mh_char_rejudge`，全站唯一一張，`./fetch_char_table.sh` 導出）按取音優先序取第一個讀音補上，不讓字表覆蓋綜合詞表讀音。字表裏每個字的全部讀音都能單字打出。
- 詞形只來自明月：GitHub 大陸版（台灣讀音提交前）{source_counts.get('luna_pinyin.dict.yaml', 0):,} 條、本機 Squirrel 基礎詞表 {source_counts.get('luna_pinyin_local.dict.yaml', 0):,} 條、本機明月用戶詞庫 {source_counts.get('luna_pinyin_user.txt', 0):,} 條，加明月默認詞彙八股文 essay.txt {source_counts.get('essay.txt', 0):,} 條（明月設 use_preset_vocabulary，Rime 原本就把這些詞全收，不收會缺八成多常用詞）；合計 {sum(source_counts.values()):,} 條記錄、{len(luna_entries):,} 個不同詞形，維持繁體，不導入地球拼音、霧凇或台灣讀音版本。
- `meihui_hakka_auto.dict.yaml`：自動標音詞及單字共 {len(auto_out):,} 條。明月百分比詞頻與用戶詞庫次數均以浮點數原值保留。
- 可自動標音 {stats['lunaAutoWords']:,} 個詞；其餘 {len(covered_missing):,} 個仍有缺音字，清單在 `report/無法注音.tsv`，不以普通話或其他方言讀音硬猜。

## 審核

多音字暫取詞表加權較高的讀音、按釋義自動判斷，**尚未完成人工審音**。
先審 `report/多音字待審.tsv`；每一筆自動注音可在 `report/自動注音明細.tsv` 追溯。
無多音字候選也不等於讀音已被人工確認，只是目前數據能自動組合。

## 驗證

- {code_count:,} 個聲韻組合皆為標準小寫拼音；詞庫編碼只含 a–z 與空格。

## 授權

本倉庫按內容分開授權：

| 內容 | 授權 |
|---|---|
| 代碼：`gen.py`、`make_editor.py`、`*.sh`、鍵盤模板與網頁鍵盤（`*.html`）、`rime-android/` 的腳本、`dist/` 的方案配置（`*.schema.yaml`、`*.custom.yaml`、`lua/`） | MIT（`LICENSE`） |
| 詞表數據：`data/meihui_forms.tsv`、`data/meihui_char_table.tsv`、`data/hao_chars.txt`、`data/qi_chars.txt`，以及 `dist/*.dict.yaml` 裏由它們產生的讀音；《通用客拼》PDF | CC BY-SA 4.0（`LICENSE-DATA`）。轉用請署名“薪典（syndict.com）及貢獻者”，改編須以相同授權發布 |
| 明月拼音詞形：`data/luna_pinyin*.dict.yaml`、`data/essay.txt`，以及 `dist/*.dict.yaml` 的詞形 | LGPL-3.0（`data/LICENSE-luna-pinyin.txt`），來源 rime/rime-luna-pinyin 2024.02.10 |
| 安卓鍵盤主題底本 `rime-android/theme/*.trime.yaml` | MIT（`rime-android/theme/LICENSE-gboard-theme.txt`） |
| `rime-android/theme/emoji-test-14.0.txt` | Unicode License v3 |
| 安卓 APK（Trime 3.3.13 改版，不在本倉庫） | GPL-3.0；對引擎的改動全在 `rime-android/patch_engine.sh`，Trime 源碼見 https://github.com/osfans/trime/tree/v3.3.13 |

`dist/*.dict.yaml` 同時含明月詞形（LGPL-3.0）與本站讀音（CC BY-SA 4.0），轉用時兩者都要遵守。
"""
    (HERE / "README.md").write_text(readme, encoding="utf-8")
    (DIST / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
