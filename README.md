# nio-mate

自托管的蔚来车况监控、补能成本分析与智驾行程统计工具，设计参考 TeslaMate。

## 核心功能

1. 实时车况与用车成本总览。显示实时电量、表显续航、动态续航、总里程、车内外温度、空调状态、四轮胎压、门窗锁车状态、守卫模式和静置掉电估算。按本月、近 3 个月、近 6 个月、全部或指定月份核算单位公里成本、换电与加电总费用、区间行驶里程和百公里电耗，并将百公里电耗与月均车外气温绘制在同一张双轴图中。
2. NOP+ 智驾与行程足迹。汇总累计智驾里程、零接管行程次数以及急加速、急减速和急转弯次数。主图用柱状展示每月智驾里程，用折线展示每月智驾占比，悬停时对存在拆分数据的月份显示高速领航与城区领航明细。行程页汇总已点亮城市和单次行程记录，支持按月份、城市和 50 公里以上长途筛选。
3. 换电习惯与订单账本。统计常去换电站前五名、平均换电间隔里程和 24 小时换电时段分布，点击站点可筛选下方订单。支持手动记账、下载 CSV 模板以及按 `order_no` 去重的 CSV 批量导入。
4. 三种数据接入方式。空库首次启动默认不写入数据，需要体验时可在数据同步页面加载 90 天演示数据。用户也可以手动录入或导入 CSV，或者在网页中上传 `.har` 抓包文件，提取车况、订单和行程月报接口及 Bearer Token，由 APScheduler 在后台定时同步。

## 界面预览

### 用车总览

![用车总览](docs/images/dashboard-overview.png)

### 百公里电耗与月均气温

![百公里电耗与平均气温](docs/images/dashboard-energy.png)

### NOP+ 智驾与驾驶平顺度

![NOP+ 智驾与驾驶行为](docs/images/drives-nop.png)

### 换电习惯与订单账本

![换电分析与账本](docs/images/orders-habits.png)

## 快速开始

### 使用 Docker Compose 部署

需要安装 Docker Desktop，或在 Linux、群晖、飞牛 NAS 上安装 Docker Engine 与 Docker Compose v2。

复制默认配置并启动前后端容器。默认配置使用单文件 SQLite，数据保存在 `./data/` 目录。

```bash
cp .env.example .env
docker compose up -d --build
```

启动后在浏览器打开 `http://localhost:8080`。如果部署在局域网 NAS 上，将 `localhost` 替换为 NAS 的局域网 IP。

#### 环境变量

| 变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite+aiosqlite:////app/data/nio_mate.db` | 数据库连接地址，默认写入宿主机 `./data/` 目录中的 SQLite 文件 |
| `AUTO_SEED_DEMO` | `false` | 空库首次启动时是否自动写入 90 天演示数据，默认关闭，可在数据同步页手动加载 |
| `ENABLE_SCHEDULER` | `true` | 是否开启后台 APScheduler 定时同步任务 |
| `CORS_ORIGINS` | `http://localhost:8080,...` | 允许访问接口的前端源地址 |

#### 常用运维与备份命令

```bash
# 查看容器状态
docker compose ps

# 查看后端或前端日志
docker compose logs -f backend
docker compose logs -f frontend

# 拉取代码并重建容器
git pull && docker compose up -d --build

# 备份 SQLite 数据库
cp ./data/nio_mate.db ./data/nio_mate.backup.db

# 停止并移除容器，保留 ./data 中的数据
docker compose down
```

如需改用 PostgreSQL，取消 `docker-compose.yml` 底部 `postgres` 服务的注释，将 `.env` 中的 `DATABASE_URL` 改为 `postgresql+asyncpg://nio:nio_password@postgres:5432/nio_mate`，并在 `backend/Dockerfile` 中将安装命令改为 `pip install --no-cache-dir ".[postgres]"`，然后重新执行 `docker compose up -d --build`。

### 本地开发启动

启动后端服务，监听 8000 端口。

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

运行后端测试。

```bash
pytest -v
```

启动前端开发服务器，访问 `http://localhost:5173`。Vite 开发配置会将 `/api` 请求代理到 `http://127.0.0.1:8000`。

```bash
cd frontend
npm install
npm run dev
```

## 使用 Quantumult X 抓包并导入数据

开启自动同步前只需抓包一次并导出 `.har` 文件。下文以 iOS 上的 Quantumult X 为例说明完整流程，其他支持导出 `.har` 的工具如 Reqable、Charles、Stream 操作思路一致。

### 第一步 安装并信任 MitM 证书

未启用 HTTPS 解密时无法读取请求头中的 Token 和响应体。

1. 打开 Quantumult X，点击右下角设置图标，进入 MitM 页面。
2. 点击生成证书，再点击配置证书下载描述文件。
3. 打开 iOS 系统设置，进入已下载描述文件并完成安装。
4. 返回系统设置，依次进入通用、关于本机、证书信任设置，打开 Quantumult X 证书的完全信任开关。
5. 回到 Quantumult X 的 MitM 页面，打开顶部的 MitM 总开关。

### 第二步 配置主机名并开启数据抓取

1. 在 Quantumult X 设置页中进入工具与分析，再进入数据抓取。
2. 在下方的 MitM 额外主机名区域点击添加，填入 `*.nio.com`。如果列表中已经存在 `*`，可以跳过这一步。
3. 点击右上角抓包图标开启 HTTP 数据抓取，并确认 Quantumult X 顶部主开关处于开启状态。抓包时不需要连接外部代理节点，保持直连即可。

### 第三步 在蔚来 App 中刷新 3 个页面

保持 Quantumult X 抓包开启，打开蔚来 App 依次访问以下 3 个页面，确保每页数据完全加载后再切换下一页。

| 蔚来 App 页面 | 触发的接口 | 导入到 nio-mate 的数据 |
| :--- | :--- | :--- |
| 爱车页下拉刷新 | `icar.nio.com` 车况状态与车辆列表接口 | 实时电量、续航、总里程、胎压、车内外温度、车辆型号与外观图 |
| 爱车页进入我的行程并等待加载 | `gateway-front-external.nio.com` 月度行程接口 | 自动回溯最多 36 个月历史里程、百公里电耗、月均气温、NOP+ 智驾月报与单次行程足迹 |
| 我的页面进入我的订单，打开换电或服务订单列表 | `gateway-front-external.nio.com` 分页订单接口 | 历史换电与加电账单明细，同时保存订单同步接口供后续增量拉取 |

### 第四步 导出 .har 文件并关闭抓包

1. 返回 Quantumult X 的数据抓取页面，先点击右上角关闭 HTTP 数据抓取开关，避免后台持续耗电和占用存储空间。
2. 在刚刚生成的抓包记录上向左滑动，点击红色 `har` 图标导出 `.har` 文件，通过隔空投送或文件应用传到部署或访问 nio-mate 的设备。

### 第五步 导入 nio-mate 并完成收尾

1. 打开 nio-mate 的数据同步页面，点击 "选择 .har 文件自动配置" 上传刚才导出的文件。后端会在内存中提取接口与凭证、导入 HAR 中的离线订单，并自动回溯历史行程与月度报告，原始 `.har` 文件不会落盘。
2. 导入完成后，在下方接口重放配置区点击 "立即拉取车况里程" 和 "立即拉取换电订单"，确认实时车况与最新订单都能正常拉取。
3. 如需后台自动更新，勾选 "启用后台自动定时同步"，保持较低频次如白天 60 分钟与夜间 120 分钟，点击 "保存配置"。
4. 立即删除电脑和手机上的原始 `.har` 文件，并在 Quantumult X 数据抓取页清理该条历史记录。

<details>
<summary>备选方式：手动填写接口 URL 与 Token</summary>

如果不方便导出 `.har` 文件，可以在抓包工具中找到以下两条请求，复制完整 URL 和请求头 `Authorization: Bearer <token>` 中的 Token，粘贴到数据同步页面的表单中保存。注意保持 URL 参数顺序完全不变，否则接口签名 `sign` 会失效。

- 车辆状态接口：`GET https://icar.nio.com/api/2/rvs/vehicle/<vehicle_id>/status?...&sign=...`
- 换电订单接口：`POST https://gateway-front-external.nio.com/...`

手动配置目前仅同步实时车况与换电订单。如果需要回溯历史里程、百公里电耗和 NOP+ 智驾月报，请使用 `.har` 导入方式。

</details>

### 常见问题排查

1. 导入提示未找到车辆状态或换电订单接口。检查 iOS 系统证书信任设置是否已打开、Quantumult X 的 MitM 总开关是否已开启，以及 MitM 额外主机名中是否包含 `*.nio.com` 或 `*`。
2. 导入后有车况和换电订单，但百公里电耗趋势和智驾页为空。抓包时漏刷了蔚来 App 的我的行程页面，未捕获 `journey_merge/month_journeys`。只需重新开启抓包，打开我的行程页后导出 `.har` 再上传一次，已有数据会自动去重。
3. 导入成功后首页还没出现实时车况，或不会定时自动更新。导入 `.har` 默认不自动开启定时任务，也未主动拉取实时车况，需要在数据同步页点击一次 "立即拉取车况里程"，并勾选 "启用后台自动定时同步" 后保存配置。
4. 同步日志提示 `token_expired` 或 `sign_expired`。单个 Token 通常可使用数周至数月，过期后按上述步骤重新抓包上传 `.har` 覆盖凭证即可，本地已缓存的历史行程、月报和订单不会丢失。

## 安全说明

- 从蔚来 App 提取的 `Bearer Token` 属于高权限会话凭证。nio-mate 仅发起只读请求，凭证仅保存在本地数据库，前端只展示脱敏后的状态。
- 仅在个人设备或内网 NAS 上部署。不要将服务直接暴露在公网，也不要将 `.env`、`data/` 或 `.har` 文件提交到公开仓库。
