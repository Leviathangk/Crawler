# API 文档

## 代理

### PROXYS.IO 快速接入

[PROXYS.IO](https://proxys.io/?refid=463047) 是本项目的赞助商。通过此推荐链接购买代理，项目维护者可能获得佣金。

下单时可根据代理类型使用 Crawler 专属优惠码。

- 数据中心代理使用 `CRAWLER` 立减 **10%**（9 折）。
- 按 GB 计费的住宅代理使用 `CRAWLER35` 立减 **35%**（6.5 折）。

下面两种方式任选一种。配置通过启动进程的环境变量读取，更改后需要重启。未设置任何 `PROXYS_IO_*` 变量时，原有手动代理池和直连行为保持不变。

#### 粘贴一条代理连接串

从 PROXYS.IO 控制台复制 HTTP 代理的 `login:password@host:port`，也可带 `http://` 前缀。手动拼接时，请对用户名和密码中的特殊字符做 URL 编码，例如 `@` 写成 `%40`。这种方式无需账号 API 密钥。

在 Bash 或 Zsh 中执行第一行，粘贴连接串并按回车，输入不会回显。再执行其余两行。

```bash
read -s PROXYS_IO_PROXY
export PROXYS_IO_PROXY
make run
```

#### 通过 API 自动读取已有代理

在控制台的 API 栏获取**账号密钥**。执行第一行后粘贴密钥原文并按回车，无需添加 `Bearer`。账号密钥具有扣款权限，请勿提交到仓库或发送到 Crawler 的 HTTP 接口。Crawler 只用 GET 读取已有订单和凭据，不会购买、续费、充值或创建访问列表。

```bash
read -s PROXYS_IO_API_KEY
export PROXYS_IO_API_KEY
make run
```

仅设置密钥时，使用 [v3](https://proxys.io/en/api/v3/doc) 的 `GET /ips` 获取账号 IP 列表。可在启动前设置 `PROXYS_IO_ORDER_ID` 限定订单。

如果使用下表中的产品，在 `make run` 前设置 `PROXYS_IO_PRODUCT`，切换到 [v3-beta](https://proxys.io/en/api/v3-beta/doc#description/introduction)。[供应商说明](https://proxys.io/en/api)该版本仍处于测试阶段，接口可能变化。

| 产品 | PROXYS_IO_PRODUCT | 准备工作 |
|---|---|---|
| 住宅代理 | `residential` | 在订单中创建访问列表 |
| 移动流量 | `mobile-traffic` | 在订单中创建访问列表 |
| 服务器流量 | `server-traffic` | 在订单中创建访问列表 |
| 移动代理 | `mobile` | 等待设备就绪 |
| 静态 ISP | `isp-static` | 等待代理发放 |

只有一个生效订单和一个访问列表时会自动选择。若有多个，请按需指定对应的 ID。例如，已导出账号密钥后，可按以下方式使用某个住宅代理列表，示例数字请换成控制台中的 ID。

```bash
export PROXYS_IO_PRODUCT=residential
export PROXYS_IO_ORDER_ID=10854
export PROXYS_IO_LIST_ID=4471
make run
```

移动代理和静态 ISP 无需访问列表，请勿设置 `PROXYS_IO_LIST_ID`。

#### Docker 启动

在宿主机上按上述方式导出变量，用下面的命令替换 `make run`。示例使用本地构建的镜像和住宅代理，假设只有一个生效订单和一个访问列表。

```bash
docker build -t crawler:local .
docker run -d -p 127.0.0.1:8080:8080 -e PROXYS_IO_API_KEY -e PROXYS_IO_PRODUCT=residential crawler:local
```

如需限定订单或列表，追加 `-e PROXYS_IO_ORDER_ID` 或 `-e PROXYS_IO_LIST_ID` 到镜像名之前。使用连接串时，把所有 `-e` 参数替换成 `-e PROXYS_IO_PROXY`。

#### 检查代理状态

```bash
curl http://localhost:8080/proxies/proxys-io/status
```

```json
{"code":0,"msg":"OK","data":{"enabled":true,"count":1}}
```

- `enabled` 表示是否启用，`count` 是已加载的代理数量。此接口检查配置和凭据读取结果，不向目标网站发送测试流量。配置或读取失败时，`code` 为 `2`，按 `msg` 的提示检查配置。
- 首次检查或使用时加载代理，之后每 5 分钟按需刷新并轮换。读取失败时暂停请求，通常 30 秒后可重试。限流时遵循供应商的 `Retry-After`。
- 启用后只使用 PROXYS.IO，不会在失败时切换到直连或手动代理。Crawler 不会将 PROXYS.IO 凭据写入数据库，`/proxies/list` 和下方管理接口仍只管理手动代理。
- 恢复原有行为时，执行 `unset PROXYS_IO_PROXY PROXYS_IO_API_KEY PROXYS_IO_PRODUCT PROXYS_IO_ORDER_ID PROXYS_IO_LIST_ID` 后重启。Docker 用户移除对应环境变量并重新创建容器。

### 手动代理池

以下POST请求参数均使用raw json格式，例如添加代理接口参数为：`{"urls": ["http://example.com:1234", "http://example2.com:2345"] }`

### 添加代理

- **功能说明**

添加完成后，默认为启用状态(`enable = 1`)。

- **URL**

  `/proxies/add`

- **Method**

  `POST`

- **Data Params**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| urls | true | [string] | url列表 |

- **Response**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| code | true | int | 0: 成功 1: 参数错误 2: 服务器错误 |
| data | false | null | 数据 |
| msg | true | string | 请求说明(成功、参数错误、服务器错误) |

### 移除代理

- **URL**

  `/proxies/remove`

- **Method**

  `POST`

- **Data Params**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| ids | true | [int] | 需要移除的代理id列表，id可以从代理的list接口获取 |

- **Response**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| code | true | int | 0: 成功 1: 参数错误 2: 服务器错误 |
| data | false | null | 数据 |
| msg | true | string | 请求说明(成功、参数错误、服务器错误) |

### 代理列表

- **URL**

  `/proxies/list`

- **Method**

  `GET`

- **URL Params**

  None

- **Response**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| code | true | int | 0: 成功 1: 参数错误 2: 服务器错误 |
| data | true | list | [ [代理信息](#代理信息) ] |
| msg | true | string | 请求说明(成功、参数错误、服务器错误) |

#### 代理信息

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| id | true | int | id(用于管理) |
| url | true | string | 代理地址 |
| ct | true | int | 创建时间戳 |
| ut | true | int | 更新时间戳 |
| enable | true | int | 0: 不启用 1: 启用 |

### 启用代理

- **功能说明**

请求会轮换使用处于启用状态下的代理。

- **URL**

  `/proxies/enable`

- **Method**

  `POST`

- **Data Params**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| ids | true | [int] | 需要启用的代理id列表，id可以从代理的list接口获取 |

- **Response**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| code | true | int | 0: 成功 1: 参数错误 2: 服务器错误 |
| data | false | null | 数据 |
| msg | true | string | 请求说明(成功、参数错误、服务器错误) |

### 禁用代理

- **功能说明**

禁用状态下的代理不会被使用。

- **URL**

  `/proxies/disable`

- **Method**

  `POST`

- **Data Params**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| ids | true | [int] | 需要禁用的代理id列表，id可以从代理的list接口获取 |

- **Response**

| 参数 | 必选 | 类型 | 说明 |
|:---:|:---:|:---:|:---:|
| code | true | int | 0: 成功 1: 参数错误 2: 服务器错误 |
| data | false | null | 数据 |
| msg | true | string | 请求说明(成功、参数错误、服务器错误) |
