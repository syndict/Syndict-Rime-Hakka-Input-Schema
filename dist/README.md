# 梅惠客家話 Rime 方案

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
- Windows：`%APPDATA%\Rime\`
- Linux：`~/.config/ibus/rime/`（IBus；其他前端按其設置）

**本生成器不會自動安裝，也不會覆蓋現有方案。**

## 自定義鍵盤

三排主鍵加一排功能鍵，鍵位固定，不按頻率重新排列；底排照 Gboard；安卓版主題仿 Gboard 的形狀與手感，默認配色是淡化的薪典黑白灰（白字母鍵、淺灰功能鍵、深灰膠囊回車鍵，深色跟系統）：

- sh s l n ng h m f v
- zh z o i a u e '
- ⇧ ch c t d g k b p ⌫
- ?123 🌐 ， 中英 梅惠客家話 。 換行

- 主鍵盤不留空白；`n / ng / m / i / a / u` 各占 1.5 格，第二排分隔鍵 `'` 2 格（原 v 位與分隔合併，v 在 f 右），第三排兩端 ⇧、⌫ 各 1.25 格，其餘 1 格；每排 10.5 格等比鋪滿，標籤居中。
- 長按（鍵面上方小字）：第一排出 1–9、zh 出 0，二三排出常用符號；長按 ⌫ 清空；長按空格開設置頁。
- 安卓版底排語言鍵（2026-12-05）：客 → 普 → 英 → 客，長按跳到上角小字那個。客＝本方案，默認 26 鍵（r 鍵打 ng，j q x 鍵打 zh ch sh），設置裏可換本節的自定義鍵盤（方案外殼 meihui_hakka_k）；普＝meihui_putong，明月拼音詞庫，候選旁注客拼（meihui_putong_note.txt，按腔調顯示）；英＝西文 26 鍵。
- 長按 ， 彈出左側符號一排（《＜“‘（「『【），長按 。 彈出兩排：下排 ％＿；：、！……？、上排右側符號（】』」）’”＞》），仿 Gboard，鬆手默認選正上方那個（“、……）。
- 🌐（，左邊）彈出系統“選擇輸入法”框，長按直接切回上一個輸入法。
- 滑動：字母鍵、分隔鍵往上滑＝長按（出同一個數字／符號）；⌫ 往左滑清空正在打的拼音。空格左右滑動移光標已寫進配置，但 2026-12-04 模擬器實測不生效，待查。
- 頂欄（沒在打字時）由左到右：⚙ 設置頁（腔調設置、客家話鍵盤 26 鍵／自定義、輸入法 App 設置；長按直接開 App 設置）、emoji、◀▶ 光標左右移動（按住連續移動）、剪貼板、收起鍵盤，均勻鋪滿。
- ?123 是九宮格數字鍵盤（長按出大寫數字），裏面“符”進符號頁：仿 Gboard 三排一頁，共三頁（中文標點／英文半角／其他），左下翻頁。按“返回”回到本鍵盤。
- 回車、Shift、退格是圖標；回車圖標隨輸入框變（搜索框放大鏡、發送框紙飛機等）。
- emoji 面板只有 emoji（Unicode 14.0 全部，不含膚色變體，9 類標籤頁＋最近用過）和顏文字，沒有 GIF、貼紙。
- 主題底本：SoknyArtemis/Trime_Theme_like_Gboard_Colemak、RzdPai/Trime_Theme（MIT），見 rime-android/theme；配色在 theme/build_theme.py 的 SYNDICT。
- 韻尾 -m -n -ng -b -d -g 使用同名聲母鍵。
- 每音節平均約 2.906 下：韻母 22.9% 一鍵、61.8% 兩鍵、14.4% 三鍵。
- 按鍵次數來自站上客家話綜合詞表，套甲 ×4、乙 ×3、丙 ×2、未標 ×1；聲母、介音、韻尾都計入，ng 不拆成 n+g。

- `keymap.json`：固定鍵位、加權次數及 `cells` 寬度數據，是 APK 與 Trime 的布局來源。
- `rime-android/meihui_hakka_trime.apk`：以官方 Trime 3.3.13／librime 為引擎的整合安裝包，內置本方案、站上梅惠字表、綜合詞表、明月詞庫及指定鍵盤。分詞、候選、詞頻與剩碼續選全部由 Rime 處理，不使用自定義分詞程序；2026-12-04 在 Android 模擬器試過安裝、打字、長按與滑動，**尚未在真手機測試**。
- `trime.custom.yaml`：同文 Trime 補丁，布局 ID 等於方案 ID，選本方案時自動應用；**尚未在 Trime 真機測試**。
- `keyboard.html`：可點擊試打，並切換自定義鍵盤與 26 鍵。

## 詞庫與排序

- `meihui_hakka_site.dict.yaml`：網站數據庫 `REFERENCE＋ENABLED` 共 7,790 條，7,747 條有效說法，去重後 7,066 條；另有 43 條格式無法直接轉換。
- 網站甲乙丙及未標詞永遠排在自動注音詞前；自動詞原詞頻不縮放、不截斷，同詞取各來源最高值。
- 自動標音以綜合詞表的實際詞音優先；缺字再用站上梅惠字表（字表重判表 `mh_char_rejudge`，全站唯一一張，`./fetch_char_table.sh` 導出）按取音優先序取第一個讀音補上，不讓字表覆蓋綜合詞表讀音。字表裏每個字的全部讀音都能單字打出。
- 詞形只來自明月：GitHub 大陸版（台灣讀音提交前）70,732 條、本機 Squirrel 基礎詞表 70,670 條、本機明月用戶詞庫 33,065 條，加明月默認詞彙八股文 essay.txt 312,876 條（明月設 use_preset_vocabulary，Rime 原本就把這些詞全收，不收會缺八成多常用詞）；合計 487,343 條記錄、342,917 個不同詞形，維持繁體，不導入地球拼音、霧凇或台灣讀音版本。
- `meihui_hakka_auto.dict.yaml`：自動標音詞及單字共 320,146 條。明月百分比詞頻與用戶詞庫次數均以浮點數原值保留。
- 可自動標音 296,291 個詞；其餘 25,879 個仍有缺音字，清單在 `report/無法注音.tsv`，不以普通話或其他方言讀音硬猜。

## 審核

多音字暫取詞表加權較高的讀音、按釋義自動判斷，**尚未完成人工審音**。
先審 `report/多音字待審.tsv`；每一筆自動注音可在 `report/自動注音明細.tsv` 追溯。
無多音字候選也不等於讀音已被人工確認，只是目前數據能自動組合。

## 驗證

- 1,342 個聲韻組合皆為標準小寫拼音；詞庫編碼只含 a–z 與空格。

## 授權

本倉庫按內容分開授權：

| 內容 | 授權 |
|---|---|
| 代碼：`gen.py`、`make_editor.py`、`*.sh`、鍵盤模板與網頁鍵盤（`*.html`）、`rime-android/` 的腳本、`dist/` 的方案配置（`*.schema.yaml`、`*.custom.yaml`、`lua/`） | MIT（`LICENSE`） |
| 詞表數據：`data/meihui_forms.tsv`、`data/meihui_char_table.tsv`、`data/hao_chars.txt`、`data/qi_chars.txt`，以及 `dist/*.dict.yaml` 裏由它們產生的讀音；《通用客拼》PDF | CC BY-SA 4.0（`LICENSE-DATA`）。轉用請署名“梅惠客家話詞表 Meizhou–Huizhou Hakka Wordlist, syndict.com, https://zenodo.org/records/24754884”，改編須以相同授權發布 |
| 明月拼音詞形：`data/luna_pinyin*.dict.yaml`、`data/essay.txt`，以及 `dist/*.dict.yaml` 的詞形 | LGPL-3.0（`data/LICENSE-luna-pinyin.txt`），來源 rime/rime-luna-pinyin 2024.02.10 |
| 安卓鍵盤主題底本 `rime-android/theme/*.trime.yaml` | MIT（`rime-android/theme/LICENSE-gboard-theme.txt`） |
| `rime-android/theme/emoji-test-14.0.txt` | Unicode License v3 |
| 安卓 APK（Trime 3.3.13 改版，不在本倉庫） | GPL-3.0；對引擎的改動全在 `rime-android/patch_engine.sh`，Trime 源碼見 https://github.com/osfans/trime/tree/v3.3.13 |

`dist/*.dict.yaml` 同時含明月詞形（LGPL-3.0）與本站讀音（CC BY-SA 4.0），轉用時兩者都要遵守。
