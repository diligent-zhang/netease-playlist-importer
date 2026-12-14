# 网易云音乐歌单自动导入工具

从 Excel / Word / Markdown 文档读取歌单(歌名 + 歌手),自动搜索网易云音乐曲库,在你的账号下创建新歌单并批量添加歌曲。完成后打开网易云音乐 App(手机 / 电脑端)即可看到并播放。

> 原理:通过本地运行的 [NeteaseCloudMusicApi](https://github.com/Binaryify/NeteaseCloudMusicApi)(社区维护的非官方接口封装)操作账号。仅供个人学习使用,请勿公开分发或用于商业用途。

## 功能特点

- 支持 `.xlsx` / `.docx` / `.md` / `.txt` 四种歌单文档格式(含 Markdown 表格)
- 文档中同时提供歌名 + 歌手时,按歌名相似度 + 歌手相似度自动打分,尽量匹配到正确版本
- 扫码登录(手机网易云 App),cookie 本地保存,之后无需重复登录
- 自动节流 + 失败重试,规避网易云搜索接口的频率限制
- 支持 `--dry-run` 预览匹配结果,不会误操作

## 环境要求

- Python 3.10+
- Node.js 18+
- 网易云音乐账号(手机 App 扫码登录)

## 安装

### 1. 获取代码

```bash
git clone https://github.com/diligent-zhang/netease-playlist-importer.git
cd netease-playlist-importer
```

### 2. 安装 Python 依赖

```bash
python -m pip install -r requirements.txt
```

### 3. 安装 NeteaseCloudMusicApi(本地 API 服务)

```bash
cd api_server
npm install
cd ..
```

## 使用方法

### 第一步:启动本地 API 服务

Windows 下直接**双击 `start_api.bat`**,或命令行运行:

```bash
node api_server/node_modules/NeteaseCloudMusicApi/app.js
```

看到 `Server started successfully @ http://localhost:3000` 即成功。**保持该窗口开着**。

### 第二步:运行导入脚本

```bash
# 用示例歌单测试(首次运行会弹出二维码图片,用手机网易云 App 扫码并确认登录)
python main.py samples/playlist.md -n "我的新歌单"
```

### 命令行参数

| 参数 | 说明 |
|------|------|
| `file` | 歌单文件路径,支持 `.xlsx` `.docx` `.md` `.txt` |
| `-n / --name` | 新歌单名称(默认使用文件名) |
| `--dry-run` | 只搜索并打印匹配结果,不创建歌单 |
| `--login` | 强制重新扫码登录(换账号时用) |

示例:

```bash
python main.py 我的歌单.xlsx -n "2026 年度最爱" --dry-run   # 先预览匹配结果
python main.py 我的歌单.xlsx -n "2026 年度最爱"             # 确认后正式创建
```

## 文档格式要求

### Excel (.xlsx)

第一列歌名,第二列歌手;表头行可写可不写(含"歌名/song/title"等内容时会自动跳过)。

| 歌名 | 歌手 |
|------|------|
| 晴天 | 周杰伦 |
| 后来 | 刘若英 |

### Markdown / txt

每行一首,`歌名 - 歌手` 格式,也支持 `|`、`——`、`by` 等分隔符;`#` 开头的行会被忽略。推荐使用表格:

```markdown
| 序号 | 歌曲 | 歌手 | 专辑 | 时长 |
| ---- | ---- | ---- | ---- | ---- |
| 1 | 晴天 | 周杰伦 | 叶惠美 | 04:29 |
| 2 | 后来 | 刘若英 | 我等你 | 05:41 |
```

### Word (.docx)

每段一行 `歌名 - 歌手`,或使用两列表格(歌名、歌手)。标题样式(Heading/Title)的段落会自动跳过。

## 常见问题

- **电脑端看不到新歌单**:歌单在云端创建,重启网易云音乐客户端或等待片刻同步即可。
- **部分歌曲没找到**:脚本会在最后列出,一般是冷门翻唱或歌名写法不同,手动添加即可。
- **歌曲匹配到了同名但不同歌手的版本**:脚本按歌名相似度 + 歌手相似度打分,歌名不相似的不会硬凑;但曲库里没有你写的那个版本时,可能会匹配到同名歌曲,建议在 App 里核对后手动调整。
- **报错"操作频繁,请稍候再试"**:网易云对搜索接口有频率限制(账号级别),脚本已内置约 2.5 秒/次的节流和 405 自动退避重试;若仍触发,等 1 分钟再运行即可。
- **登录过期**:重新运行脚本会自动再次弹出二维码,或加 `--login` 强制重新登录。
- **连接失败**:确认 `start_api.bat` 的窗口仍在运行且端口为 3000;若改了端口,设置环境变量 `NETEASE_API_BASE=http://localhost:端口`。
- **接口失效**:网易云可能随时调整接口,更新 `api_server` 里的 NeteaseCloudMusicApi 到最新版(`npm update`)即可。

## 项目结构

```
netease-playlist-importer/
├── main.py             # 命令行入口
├── parser.py           # 文档解析(Excel/Word/Markdown 表格等)
├── netease_client.py   # NeteaseCloudMusicApi 客户端(扫码登录/搜索/建歌单/加歌)
├── requirements.txt    # Python 依赖
├── start_api.bat       # Windows 一键启动本地 API 服务
├── api_server/         # NeteaseCloudMusicApi 的 npm 工程
├── samples/            # 示例歌单文件(md/xlsx/docx 及生成脚本)
└── doc/                # (本地个人歌单目录,已加入 .gitignore 不上传)
```

> 登录后会在本地生成 `cookie.txt`,包含你的网易云登录凭证,**已被 .gitignore 排除**,请勿分享或提交到仓库。

## 免责声明

本项目调用的 NeteaseCloudMusicApi 为非官方接口,可能存在风控、失效等风险;扫码登录凭证仅保存在本地 `cookie.txt`,不会上传到任何第三方服务器。本工具仅供个人学习与便利使用,因使用产生的任何问题由使用者自行承担。
