#!/usr/bin/env bash
# 改 Trime 引擎本身（apktool 解包→改→重打），之後要再跑 ./repack.sh 換資產並簽名。可重複跑。
# 2026-12-05 用戶定：
#   1. 長按彈出面板每排最多 5 個 → 8 個（PopupKeyboardUi 的常數 5.0f），句號長按才排得出 Gboard 那樣的 2×8。
#   2. 系統“選擇輸入法”框：主標題取 subtype 標籤、副標題取輸入法服務名。
#      原本主標題“Rime引擎”、副標題“客文輸入法”，方向反了 → 主標題“客文輸入法”（取各語言的 app_name_release，簡體系統顯示“客文输入法”）、副標題“Rime引擎”。
#      副作用：系統設定的鍵盤列表裏，本輸入法的名字也顯示“Rime引擎”（App 名稱、桌面圖標名不變）。
#   4. 換包名 com.syndict.kewen（見 [3b]），不和別人的同文衝突。
#   3. emoji 面板每格原本固定 single_width 寬，顏文字被縮得很小 → 改成最小 single_width、按內容加寬。
# 用法：./patch_engine.sh && ./repack.sh
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
APK="$HERE/meihui_hakka_trime.apk"
NEW_PKG=com.syndict.kewen
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "[1/4] 解包"
apktool d -q -f -o "$WORK/src" "$APK"
S="$WORK/src"

echo "[2/4] 長按面板每排 8 個"
SMALI="$(grep -rl '^\.class .*Lcom/osfans/trime/ime/popup/PopupKeyboardUi;' "$S"/smali*/com/osfans/trime/ime/popup/)"
python3 - "$SMALI" <<'EOF'
import sys, re
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
five = re.findall(r"const/high16 p2, 0x40a00000    # 5\.0f", s)
eight = re.findall(r"const/high16 p2, 0x41000000    # 8\.0f", s)
if eight and not five:
    print("  已是 8，跳過"); sys.exit()
assert len(five) == 1, f"找到 {len(five)} 處 5.0f，引擎版本變了？先看 PopupKeyboardUi 再改"
p.write_text(s.replace(five[0], "const/high16 p2, 0x41000000    # 8.0f"))
print("  5.0f → 8.0f")
EOF

echo "[2b/4] emoji 面板格寬：最小 single_width，內容長就自動加寬（顏文字才不會縮成一團）"
SMALI="$(grep -rl '^\.class .*Lcom/osfans/trime/ime/symbol/LiquidAdapter;' "$S"/smali*/com/osfans/trime/ime/symbol/)"
python3 - "$SMALI" <<'EOF'
import sys, re
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
if "setMinWidth(I)V" in s:
    print("  已改過，跳過"); sys.exit()
pat = re.compile(r"(    float-to-int p1, v0\n)((?:\s*\.line \d+\n)*)(    iput p1, v1, Landroid/view/ViewGroup\$LayoutParams;->width:I\n)")
assert len(pat.findall(s)) == 1, "LiquidAdapter 結構變了，先看 onCreateViewHolder 再改"
s = pat.sub(r"\1\n    invoke-virtual {v2, p1}, Landroid/widget/TextView;->setMinWidth(I)V\n\n    const/4 p1, -0x2\n\2\3", s)
p.write_text(s)
print("  width＝WRAP_CONTENT，minWidth＝single_width")
EOF

echo "[3/4] 選擇輸入法框的主、副標題"
python3 - "$S" <<'EOF'
import sys, re
from pathlib import Path
root = Path(sys.argv[1])
for d in sorted(root.glob("res/values*/")):
    f = d / "strings.xml"
    if not f.exists() or "trime_app_slogan" not in f.read_text():
        continue
    s = f.read_text()
    m = re.search(r'<string name="app_name_release">(.*?)</string>', s)
    title = m.group(1) if m else "客文輸入法"
    s = re.sub(r'\n    <string name="ime_picker_title">.*?</string>', "", s)
    s = s.replace("</resources>", f'    <string name="ime_picker_title">{title}</string>\n</resources>')
    f.write_text(s)
# res/xml-v30/method.xml 才是 Android 11 起實際讀的那份，兩份都要改
ms = sorted(root.glob("res/xml*/method.xml")); assert ms
for m in ms:
    s = re.sub(r'(<subtype android:label=")@string/[a-z_]+(")', r"\1@string/ime_picker_title\2", m.read_text())
    assert "@string/ime_picker_title" in s, m; m.write_text(s)
man = root / "AndroidManifest.xml"; s = man.read_text()
s, n = re.subn(r'(<service [^>]*?android:label=")@string/[a-z_]+("[^>]*?TrimeInputMethodService)',
               r"\1@string/trime_app_slogan\2", s)
assert n == 1, "找不到輸入法服務"; man.write_text(s)
print("  subtype→ime_picker_title，服務名→trime_app_slogan")
EOF

echo "[3b/4] 包名 com.osfans.trime → ${NEW_PKG}"
# 12-05 用戶定：手機上已有別人發佈的同文（Trime，同包名、不同簽名）就裝不上（報簽名不一致／應用未安裝）。
# 換成本站自己的包名，和任何版本的同文並存。代價：裝過本站舊版的人要當新應用裝一次（舊的可卸）。
# 類名不動（smali 仍是 com/osfans/trime/…），只換應用 ID、provider authority、自定權限和兩處寫死的字串。
python3 - "$S" "$NEW_PKG" <<'EOF'
import sys, re
from pathlib import Path
root, new = Path(sys.argv[1]), sys.argv[2]
old = "com.osfans.trime"
man = root / "AndroidManifest.xml"; s = man.read_text()
s = s.replace(f'package="{old}"', f'package="{new}"')
for suf in ("fileprovider", "androidx-startup", "provider"):
    s = s.replace(f'android:authorities="{old}.{suf}"', f'android:authorities="{new}.{suf}"')
s = s.replace(f"{old}.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION", f"{new}.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION")
assert f'package="{new}"' in s and f'authorities="{old}.' not in s, "manifest 結構變了"
man.write_text(s)
# 代碼裏寫死的：設定頁“瀏覽資料夾”用的 provider authority；設置嚮導判斷“本輸入法已啟用”比的包名
hits = 0
for f in root.glob("smali*/**/*.smali"):
    t = f.read_text()
    u = t.replace(f'const-string v0, "{old}.provider"', f'const-string v0, "{new}.provider"')
    if f.name == "SetupPage.smali":
        u = re.sub(rf'(const-string v\d+, )"{re.escape(old)}"$', rf'\1"{new}"', u, flags=re.M)
    if u != t:
        hits += 1; f.write_text(u)
left = [str(f) for f in root.glob("smali*/**/*.smali")
        if re.search(rf'const-string [vp]\d+, "{re.escape(old)}(\.provider)?"$', f.read_text(), re.M)]
assert not left, f"還有寫死的舊包名：{left}"
print(f"  manifest＋{hits} 個 smali 檔")
EOF

echo "[4/4] 重打（未簽名，repack.sh 會簽）"
apktool b -q -o "$WORK/out.apk" "$S"
cp "$APK" "$APK.bak-engine"
cp "$WORK/out.apk" "$APK"
echo "完成：${APK}（舊包 ${APK}.bak-engine）。接着跑 ./repack.sh"
