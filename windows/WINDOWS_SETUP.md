# 0050 監控系統：Windows 安裝說明

這份說明寫給 Windows 上的 Claude（或你自己）照著做，用來在一台**新的** Windows 電腦上安裝。
原本在 `C:\Users\<你>\claude回測` 跑的那套可以繼續用，不需要重裝。

下面以專案放在 `%USERPROFILE%\backtest` 為例；放在別處也可以，但之後的路徑都要跟著改。
指令都在「命令提示字元」（cmd）裡執行。

## 第 1 步：取得專案

需要先安裝 Git for Windows（https://git-scm.com/download/win）。

```bat
cd /d %USERPROFILE%
```

```bat
git clone https://github.com/tony033199/backtest.git
```

## 第 2 步：安裝 Python 與套件

1. 從 python.org 安裝 Python 3.11 或更新版本，安裝時勾選「Add python.exe to PATH」。
   用 `python --version` 確認。
2. 在專案資料夾建立虛擬環境並安裝套件：

```bat
cd /d %USERPROFILE%\backtest
```

```bat
python -m venv .venv
```

```bat
.venv\Scripts\pip install -r requirements.txt
```

## 第 3 步：確認結果和原本的 Windows 一致

用凍結資料重跑一次 v2 回測：

```bat
.venv\Scripts\python -I -W ignore scripts\05_run_event_study_v2.py data scripts\vendor results.json %TEMP%\check_v2.json
```

輸出的第一行應該是 `regression {'tier1': True, 'tier2': True, 'tier3': True}`。

最後一行 `latest` 的數值應該是：
- `bias` 約 0.0394
- `pb_rank3` 約 0.7897
- `pb_z3` 約 0.8316
- `mr` 152.139
- 三個 tier 都是 False

## 第 4 步：手動跑一次每晚掃描

```bat
%USERPROFILE%\backtest\windows\run_monitor.bat
```

會印出信件主旨和決策儀表板，並寫入 `scans\latest_email.json`。

## 第 5 步：在 Windows 的 Claude app 建立排程

先確認 Claude app 已連接 Gmail（Connectors 設定），並且系統時區是台北時間。
排程時間用 20:00（cron `0 20 * * *`）。如果同時有 Mac 互為備援，保留第 0 步；只有一台電腦的話，刪掉第 0 步。

工作資料夾設為 `%USERPROFILE%\backtest`。把 `<你的Gmail>` 換成收信地址。

```text
執行 0050 每晚監控，只做以下步驟，不要修改任何程式或資料，也不要加入自己的分析。

0.（防重複寄信）用 Gmail connector 的 search_threads 查詢：
   in:sent to:<你的Gmail> after:今天日期(YYYY/MM/DD) "決策儀表板"
   如果今天已經寄過，只回報「今日已由另一台電腦寄出」並結束。

1. 執行專案資料夾裡的 windows\run_monitor.bat（在 Bash 裡用：cmd //c "windows\\run_monitor.bat"）。

2. 用 Read 讀取專案資料夾的 scans\latest_email.json，取得 run_at、status、subject、body。

3. 用 Gmail connector 的 send_message 寄出一封信，每次執行只寄一封，不要重複寄：
- to: <你的Gmail>
- subject: JSON 的 subject，一字不改
- body: JSON 的 body，一字不改，純文字，不用 Markdown，也不要傳 htmlBody

4. status 為 failed 時同樣寄出，內容仍用 JSON 的 subject 與 body。

5. 如果步驟 1 沒有產生今天的 JSON（run_at 的日期不是今天），改寄一封信，subject 為「[0050監控] 掃描失敗，請檢查 (今天日期)」，body 寫上步驟 1 的錯誤訊息。

6. 如果 send_message 回報失敗，不要重試寄信，改用 create_draft 以相同的 to、subject、body 建立草稿。

7. 最後只回報一行：寄出（或建立草稿）的信件主旨。
```

建好後按一次「立即執行」，批准權限，並確認收件匣收到信。

## 第 6 步：讓電腦在排程時間醒著

- 排程跑在本機上，執行時電腦要開機，Claude app 要開著。
- 到「設定 → 系統 → 電源」把睡眠時間調長，或設為「永不」。

## 選用：重建報告與 PDF

```bat
.venv\Scripts\python -I -W ignore scripts\05_run_event_study_v2.py data scripts\vendor results.json results_v2.json
```

```bat
.venv\Scripts\python -I scripts\06_build_html_v2.py results_v2.json scripts 02_backtest_v2.html
```

```bat
"C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --no-pdf-header-footer --run-all-compositor-stages-before-draw --virtual-time-budget=20000 --print-to-pdf="%CD%\02_backtest_v2.pdf" "file:///%CD:\=/%/02_backtest_v2.html"
```
