# Failed to fetch — 初步排查（仅定位，不修复）

## 结论（最可能位置）

1. **前端 API 地址配置不一致（`localhost` 与 `127.0.0.1` 混用）**
   - 例如：
     - `FrontEnd/LoginView.vue` 使用 `http://localhost:8000`
     - `FrontEnd/HomeView.vue` 使用 `http://127.0.0.1:8000`
     - `FrontEnd/admin/DashboardView.vue` 使用 `http://127.0.0.1:8000`
     - 其他页面很多仍是 `http://localhost:8000`
   - 这会导致：某些页面正常，某些页面在浏览器里出现 `Failed to fetch`（特别在不同域名/IP访问时更明显）。

2. **后端监听地址为 `127.0.0.1`，只允许本机访问**
   - `BackEnd/start_backend.bat` 里固定 `--host 127.0.0.1`。
   - 如果前端不是同一台机器同一浏览器环境访问，或通过局域网IP/域名访问，就可能触发 `Failed to fetch`。

3. **后端启动日志显示端口冲突（服务可能间歇不可用）**
   - `BackEnd/nssm_err.log` 多次出现 `WinError 10048`（8000端口被占用，启动失败）。
   - 当后端未正常监听时，前端 fetch 会直接报 `Failed to fetch`。

4. **CORS 中间件重复添加，且存在高风险配置组合**
   - `BackEnd/main.py` 连续添加了两次 `CORSMiddleware`。
   - 第二次配置使用 `allow_origins=["*"]` + `allow_credentials=True`，存在跨域行为不稳定风险。
   - 在某些请求（尤其带 `Authorization` 或预检请求）下，可能表现为前端 `Failed to fetch`。

5. **历史请求路径不一致迹象（`/token` vs `/auth/token`）**
   - `BackEnd/nssm_out.log` 里有 `POST /token 404 Not Found`。
   - 当前前端登录是 `/auth/token`。如果某处旧代码或旧构建仍在调 `/token`，登录流程会失败。

## 建议你先重点确认（不改代码）

1. 复现时在浏览器 Network 看失败请求的完整 URL（是不是有时 `localhost` 有时 `127.0.0.1`）。
2. 复现当下确认后端进程是否真的监听 8000（排除 WinError 10048 导致的间歇宕掉）。
3. 记录失败请求是哪个页面触发，对照对应页面里的 `API_BASE`。
4. 若只在部分同事电脑出现，优先怀疑“后端只绑定 127.0.0.1 + 前端访问方式不同”。

> 以上为定位与可能性清单，尚未修改任何业务逻辑或接口实现。
