# MHTML Archive Organizer

Sort saved `.mht` and `.mhtml` pages into `YYYY-MM` folders using the page's `publish_time` marker. A PDF or `.url.txt` file with the same base name follows its page. Pages with no readable date go into `unknown-date`. The date probe checks the first 1 MiB of each archive and recognizes ISO and Chinese dates.

Requires Python 3.10 or newer. Run from this directory with a source directory and a new destination whose parent exists.

```sh
python organize_archive.py archives organized
python organize_archive.py archives organized --apply
```

The first command shows the plan as JSON. `--apply` copies the files into the new directory and writes `index.json`. Existing sources and destinations are preserved. Review an existing output before choosing a new destination for the next run.

## 繁體中文

依網頁的 `publish_time` 標記，把已存的 `.mht` 或 `.mhtml` 網頁整理到 `YYYY-MM` 資料夾。相同檔名的 PDF 或 `.url.txt` 會跟著網頁一起整理。讀不到日期的網頁放進 `unknown-date`。程式讀取檔案開頭 1 MiB，支援 ISO 與中文日期格式。

需要 Python 3.10 或更新版本。在這個目錄執行上方指令，將 `archives` 換成來源目錄，將 `organized` 換成尚未建立的目的目錄名稱。目的目錄的上層必須已存在。

第一條指令以 JSON 預覽整理計畫。加上 `--apply` 才會複製檔案並寫入 `index.json`，來源檔案與既有資料夾會保留。

## Verification / 驗證

```sh
python -m unittest discover -s tests -v
```

The tests use generated offline fixtures. 測試使用離線生成的合成檔案。
