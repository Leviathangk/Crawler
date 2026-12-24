# 服务 - 主流媒体平台爬虫

抖音、快手、哔哩哔哩、小红书、淘宝、京东、微博平台爬虫服务器项目。它可以获取这些平台上的公开信息，但请遵守下方的的免责声明。

## 免责声明

本项目的初衷是为了帮助开发者更好地了解和掌握这些平台，也希望能帮助企业和安全工程师了解爬虫手段，提高平台的反爬虫措施，而不是用于非法用途，反对用于任何违反相关法律法规的行为。

仅供学习和研究使用，不得用于任何商业用途或非法目的。使用本项目提供的功能时，用户需自行承担可能带来的一切法律责任。

我们提供的爬虫仅能获取抖音，快手、哔哩哔哩、小红书、淘宝、京东、微博平台上公开的信息，我们强烈反对任何形式的隐私侵犯行为。如果你使用本项目进行了侵犯他人隐私的行为，我们将与你保持距离，并支持受害者通过法律手段维护自己的权益。

使用本仓库的内容即表示您同意本免责声明的所有条款和条件。如果你不接受以上的免责声明，请立即停止使用本项目。

如有侵犯到您的知识产权、侵犯到您的个人隐私等，请立即联系我们， 我们将积极配合保护您的权益。

如有任何问题，可联系我的邮箱 <lishilong0101@gmail.com> 。

## 功能

| 平台 | 关键词搜索 | 帖子/视频详情 | 一级评论 | 二级评论 | 视频/图片下载 | 用户信息/作品 |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 抖音 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 快手 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 哔哩哔哩 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 小红书 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 微博 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 淘宝 | ✅ | ✅ | ✅ |  | ✅ |  |
| 京东 | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ |

- 快手、抖音、哔哩哔哩、小红书、淘宝、京东、微博平台的爬虫接口
- 获取公开的用户信息，帖子信息等
- 使用简单，支持多种语言使用HTTP调用
- 小红书[无水印视频](docs/api/xhs/xhs.md#获取笔记详情)
- 哔哩哔哩视频[一键下载](docs/api/bilibili/bilibili.md#bilibili视频下载)
- 微博媒体资源[预览接口](docs/api/weibo/weibo.md#微博媒体预览)
- 支持 [IP 代理池](https://github.com/ShilongLee/Crawler/wiki/%E4%BB%A3%E7%90%86)自动轮换

## 代理服务

**[PROXYS.IO](https://proxys.io/?refid=463047)**（项目赞助商）支持直接粘贴代理连接串，也可以通过 API 自动读取已有代理。[查看配置指南](docs/api/proxies/proxies.md#proxysio-快速接入)

| PROXYS.IO 代理类型 | Crawler 专属优惠码 | 下单优惠 |
|---|---|---|
| 数据中心代理 | `CRAWLER` | 立减 10%（9 折） |
| 按 GB 计费的住宅代理 | `CRAWLER35` | 立减 35%（6.5 折） |

通过上方 PROXYS.IO 推荐链接购买代理，项目维护者可能获得佣金。

其他代理可通过[手动代理池](docs/api/proxies/proxies.md#手动代理池)接入，也可以[免费试用 RapidProxy](https://www.rapidproxy.io/?ref=crawler)。

## 快速开始

> 如果使用Windows操作系统，请跳转到[Windows](https://github.com/ShilongLee/Crawler/wiki/Windows)查看启动方式.

### 使用Makefile

1. 准备好[python](https://www.python.org/)

2. 准备好js运行环境

    ```bash
    curl -fsSL https://deb.nodesource.com/setup_20.x | sudo bash -
    sudo apt-get install -y nodejs
    ```

3. 执行下列命令

    ```bash
    cd Crawler
    make run
    ```

    可选，通过`port`参数指定端口(默认8080)。

4. 查看日志

   日志默认存放在`.log/`目录下，crawler.log为爬虫日志。

5. 本地测试

   在`test/cookie.py`中添加自己的cookie，然后运行`make test module=douyin`进行单元测试，不加module参数则运行所有测试用例。

### 使用docker

1. 一键启动

    ```bash
    sudo docker run -d --name crawler -p 8080:8080 shilongli0101/crawler:latest
    ```

    或（国内阿里云镜像源）

    ```bash
    sudo docker run -d --name crawler -p 8080:8080 registry.cn-hangzhou.aliyuncs.com/shilongli0101/crawler:latest   # 国内镜像源
    ```

2. 查看日志

    ```bash
    sudo docker logs crawler
    ```

首次使用需添加账号，例如：调用`http://localhost:8080/{platfrom}/add_account`添加账号，platfrom取`douyin`、`kuaishou`、`bilibili`、`xhs`、`taobao`、`jd`、`weibo`，接口详情请参考[API 文档](docs/doc.md)。

然后在你的代码中调用API，获取公开的信息。

### 使用 PROXYS.IO 代理（可选）

已有代理的用户可以在启动前设置 `PROXYS_IO_PROXY`。运行下面的命令后，粘贴控制台提供的 `login:password@host:port` 并按回车，输入时不会显示内容。

```bash
read -s PROXYS_IO_PROXY
export PROXYS_IO_PROXY
make run
```

启动后访问 [代理状态](http://localhost:8080/proxies/proxys-io/status) 查看已加载的代理数量。批量读取、住宅代理和 Docker 用法见 [PROXYS.IO 快速接入](docs/api/proxies/proxies.md#proxysio-快速接入)。

## 文档

快速上手：[快速上手](https://github.com/ShilongLee/Crawler/wiki/%E5%BF%AB%E9%80%9F%E4%B8%8A%E6%89%8B)

API文档：[API 文档](docs/doc.md)

## 即将支持

- [x] Bilibili
- [x] 小红书
- [x] 微博
- [x] 抖音全面更新a_bogus
- [x] 更新异步框架，多请求并行提高响应速度
- [x] 淘宝详情、评论、用户信息功能
- [ ] 京东详情、评论、用户信息功能

## star 趋势图

- 如果该项目对你有帮助，star一下 ❤️❤️❤️

[![Star History Chart](https://api.star-history.com/svg?repos=ShilongLee/Crawler&type=Date)](https://star-history.com/#ShilongLee/Crawler&Date)

## 贡献

如果你有任何想法或者建议，欢迎提交issue或者pull request。

## 许可

本项目遵循非商业使用许可，详情请见[LICENSE](LICENSE)文件。

---

**注意：** 本项目不承担用户因违反这些使用条件而产生的任何直接或间接的损失或责任。
