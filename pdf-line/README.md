# Bigcapital 发票 PDF 子线

此目录对应 Bigcapital 固定提交 `1194abf28bbbff2acd9350c666598681e7674f62`。验收入口是应用真实的发票路由，工作状态见 [PDF 状态](status.json)。诊断页用于验证组件，真实发票须按同一发票的 API 记录逐项回读。

## 运行

`start-pdf.ts` 由 Bun 启动 Gotenberg。正式模式让原生进程监听 `127.0.0.1:0`，以实际已绑定的端口上报地址并通过 `/health` 后返回。状态、Chrome 配置和暂存文件进入调用方提供的私有目录。默认仅允许渲染本实例的暂存 HTML，使用随包 Chromium、LibreOffice 和本地字体。

```sh
bun /path/to/pdf-runtime/runtime/start-pdf.ts /path/to/pdf-runtime /path/to/app-data/pdf
```

Dopame 主程序可以调用 `startPdfService({ directory, stateDirectory, port: 0 })`，在启动 Nest 之前将返回的 `url` 写入 `GOTENBERG_URL`，退出时调用 `stop()`。宿主原始 URL 回调模式可在最后一个参数提供 `http://127.0.0.1:47631`，仅开放该服务器的 `/public/pdf/` 路径。

`overlay-pdf.py` 在固定源码的私有副本上把已经由原版 React 模板渲染的 HTML 上传到原版 Gotenberg 的 multipart 转换接口。应用、模板字段和数据库来源保持原有业务设计。它还让原版非空发票校验先于文件名读取。这样正式部署无需从 Gotenberg 回连 Bun 应用端口。

## 重建和复验

使用已校验的 Bigcapital Go 模块缓存和 Playwright 1194 浏览器 ZIP，运行 `prepare-runtime.sh <WORKSPACE> <CHROMIUM_ZIP>`。脚本在私有 tmpfs 组装 Linux x86_64 程序，注意保留发行版包版本。完整套件使用 Gotenberg v7.10.2 与 LibreOffice 24.2.7.2。详情见 [依赖与许可证](DEPENDENCIES.md)。

`probe-render.sh <ORIGIN> <NEW_EVIDENCE_DIR> office` 检查原生回环绑定、健康状态、实际 Chromium 和 LibreOffice 转换以及无文件请求拒绝。用 `bundle-native.sh <WORKSPACE> <RUNTIME_STAGE> <OUTPUT_UNDER_THIS_DIR>` 生成单独归档并复算。

`python verify-invoice.py <PRIVATE_FIXTURE_JSON> <NEW_EVIDENCE_DIR>` 从应用取得同一发票的 JSON 和 PDF，核对发票号、客户和金额，保存真实 PDF、文字和页面图，并检查不存在和未认证的发票。夹具可以用仅本机的登录字段或读取外部私有认证文件；脚本不会把凭据写入证据。当前宿主组件状态与业务验收状态均见机器可读记录。
