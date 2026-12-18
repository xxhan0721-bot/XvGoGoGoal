# XvGoGoGoal 全自动云端足球量化 App

基于 **GitHub Pages + GitHub Actions + The Odds API + Gemini 2.5 Flash + Dixon-Coles 量化引擎** 构建，0 服务器成本，手机桌面图标打开即自动同步最新精选、盘口与月度记账。

## 5 分钟上线步骤

1. **新建仓库**：在 GitHub 新建一个公开仓库（例如 `XvGoGoGoal`）。
2. **上传文件**：将本压缩包解压后的全部文件（含隐藏目录 `.github/workflows/`）上传到仓库根目录。
3. **配置两个免费密钥（Secrets）**：
   - 进入仓库 `Settings → Secrets and variables → Actions → New repository secret`
   - 新增 `ODDS_API_KEY`：去 https://the-odds-api.com/#get-access 免费领取（500 次/月）
   - 新增 `GEMINI_API_KEY`：去 https://aistudio.google.com/ 免费领取
4. **开启 GitHub Pages**：
   - 进入 `Settings → Pages`，Source 选 `Deploy from a branch`，Branch 选 `main` / `/ (root)`，点击 Save。
   - 等待 1 分钟，获得你的专属手机 App 网址：`https://<你的用户名>.github.io/XvGoGoGoal/`
5. **添加到手机桌面**：
   - iPhone 用 Safari 打开该网址 → 点底部分享按钮 → **添加到主屏幕**。

## 全自动运行节奏（北京时间）
- **每天 18:00**：自动拉取主流实时赔率 + Gemini 联网评估伤停与 xG + Python 跑 Dixon-Coles / 0.40 熔断 / 1/4 凯利，自动更新 `daily_picks.json`（工作日 1-2 场，周末 3-4 场）。
- **每天 08:00**：自动抓取完场比分，按 **100 元/手**（熔断 50 元/手）诚实结算并写入 `ledger.json`。
- **每周日 08:00**：统计同联赛非红牌噪音样本（满 8 场且残差 ≥ 0.35 球时），按 25% 阻尼自动校准 `calibration.json`，App 与云端引擎自动生效。
- 也可以随时进入仓库 `Actions` 页面，手动点 **Run workflow** 立即触发一次更新。
