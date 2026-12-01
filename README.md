# nio-mate

自托管的蔚来车况监控、补能成本分析与智驾行程统计工具，设计参考 TeslaMate。

## 核心功能

1. 实时车况与用车成本总览。显示实时电量、表显续航、动态续航、总里程、车内外温度、空调状态、四轮胎压、门窗锁车状态、守卫模式和静置掉电估算。按本月、近 3 个月、近 6 个月、全部或指定月份核算单位公里成本、换电与加电总费用、区间行驶里程和百公里电耗，并将百公里电耗与月均车外气温绘制在同一张双轴图中。
2. NOP+ 智驾与行程足迹。汇总累计智驾里程、零接管行程次数以及急加速、急减速和急转弯次数。主图用柱状展示每月智驾里程，用折线展示每月智驾占比，悬停时对存在拆分数据的月份显示高速领航与城区领航明细。行程页汇总已点亮城市和单次行程记录，支持按月份、城市和 50 公里以上长途筛选。
3. 换电习惯与订单账本。统计常去换电站前五名、平均换电间隔里程和 24 小时换电时段分布，点击站点可筛选下方订单。支持手动记账、下载 CSV 模板以及按 `order_no` 去重的 CSV 批量导入。
4. 三种数据接入方式。空库首次启动时加载演示数据，可在网页中清空或重置。用户也可以手动录入或导入 CSV，或者在网页中上传 Reqable、Charles 导出的 `.har` 文件，提取车况、订单和行程月报接口及 Bearer Token，由 APScheduler 在后台定时同步。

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
| `AUTO_SEED_DEMO` | `true` | 空库首次启动时是否写入 90 天演示数据 |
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

## 抓包获取 NIO Token 与接口地址

开启自动同步前需要在手机上抓包一次。推荐导出 `.har` 文件直接导入，不必手动复制请求头。

### 准备工作

以下两种抓包方式二选一。

- 纯手机端抓包。在 iOS 上安装 Reqable、Stream、Surge 或 Quantumult X，按应用引导安装自签 CA 证书，然后依次进入系统设置、通用、关于本机、证书信任设置并开启完全信任。
- 电脑代理配合手机抓包。在电脑上安装 Reqable 或 Charles，让手机与电脑连入同一 Wi-Fi，按工具说明设置 HTTP 代理并安装信任 CA 证书。

### 抓包与导入步骤

1. 在抓包工具中开启 HTTPS 解密。
2. 打开蔚来 App，进入爱车页面下拉刷新一次，触发 `icar.nio.com` 车况接口。再进入我的页面中的订单或换电订单列表刷新一次，触发 `gateway-front-external.nio.com` 订单接口。
3. 停止抓包并将记录导出为 `.har` 文件。如果要手动填写，从抓包记录中找到以下两条请求，并取出请求头 `Authorization: Bearer <token>` 中的 Token。
   - 车辆状态接口：`GET https://icar.nio.com/api/2/rvs/vehicle/<vehicle_id>/status?...&sign=...`
   - 换电订单接口：`POST https://gateway-front-external.nio.com/...`
4. 打开 nio-mate 的数据同步页面。点击 "选择 .har 文件自动配置" 上传文件，后端会在内存中解析出 URL 和 Token，不保存原始 `.har` 文件。如果选择手动粘贴，保持 URL 参数顺序不变，否则接口签名 `sign` 会失效。

单个 Token 通常可使用数周至数月。如果数据同步日志出现 `token_expired` 或 `sign_expired`，按上述步骤重新抓包更新。

## 安全说明

- 从蔚来 App 提取的 `Bearer Token` 属于高权限会话凭证。nio-mate 仅发起只读请求，凭证仅保存在本地数据库，前端只展示脱敏后的状态。
- 仅在个人设备或内网 NAS 上部署。不要将服务直接暴露在公网，也不要将 `.env`、`data/` 或 `.har` 文件提交到公开仓库。
