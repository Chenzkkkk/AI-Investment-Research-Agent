# 前端、设计与素材

工作台以行情、自选、研究和复盘为主，保留深浅两种主题。历史专题和案例位于「研究指南」。主视觉使用本地灯塔概念图，仅表达研究主题。首页截图来自隔离测试页面，使用单独的空白工作区和注明日期的公开示例。

## 模块

- `main.jsx` 管理路由、主题、全局设置和错误提示。`Desk.jsx` 负责自选及公开行情。
- `PriceChart.jsx` 用 SVG 渲染日线、折线和成交量。鼠标、触屏和左右方向键可切换交易日。
- `CompanyFacts.jsx` 按需显示财报对照和公告入口。`Journal.jsx` 记录判断及复盘。
- `Research.jsx`、`Library.jsx`、`Report.jsx`、`Intelligence.jsx` 与 `Home.jsx` 依页面延迟加载。报告图表和 Markdown 渲染模块按需加载。
- `style.css` 保留报告、档案和专题的公共样式，`workspace.css` 处理工作台、研究对话、弹窗和移动端。

构建文件随项目分发，运行时无需 Node.js 或第三方字体 CDN。开发环境可以执行 `npm ci`、`npm run build`、`npm test`。界面测试使用临时端口和离线样本，覆盖导航、日线、授权检测、笔记、报告、图表、导出和响应式布局。

## 字体和许可

IBM Plex Sans 的拉丁字母与数字字体许可见 `web/frontend/public/IBM-PLEX-OFL.txt`。中文标题采用 Noto Serif SC 子集，许可见 `web/frontend/public/NOTO-SERIF-OFL.txt`。研究方法与上游许可见[运行时技能](runtime-skills.md)及[复用说明](upstream-reuse.md)。

旧版建筑、晶圆概念图和相应设计说明保留在 Git 历史版本中。
