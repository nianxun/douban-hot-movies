# 豆瓣正在热映（桌面端小工具）

一款轻量级本地运行的 Windows 桌面端小工具，数据源来自豆瓣电影，支持浏览各城市「正在热映」电影、切换城市、实时搜索以及查看电影详情。

## 功能特性

- **正在热映列表**：启动后自动加载「正在热映」电影列表，展示高清海报、片名、豆瓣评分、导演及片长信息。
- **城市切换**：支持 340+ 观影城市切换，内置热门城市快捷选择与城市名称/拼音实时搜索。
- **当前城市搜索**：支持在当前城市的热映列表中按片名、导演、演员或地区实时过滤检索。
- **电影详情页**：点击任意电影卡片可进入详情视图，查看豆瓣评分、星级、评价人数、导演、主演、类型、制片国家/地区、上映日期、片长及完整剧情简介，并支持一键在浏览器中打开豆瓣原页面。
- **多 IP 代理轮换**：内置代理池管理，支持配置多个 HTTP/HTTPS/SOCKS5 代理 IP，按请求自动轮询切换并在失败时自动切换下一节点或回退直连。
- **多城市分 Sheet 导出 Excel**：支持勾选指定城市（单次上限 5 个），按轮换代理策略抓取数据并分 Sheet 导出为 `.xlsx` 文件。
- **本地缓存**：内置海报图片磁盘缓存与接口数据内存缓存，切换城市或重复浏览响应迅速。

## 技术栈

- **开发语言**：Python 3.14
- **桌面 UI 框架**：PySide6 (Qt 6)
- **网络与解析**：requests、BeautifulSoup4
- **Excel 导出**：openpyxl
- **打包工具**：PyInstaller（单文件 `.exe`）

## 目录结构

```text
.
├── src/
│   ├── api/            # 豆瓣电影数据抓取与缓存客户端
│   ├── models/         # 城市、热映电影与详情数据模型
│   ├── ui/             # PySide6 主窗口、详情页、卡片组件与样式
│   └── main.py         # 程序入口
├── requirements.txt    # Python 依赖列表
└── README.md
```

## 本地运行方式

1. 克隆仓库并进入项目目录：

   ```bash
   git clone <your-repo-url>
   cd <repo-dir>
   ```

2. 创建虚拟环境并安装依赖：

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. 启动应用：

   ```bash
   python src/main.py
   ```

## 打包步骤（Windows `.exe`）

在已激活的虚拟环境中执行以下命令，即可在 `dist/` 目录下生成单文件可执行程序 `DoubanHotMovies.exe`：

```powershell
pyinstaller --noconfirm --onefile --windowed --name DoubanHotMovies --paths . `
  --exclude-module PySide6.QtWebEngineCore `
  --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.QtWebEngineQuick `
  --exclude-module PySide6.QtPdf `
  --exclude-module PySide6.QtQml `
  --exclude-module PySide6.QtQuick `
  --exclude-module PySide6.QtMultimedia `
  --exclude-module PySide6.Qt3DCore `
  src\main.py
```

打包完成后直接双击 `dist\DoubanHotMovies.exe` 即可运行。
