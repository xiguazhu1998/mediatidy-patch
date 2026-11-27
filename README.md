# MediaTidy 0.1.14 授权绕过（amd64 / arm64）

目标：`murongyun574/mediatidy:latest`（v0.1.14，2026-11-13 构建，Go 1.26 + garble 混淆 + 字符串加密）

## 原理

授权逻辑在 garble 混淆的 `mJaxtBlED72` 包里（arm64 为 `mKqc7c0iVEp`），核心是 ed25519 签名的远程许可证：

- 启动时读 `LICENSE_CODE` → 构造 manager → 远程 `verify`
- 失败即 `os.Exit(70)` / `runtime.block()`，端口都不监听
- 功能门禁走 `AuthorizeSession()` / `IsValid()` / `Authorize()`

无有效 license 时的行为：

| 场景 | 原版 | 补丁后 |
|---|---|---|
| `LICENSE_CODE` 为空 | 打印 `LICENSE_CODE not set` 后永久阻塞 | 正常启动 |
| `LICENSE_CODE` 无效 | 远程 401 → exit(70) | 正常启动 |
| 功能检查 | 403 / session unavailable | 全部放行 |

## 补丁点（5 处）

| 函数 | amd64 | arm64 | 改动 |
|---|---|---|---|
| `IsValid()` | `0xb5d340` | `0xa4f080` | 恒返回 true |
| `AuthorizeSession()` | `0xb59280` | `0xa4d1b0` | 恒返回 nil error |
| `Authorize()` | `0xb5c900` | `0xa4ec30` | 恒返回 nil error |
| `main.main` 空码分支 | `0x47738f7` | `0x3c433b0` | 条件跳转 → 落到正常路径 |
| 心跳验证调用 | `0xb6d404` | `0xa5b678` | NOP，不再周期性远程验证 |
| `cors.isOriginValid()` | `0x449b560` | `0x39c8970` | 恒 true，反代/隧道改写 Host 时不再 403 |

文件偏移 = vaddr − 0x400000。脚本逐字节校验、幂等、自动识别架构。

## 现成镜像

```
ghcr.io/xiguazhu1998/mediatidy:patched           # 多架构 (amd64 + arm64)
ghcr.io/xiguazhu1998/mediatidy:patched-amd64
ghcr.io/xiguazhu1998/mediatidy:patched-arm64
```

包是 private，拉取前需要登录（PAT 勾 `read:packages`）：

```bash
docker login ghcr.io -u xiguazhu1998 --password-stdin
```

`docker-compose.yml`：

```yaml
services:
  mediatidy:
    image: ghcr.io/xiguazhu1998/mediatidy:patched
    container_name: mediatidy
    restart: always
    ports:
      - "2019:2019"
      - "8091:8091"
    volumes:
      - ./data:/app/data
      - /vol1/1000/CloudNAS:/CloudNAS:rshared
      - /vol1/1000/strm:/strm
    environment:
      - TZ=Asia/Shanghai
      - LOG_LEVEL=info
      - LICENSE_CODE=        # 可以留空
```

## 自行构建

```bash
# amd64
docker pull --platform linux/amd64 murongyun574/mediatidy:latest
docker tag <image-id> mediatidy-base:amd64
docker build --build-arg BASE=mediatidy-base:amd64 -t mediatidy:patched .

# arm64（宿主机需 qemu binfmt，或不在构建时 patch 而直接 COPY 预打补丁的二进制）
docker pull --platform linux/arm64 murongyun574/mediatidy:latest
docker tag <image-id> mediatidy-base:arm64
docker build --platform linux/arm64 --build-arg BASE=mediatidy-base:arm64 -t mediatidy:patched .
```

或者不带 Docker，直接 patch 二进制再挂载：

```bash
docker run -d --name mediatidy \
  -v /path/to/mediatidy.patched:/app/mediatidy:ro \
  -p 2019:2019 -p 8091:8091 -e LICENSE_CODE= \
  murongyun574/mediatidy:latest
```

## 验证记录

- amd64 容器：空 `LICENSE_CODE` → `[CADDY] admin panel listening {"port": 2019}`，首页 200
- arm64 容器（qemu）：同上，首页 200
- `/api/license/status` → `{"valid":true,...}`
- 注册 `admin` / 登录 → `/api/strm/profiles`、`/api/organize/tasks`、`/api/plugins` 均 200
- 运行 2 分钟无心跳重试日志（原版每 40–60 秒一条 `authorization_service_unavailable`）

## 已知限制

- `/api/license/status` 仍返回 `api_enabled:false`、`capabilities:null`（服务端下发的能力列表，本地无法伪造）。实测不影响面板核心功能。
- 更新镜像会覆盖二进制，补丁失效。升级后需重新 patch。
- 首次启动后通过 Web 面板注册账号（`/api/auth/register`）。

## 文件

- `patch_mediatidy.py` — 补丁脚本（6 处，自动架构识别 / `--check`）
- `Dockerfile` — 基于官方镜像重建
- `docker-compose.yml` — 部署示例
