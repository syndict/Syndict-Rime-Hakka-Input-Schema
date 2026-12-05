# 梅惠客拼：Trime 整合安裝版

1. 安裝 `meihui_hakka_trime.apk`。若手機已有其他簽名的 Trime，先備份其使用者資料再卸載舊版。
2. 打開 App，第一步選資料存放方式：選「App 專用存儲」（Use app-specific storage）最省事，不用另外授權。不選這一步，Rime 引擎不會啟動，鍵盤只會一片空白。
3. 按提示到 Android 系統的「鍵盤／輸入法」設定啟用 Trime，並切換成目前輸入法。
4. 首次啟用會自動複製內建資料並部署，稍候（模擬器上約半分鐘）即可輸入。預設方案已是「梅惠客家話」，不用匯入設定、選方案或手動重新部署。

分詞、候選、詞頻與剩碼續選全部由 librime 處理。`meihui_hakka_trime_config.zip` 僅供已安裝其他 Trime 版本的人手動套用，整合 APK 使用者不需要它。

`meihui_hakka.table.txt` 是桌機 Rime 編譯驗證產物，不需要複製到手機。APK 已完成簽章與首次部署資料驗證；2026-12-04 在 Android 模擬器（kakvun）試過安裝、打字、長按與滑動，尚未在真手機測試。

主題與配色：`theme/build_theme.py` 生成，默認淡化薪典黑白灰（`SYNDICT` 表）。模擬器測試時無窗口模式要用 `-gpu host`，用 `swiftshader_indirect` 截圖會一片白。

引擎補丁：`patch_engine.sh`（apktool 解包→改→重打，可重複跑），之後跑 `repack.sh`。改了三處：長按彈出面板每排 5 個改 8 個；系統“選擇輸入法”框主標題“客文輸入法”、副標題“Rime引擎”（要改 `res/xml-v30/method.xml`，Android 11 起讀這份）；emoji 面板格寬改成最小 `single_width`、按內容加寬（顏文字）。頂欄、符號頁、emoji 頁在 `theme/gboard_parts.py`。反編譯看到的 `LANGUAGE_SWITCH` 條件是反的：實測不寫 `select` 才彈選擇框，`.last` 切回上一個。

### 包名（2026-12-05）

patch_engine.sh 把應用 ID 從 `com.osfans.trime` 換成 `com.syndict.kewen`，和手機上任何版本的同文（Trime）並存，不會再報“簽名不一致／應用未安裝”。
類名沒動（輸入法服務仍是 `com.osfans.trime.ime.core.TrimeInputMethodService`），資料目錄變成 `Android/data/com.syndict.kewen/files/rime`。
裝過 12-05 以前本站版本的人要當新應用裝，舊的手動卸載。
