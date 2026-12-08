# 梅惠客家話 Rime 輸入方案

使用通用客拼（不打聲調），附安卓版“客文輸入法”（下載：https://www.syndict.com/shuru/ ）。

- **進度**：已完成7800個常用方言詞粗審，4000個常用字音粗審，正在整理3000餘個有音無字正字表、多音字標註，自動標44萬通語詞，歡迎愛好者加入協作。
- **拼音**：可參考本倉庫的《通用客拼》`syndict-hakka-general-pinyin-2021.pdf` 及 https://syndict.com/bpmf 。
- **方言詞**：來自梅惠客家話詞表（Meizhou–Huizhou Hakka Wordlist），網站實時更新，歷史見 https://zenodo.org/records/24754884 。
- **方言**：詞表默認使用梅惠參考音，音系來自梅州市豐順縣北部、梅縣區南部，廣收梅州、河源、珠三角一帶詞彙（音系：https://syndict.com/bpmf?s=kejia ）。
- **授權**：代碼 MIT，詞表數據 CC BY-SA 4.0，分開聲明，見文末“授權”。

## 安裝

把 `dist/` 裏的 `meihui_hakka.schema.yaml`、三個 `meihui_hakka*.dict.yaml` 和 `lua/` 文件夾複製到 Rime 用戶目錄，重新部署，再選“梅惠客家話”。

- macOS：`~/Library/Rime/`
- Windows：`%APPDATA%\Rime\`
- Linux：`~/.config/ibus/rime/`（IBus；其他前端按其設置）

## 打法

- 通用客拼，不打聲調：“我”打 `ngai`，“水”打 `shui`。
- 腔調可按口音設定（詩西師、老豪寶、三生、肩年現、冤圓緣、子詞思、飛杯配、頭狗猴、朝超燒、街界皆、一姨影），候選和注音跟着變；全部口音共用一份詞庫。安卓版在頂欄 ⚙ → 腔調設置。
- 安卓版底排語言鍵：點一下 客 → 普 → 英，長按選輸入法。普通話用明月拼音詞庫，候選旁注客拼。

## 自定義鍵盤

安卓版默認 26 鍵（r 打 ng，j q x 打 zh ch sh），設置裏可換自定義鍵盤：

- sh s t l n ng m f v
- zh z k o i a u e
- ' ch c p d g b h ⌫
- ?123 ， 客 梅惠客家話 。 換行

- 重點九鍵 `n ng m`、`i a u`、`d g b` 加寬到 1.25 格；韻尾 -m -n -ng -b -d -g 用同名聲母鍵。
- 每音節平均約 2.906 下。`keyboard.html` 可在瀏覽器試打。

## 詞庫

- 網站詞表 7,848 條，排在自動注音詞前。
- 其餘詞形來自明月拼音（含八股文 essay.txt），按綜合詞表和梅惠字表自動注音，共 445,483 條，維持繁體。
- 多音字暫按詞表加權和釋義自動取音，**尚未完成人工審音**。

## 授權

本倉庫按內容分開授權：

| 內容 | 授權 |
|---|---|
| 代碼：`*.py`、`*.sh`、`*.html`、`rime-android/` 的腳本、`dist/` 的方案配置（`*.schema.yaml`、`*.custom.yaml`、`lua/`） | MIT（`LICENSE`） |
| 詞表數據：`data/meihui_forms.tsv`、`data/meihui_char_table.tsv`、`data/hao_chars.txt`、`data/qi_chars.txt`，以及 `dist/*.dict.yaml` 裏由它們產生的讀音；《通用客拼》PDF | CC BY-SA 4.0（`LICENSE-DATA`）。轉用請署名“薪典（syndict.com）及貢獻者”，改編須以相同授權發布 |
| 明月拼音詞形：`data/luna_pinyin*.dict.yaml`、`data/essay.txt`，以及 `dist/*.dict.yaml` 的詞形 | LGPL-3.0（`data/LICENSE-luna-pinyin.txt`），來源 rime/rime-luna-pinyin 2024.02.10 |
| 安卓鍵盤主題底本 `rime-android/theme/*.trime.yaml` | MIT（`rime-android/theme/LICENSE-gboard-theme.txt`） |
| `rime-android/theme/emoji-test-14.0.txt` | Unicode License v3 |
| 安卓 APK（Trime 3.3.13 改版，不在本倉庫） | GPL-3.0；對引擎的改動全在 `rime-android/patch_engine.sh`，Trime 源碼見 https://github.com/osfans/trime/tree/v3.3.13 |

`dist/*.dict.yaml` 同時含明月詞形（LGPL-3.0）與本站讀音（CC BY-SA 4.0），轉用時兩者都要遵守。
