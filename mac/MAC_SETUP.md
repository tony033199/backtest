# 0050 監控系統：Mac 安裝說明

這份說明寫給 Mac 上的 Claude（或你自己）照著做。下面以專案放在 `~/backtest` 為例；放在別處也可以，但之後的路徑都要跟著改。

## 第 1 步：取得專案

```bash
cd ~
```

```bash
git clone https://github.com/tony033199/backtest.git
```

## 第 2 步：安裝 Python 與套件

1. 確認有 Python 3.11 或更新版本：`python3 --version`。沒有的話，從 python.org 安裝，或用 Homebrew 執行 `brew install python`。
2. 在專案資料夾建立虛擬環境並安裝套件：

```bash
cd ~/backtest
```

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
chmod +x mac/run_monitor.sh
```

## 第 3 步：確認結果和 Windows 一致

用凍結資料重跑一次 v2 回測，確認 Mac 上的計算和 Windows 完全相同：

```bash
.venv/bin/python -I -W ignore scripts/05_run_event_study_v2.py data scripts/vendor results.json /tmp/check_v2.json | sed -n '1p;$p'
```

第一行應該是 `regression {'tier1': True, 'tier2': True, 'tier3': True}`。

最後一行 `latest` 的數值應該是：
- `bias` 約 0.0394
- `pb_rank3` 約 0.7897
- `pb_z3` 約 0.8316
- `mr` 152.139
- 三個 tier 都是 False

## 第 4 步：手動跑一次每晚掃描

```bash
~/backtest/mac/run_monitor.sh
```

會印出信件主旨和決策儀表板，並寫入 `scans/latest_email.json`。最近交易日的讀數，應該和 Windows 當天寄出的信相同。

## 第 5 步：在 Mac 的 Claude app 建立排程

先確認 Mac 的 Claude app 已連接 Gmail（Connectors 設定），並且系統時區是台北時間。

### 兩台的分工，二選一

- **A. Mac 取代 Windows：** 在 Windows 的 Claude app 停用排程 `0050-nightly-monitor`，Mac 用 20:00（cron `0 20 * * *`）。
- **B. 兩台互為備援：** 兩台都保留排程，Mac 用 20:30（cron `30 20 * * *`）。兩台的提示詞都要有下面的「防重複寄信」步驟，Windows 那份也要同步更新。

### 排程提示詞（Mac 版）

工作資料夾設為 `~/backtest`。把 `<你的Gmail>` 換成收信地址。使用 A 的話，刪掉第 0 步。

```text
執行 0050 每晚監控，只做以下步驟，不要修改任何程式或資料，也不要加入自己的分析。

0.（防重複寄信）用 Gmail connector 的 search_threads 查詢：
   in:sent to:<你的Gmail> after:今天日期(YYYY/MM/DD) "決策儀表板"
   如果今天已經寄過，只回報「今日已由另一台電腦寄出」並結束。

1. 用 Bash 執行：~/backtest/mac/run_monitor.sh

2. 用 Read 讀取 ~/backtest/scans/latest_email.json，取得 run_at、status、subject、body。

3. 用 Gmail connector 的 send_message 寄出一封信，每次執行只寄一封，不要重複寄：
- to: <你的Gmail>
- subject: JSON 的 subject，一字不改
- body: JSON 的 body，一字不改，純文字，不用 Markdown，也不要傳 htmlBody

4. status 為 failed 時同樣寄出，內容仍用 JSON 的 subject 與 body。

5. 如果步驟 1 沒有產生今天的 JSON（run_at 的日期不是今天），改寄一封信，subject 為「[0050監控] 掃描失敗，請檢查 (今天日期)」，body 寫上步驟 1 的錯誤訊息。

6. 如果 send_message 回報失敗，不要重試寄信，改用 create_draft 以相同的 to、subject、body 建立草稿。

7. 最後只回報一行：寄出（或建立草稿）的信件主旨。
```

建好後按一次「立即執行」，批准 Bash 和 Gmail 的權限，並確認收件匣收到信。之後每晚就不會再詢問權限。

## 第 6 步：讓 Mac 在排程時間醒著

- 排程跑在 Mac 本機上，執行時 Mac 要開機，Claude app 要開著。
- MacBook 闔上蓋子會睡眠；睡眠時排程不會執行，等下次喚醒、打開 app 才補跑。
- 可以在「系統設定 → 電池／能源」裡調整睡眠，或用 `sudo pmset repeat wake MTWRFSU 19:55:00` 讓它每天 19:55 自動喚醒。喚醒設定需要管理員權限，請自己執行。
- Remote Control 只是遙控，不能代替開機。

## 選用：重建報告與 PDF

```bash
.venv/bin/python -I -W ignore scripts/05_run_event_study_v2.py data scripts/vendor results.json results_v2.json
```

```bash
.venv/bin/python -I scripts/06_build_html_v2.py results_v2.json scripts 02_backtest_v2.html
```

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --run-all-compositor-stages-before-draw --virtual-time-budget=20000 --print-to-pdf="$HOME/backtest/02_backtest_v2.pdf" "file://$HOME/backtest/02_backtest_v2.html"
```
