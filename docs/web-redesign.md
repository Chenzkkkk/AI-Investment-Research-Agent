# 网页设计与素材

采用 Taste Skill 的编辑式版面方向：大幅概念摄影、衬线中文标题、暖石材浅色与墨绿深色、留白和细分隔线。科技研究手记连接真实研究问题与公开案例；页面数据保留真实空状态。

React 前端由 FastAPI 提供，本地自带构建文件；GSAP 为标题入场、段落显现与轻微图片视差提供动效。`prefers-reduced-motion` 下取消位移动画。桌面、平板与手机分别检查，两种主题记忆在本机。

## 原创概念图

`web/frontend/public/technology-study.png` 是本轮生成的概念作品，不是工业富联或其他公司的真实设施照片。生成提示词的设计说明：

> Original landscape editorial fine-art photograph: a real silicon wafer leaning against a monumental pale limestone block in a quiet travertine gallery. A rectangular architectural portal reveals distant olive-green mountains. Graphite wafer with precise microstructure, no rainbow colors. Warm directional light, sculptural shadows, sophisticated understated art direction. No text, no logos, no UI. A conceptual study of computing, capital and physical industry, not a documentary photograph of a real company's facility.

`web/frontend/public/hero-architecture.png` 延用上一轮生成的建筑与自然概念图。两张原图随应用分发，README 图片均为真实运行页面截图，没有后期拼接。

## 字体与许可

- IBM Plex Sans：拉丁字符与数字；许可见 `web/frontend/public/IBM-PLEX-OFL.txt`。
- Noto Serif SC：中文编辑标题的子集字体；许可见 `web/frontend/public/NOTO-SERIF-OFL.txt`。
- GSAP：锁定依赖与版本见 `web/frontend/package-lock.json`，遵循上游包内许可。
- 开源研究技能的原作者、固定提交和修改范围见 [运行时技能](runtime-skills.md) 与 [复用说明](upstream-reuse.md)。

构建依赖可通过 `npm ci`、`npm run build` 重建。生产启动不需要 Node；不会加载第三方 CDN 字体或动效脚本。
