# 0050 監控系統

台股 0050 的 v2 進場規則回測，加上每晚自動掃描、產生決策儀表板信件。

## 選擇你的版本

| 系統 | 每晚掃描入口 | 安裝說明 |
|---|---|---|
| Windows | `windows\run_monitor.bat` | [windows/WINDOWS_SETUP.md](windows/WINDOWS_SETUP.md) |
| macOS | `mac/run_monitor.sh` | [mac/MAC_SETUP.md](mac/MAC_SETUP.md) |

兩個版本共用同一套程式和資料，只有啟動腳本和排程提示詞不同。

## 資料夾內容

| 路徑 | 用途 |
|---|---|
| `scripts/` | 全部程式；`scripts/vendor/` 是隨附的 xlrd 套件，不用另外安裝 |
| `data/` | 凍結的研究資料，報告和回歸檢查都用它，**不要修改** |
| `data_live/` | 每晚掃描用的資料，會自動更新 |
| `scans/` | 掃描結果（`latest_email.json`、`email_log.csv`），第一次執行時產生，不進 git |
| `results.json`、`results_v2.json` | v1、v2 回測結果 |
| `01_backtest.html`、`02_backtest_v2.html`、`02_backtest_v2.pdf` | 報告 |
| `requirements.txt` | Python 套件版本（Python 3.11 以上） |

## 注意事項

- `data/` 是報告的依據，每晚掃描不會改到它；掃描只寫 `data_live/` 和 `scans/`。
- 資料來源：報告的大盤 P/B 用證交所月報（`data/twse_pb/`）；每晚掃描的 P/B 用凱基（`data_live/kgi_pb.json`），
  融資維持率以玩股網為主，玩股網還沒更新的日子用凱基補上。
- `data_live/` 每晚都會變動。各台電腦各自更新即可，不需要 commit 回 GitHub；
  如果要 `git pull` 更新程式時遇到衝突，先執行 `git checkout -- data_live` 再 pull。
- 報告頁面需要連網才能載入 Tailwind 樣式。
