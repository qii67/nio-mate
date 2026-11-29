# nio-mate

自托管的蔚来（NIO）车辆补能成本与换电站比价分析平台，灵感源自 TeslaMate。

## 核心功能

1. **单位公里成本分析（原价 + 实付双口径）**
   - 自动结合车辆里程快照与订单总里程，计算任意时间区间内的 **实付元/km**、**原价元/km**、**换电券/权益累计节省金额**、**百公里电耗（kWh/100km）** 与月度趋势对比图。
2. **指定时间段最便宜换电站比价**
   - **历史实测比价**：按日期区间与每日时段（如夜间谷电 `22:00–06:00`、白天 `10:00–18:00`）聚合历史换电订单，按原价或实付单度电均价排行。
   - **分时电价规划**：选定计划换电时段与预计换入电量（支持跨午夜时段匹配），实时对比各站电费+服务费单价与预估单次费用。
3. **三轨数据接入（开箱即用）**
   - **内置 90 天演示数据**：首次启动自动加载，支持一键重置或清空。
   - **手动记账 & CSV 批量导入**：按 `order_no` 幂等去重，支持模板下载。
   - **NIO 私有 API 只读同步**：支持直接上传 Reqable/Charles 导出的 `.har` 文件自动提取 `icar.nio.com` 车况接口与换电订单接口及 Bearer Token，配合 APScheduler 后台自适应轮询。

## 快速开始

### 方式一：Docker Compose 一键自托管（推荐）

#### 1. 环境要求
- 已安装 Docker Desktop（macOS / Windows）或 Docker Engine + Docker Compose v2（Linux / 群晖 / 飞牛 NAS）。

#### 2. 初始化配置并启动
```bash
# 1) 复制环境变量模板（默认使用 SQLite，开箱即用，无需修改）
cp .env.example .env

# 2) 构建镜像并后台启动前后端两个容器
docker compose up -d --build
```

启动后在浏览器访问 `http://localhost:8080`（如部署在 NAS 上，访问 `http://<NAS的局域网IP>:8080`）。

#### 3. 常用环境变量（`.env`）
| 变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite+aiosqlite:////app/data/nio_mate.db` | 数据库地址（默认单文件 SQLite，持久化在宿主机 `./data/`） |
| `AUTO_SEED_DEMO` | `true` | 首次空库启动时是否自动加载 90 天演示数据（可在网页内随时一键清空） |
| `ENABLE_SCHEDULER` | `true` | 是否开启后台 APScheduler 定时拉取任务 |
| `CORS_ORIGINS` | `http://localhost:8080,...` | 允许跨域访问的前端地址 |

#### 4. 常用运维与数据备份命令
```bash
# 查看容器运行状态
docker compose ps

# 查看后端 / 前端实时日志
docker compose logs -f backend
docker compose logs -f frontend

# 拉取新代码后重新构建并更新
git pull && docker compose up -d --build

# 备份数据（SQLite 只需直接拷贝单文件）
cp ./data/nio_mate.db ./data/nio_mate.backup.db

# 停止并移除容器（./data 目录中的数据会保留）
docker compose down
```

> **进阶：切换为 PostgreSQL**
> 如需使用 PostgreSQL，取消 `docker-compose.yml` 底部的 `postgres` 服务注释，并在 `.env` 中将 `DATABASE_URL` 改为 `postgresql+asyncpg://nio:nio_password@postgres:5432/nio_mate`（同时在 `backend/Dockerfile` 中使用 `pip install --no-cache-dir ".[postgres]"`）后重新 `docker compose up -d --build`。

### 方式二：本地开发启动

#### 1. 启动后端（FastAPI）
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

运行后端测试：
```bash
pytest -v
```

#### 2. 启动前端（React + Vite）
```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`（Vite 已配置将 `/api` 自动代理到 `http://127.0.0.1:8000`）。

## 如何通过手机抓包获取 NIO Token 与接口 URL

如果你希望开启自动同步车辆总里程与换电订单，只需在手机上抓包一次，推荐使用 **导出 `.har` 文件一键导入**（最省事，无需手动复制 Header）。

### 准备工作（二选一）
- **方式 A：纯手机端抓包（iOS 推荐）**
  - 在 App Store 安装 **Reqable**、**Stream**（免费）、**Surge** 或 **Quantumult X**。
  - 按 App 引导安装并信任自签 CA 证书（iOS 需前往 `设置 → 通用 → 关于本机 → 证书信任设置` 开启完全信任）。
- **方式 B：电脑代理 + 手机连 Wi-Fi（iOS / Android 通用）**
  - 电脑安装 **Reqable**（免费、中文界面）或 **Charles**。
  - 手机与电脑连接同一 Wi-Fi，按工具引导在手机配置 HTTP 代理并安装信任 CA 证书。

### 抓包与导入步骤
1. 开启抓包工具的 **HTTPS 解密（MITM）**。
2. 打开蔚来 App：
   - 进入 **爱车** 页面下拉刷新一次（触发 `icar.nio.com` 车辆状态/总里程接口）。
   - 进入 **我的 → 订单 / 换电订单** 页面刷新一次（触发 `gateway-front-external.nio.com` 订单接口）。
3. 停止抓包，在工具里将记录 **导出为 `.har` 文件**（推荐），或手动找到以下两条请求：
   - 车辆状态：`GET https://icar.nio.com/api/2/rvs/vehicle/<vehicle_id>/status?...&sign=...`
   - 换电订单：`POST https://gateway-front-external.nio.com/...`
   - 请求头中的 `Authorization: Bearer <token>` 即为 Bearer Token。
4. 打开 `nio-mate` 网页的 **数据同步** 页面：
   - **推荐**：直接点击「选择 `.har` 文件自动配置」，系统会自动提取 URL 和 Token（原始 `.har` 文件仅在内存解析，不会落盘）。
   - **手动**：将完整 URL（**不要改动任何参数顺序，否则 `sign` 会失效**）和 Bearer Token 粘贴保存即可。

> **维护提示**：一个 Token 通常可稳定使用数周至数月；若「数据同步」页日志提示 `token_expired` 或 `sign_expired`，按上述步骤重新抓一次更新即可。

## 安全说明

- 蔚来 App 抓包提取的 `Bearer Token` 属于高权限会话凭证。`nio-mate` 仅执行**只读查询**，所有凭证仅保存在本地数据库且前端脱敏展示。
- 请务必仅部署在自己信任的本地设备或内网 NAS 上，切勿公网裸奔或将 `.env` / `data/` / `.har` 文件提交到公开仓库。