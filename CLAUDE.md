# CLAUDE.md

本檔提供 Claude Code 在此專案工作時的指引。

## 專案概述

期末考專案：使用 `data/framingham.csv` 逐題完成作業（第 0 題為專案準備）。
各題程式放在 `scripts/`，報告放在 `reports/`；報告改版時另存新版號，不覆寫舊檔。
每一題的文字回答都寫在根目錄的 `answers.md`，依題號分節。
每一題要等所有檔案（程式、報告、`logs/執行紀錄.md`、`answers.md`）都 commit 完，**最後才加 tag**；不要先加 tag 再補 commit。

```bash
python scripts/q1_report.py                                          # 產生第 1 題報告
node scripts/q1_browser_test.mjs <報告路徑> <截圖資料夾>              # 瀏覽器操作測試
```

## 目錄結構

- `data/`：原始資料（唯讀）
- `QC/`：清理後的資料與品質檢查輸出
- `logs/執行紀錄.md`：每一題的執行紀錄

## 必須遵守的規則

1. **原始資料 `data/framingham.csv` 絕對不可修改**（不可覆寫、改名、刪除、轉換換行字元或重新存檔）。清理後的資料一律另存到 `QC/`。
2. **每一題完成後**，在 `logs/執行紀錄.md` 附加一筆紀錄，然後 commit。只能附加，不改寫舊紀錄。紀錄須包含：
   - 日期時間
   - 題號
   - 指令
   - 實際輸出
   - 結果
   - 未驗證事項
3. **程式註解與輸出訊息一律使用繁體中文。**
4. **不可編造數字。** 所有數字必須來自實際執行的輸出；沒有驗證過的內容要寫「未驗證」。

## 原始資料

- 檔案：`data/framingham.csv`
- 大小：191803 bytes
- SHA-256：`2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018`
- 換行字元：**只有 CR（`\r`），沒有 LF**，檔尾無換行。`wc -l` 會得到 0；讀檔時須能處理 CR 換行。
- 列數：1 列標題加 4240 列資料（由 CR 字元數 4240 推得）
- 缺失值：部分欄位以字串 `NA` 表示
- 欄位（依標題列）：`male, age, education, currentSmoker, cigsPerDay, BPMeds, prevalentStroke, prevalentHyp, diabetes, totChol, sysBP, diaBP, BMI, heartRate, glucose, TenYearCHD`

每次處理資料後，用下列指令確認原始檔未被更動，結果應與上方 SHA-256 相同：

```bash
sha256sum data/framingham.csv
```

## 環境

- Windows 11；可用 PowerShell 與 Git Bash
- Python 3.15.3（套件安裝狀況：未驗證）
