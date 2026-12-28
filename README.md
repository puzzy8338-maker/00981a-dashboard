# 00981A 持股追蹤與進階數據分析｜GitHub Pages V1

合併原本的兩套 Google Colab：`統一00981A.ipynb` 與 `00981A進階數據分析.ipynb`。

## 首次部署（建議全新 repository）

1. 在 GitHub 建立 repository，建議命名 `00981a-dashboard`，使用 `main` 分支。若採用 public，**整個 repo（包含原始 Excel 及股價快取）均可公開讀取**；請自行確認公開資料授權。
2. 將 ZIP 解壓後內層所有檔案上傳至 repo 根目錄，**包含隱藏的 `.github/workflows/update.yml`**。建議用 Git CLI 或 GitHub Desktop 上傳，以免漏掉 295 份資料和 workflow：

   ```bash
   cd 00981a-dashboard
   git init -b main
   git add .
   git commit -m "Initial 00981A dashboard and historical backup"
   git remote add origin https://github.com/<你的帳號>/00981a-dashboard.git
   git push -u origin main
   ```

3. GitHub repo → **Settings → Pages → Build and deployment → Source → GitHub Actions**。
4. Repo → Actions → Update 00981A dashboard → Run workflow（先選 `main`；初次建議勾選 price_backfill）。因第一次 push 可能在 Pages 尚未啟用前觸發，如果 deploy 失敗，設定 Pages 後重新執行整個 workflow。
5. 若 GitHub 組織設定限制 workflow commit，Repo → Settings → Actions → General 確認允許 GitHub Actions 及該 workflow 所需寫入權限。
6. 完成後，網址通常為 `https://<你的帳號>.github.io/00981a-dashboard/`。實際以 Settings → Pages 的網址為準。

## 歷史資料部署

2026/12/26 上傳的附件內 295 份 Excel 與 Google Drive 備份逐位元核對完全一致。首次 Actions 執行時，`scripts/bootstrap.py` 將分包原檔還原至 archive/portfolio 及 archive/price_cache，驗證 SHA-256 並匯入股價；確認完成後移除分包，以免重複儲存。首次 push 快速部署既有資料，外部補抓由後續手動執行或日常排程負責。

## 自動更新

- 台灣週一至週五 16:50 = UTC 08:50，cron `50 8 * * 1-5`。
- GitHub 排程可能延遲；節假日沒有新公告就保留資料，不憑空新增交易日。若當日 16:50 官網尚未公告，下次更新或手動 Run workflow 再直接檢查。
- 內建完整 Drive 歷史清單及已備份 Excel（2025/10/17–2026/12/24）。共 295 份檔案、289 個公告日，包含 6 個同日副本。
- 初始股價資料亦來自原 Colab 的 Google Drive 快取：87 份較完整的個股歷史區間 CSV ＋ 245 份日價 CSV，整合為 21,289 筆不重複收盤價（2025/10/17–2026/10/21）。早期重疊的區間快取未重複打包。所需持股及相鄰日比較價格已涵蓋 12,304 / 14,996 筆（82.05%）；2026/10/21 後等缺價區間待 Actions 下載。
- 每次更新直接開啟 [統一投信 00981A 官網](https://www.ezmoney.com.tw/ETF/Fund/Info?fundCode=49YTW)，選取基金投資組合與「匯出XLSX檔」，以公告日期及工作簿內日期驗證後備份至 GitHub。已存在的當日有效檔不重複下載；手動勾選 refresh_recent 可複驗同日修訂。Google Drive 僅供選擇性歷史回補（手動勾選 sync_drive_history），並非日常更新資料來源。
- 同日不同版本原檔全保留；網站優先採無 `(n)` 的檔名。下載先驗證 XLSX 內容和日期，再以原子替換寫入；失敗不會覆蓋原有有效檔。
- 若 Google 公開資料夾 HTML 改版或截斷，舊 manifest 仍可正常保留；推薦設定下方 Google Drive API key（可用分頁完整列出）。公開 HTML listing 可能被 Google 限流或回傳不完整，網站狀態頁會顯示最近成功檢查時間。

### 可選 Secrets

Repo → Settings → Secrets and variables → Actions → New repository secret：

- `GOOGLE_DRIVE_API_KEY`：Google Cloud 啟用 Drive API 後建立的 API key，用於列出公開資料夾，讓清單更新不依賴 HTML 改版。請限制 key 僅用於 Google Drive API。
- `FINMIND_TOKEN`：FinMind API 免費 token（非必須），建議初次補歷史資料時設定。Token 只由 Actions 使用，**不放進 GitHub Pages、程式碼或 JSON**。

選擇性 Drive 歷史回補未設定 Drive API key 時使用公開資料夾與 gdown 備援；不影響每日官網下載。未設定 FinMind token 時仍嘗試公開 API，並使用 TWSE/TPEX 市場每日收盤資料與 Yahoo Finance 未還原收盤價備援。所有收盤價依日期和代碼保存、缺值留空。第一次可手動多執行數次 price_backfill；日常有請求與時間上限，不會無限重跑。只有資料缺漏才補抓；已存在價格快取不需要逐日重下。

## 網頁功能

- 「淨值、市價與調整後現金權重」整合股票權重走勢及流通在外單位數變化長條圖，單一 Plotly 圖表共用日期軸。
- 台指期貨口數與加權股價指數（TAIEX 現貨收盤點數）雙 Y 軸；TWSE 月歷史資料為主，FinMind / Yahoo ^TWII 為備援；獨立增量快取，缺值不插補。
- 股票權重直接取原始 Excel 摘要中「股票」列的權重（不是加總個股），摘要、區間表格及 Excel 皆保留。

- **每日比較**：任意兩公告日、ETF 摘要、股票股數／權重變化、收盤價、估算差額金額；增加／減少／無變化分頁；期貨換月同代號合計。
- **進階數據**：淨值與現金權重雙軸、流通在外單位數變化、台指期貨總口數、各股持股比重及股數與收盤價雙軸。可選日期、股票、互動縮放、顯示／隱藏曲線。保留原 Colab 權重圖的股數 >10,000 篩選，可取消。
- **Excel**：可匯出任意比較日組合的三張表（股數比較、ETF 摘要、期貨比較）及歷史區間資料（每日指標、持股明細、期貨明細）；圖表改在網頁互動顯示，不把靜態 PNG 嵌入 Excel。
- **資料狀態**：原檔備份、解析錯誤、同日備份、價格覆蓋率、最近更新狀態。網站不宣稱缺少公告的日期一定是交易日或缺漏。
- 現金權重沿用原指定公式：`(現金金額－期貨名目本金) / 淨資產 × 100`。另外提供公告原現金權重欄位，兩者不混用。百分比差異用百分點表示。
- 股數變化 × 目標日收盤價為估計值，不能視為實際成交金額。未取得價格不填 0。

## 專案結構

```text
.github/workflows/update.yml  自動更新、commit、Pages 部署
archive/portfolio/           Google Drive 原始 Excel 完整備份
archive/price_cache/         原 Colab 股價快取（較完整區間 CSV、日價 CSV）
data/drive_manifest.json      初始歷史檔案清單
data/prices.json              收盤價持久化快取
scripts/sync_drive.py         增量抓取及原檔驗證
scripts/portfolio.py          Excel 格式解析
scripts/import_price_cache.py 原有股價 CSV 匯入
scripts/prices.py             收盤價增量補抓
scripts/index_prices.py       加權指數收盤增量快取
scripts/build.py              靜態 JSON 產生
site/                         網站
tests/                        驗證測試
```

## 本機驗證

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/build.py
python -m http.server 8000 -d site
```

開啟 http://localhost:8000 。不要使用 file:// 直接打開 index.html，因為瀏覽器可能擋住 fetch JSON。Plotly 及 Excel 匯出套件使用 CDN，若網路封鎖 CDN，表格仍可呈現，互動圖表或 Excel 匯出受限。

若需要手動補價：`python scripts/build.py --index-only`、`python scripts/prices.py --max-requests 240 --seconds 650`、`python scripts/build.py`。

部署後即以 GitHub Actions 產生資料和 Pages 靜態發布，前端瀏覽不執行 Python，亦不直接呼叫 Google Drive 或 FinMind。
