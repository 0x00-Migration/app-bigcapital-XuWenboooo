# Bigcapital PDF 随包服务

| 依赖 | 固定版本、来源和许可 |
| --- | --- |
| Gotenberg | 原版 Go 模块 v7.10.2，MIT。适配保留 Chromium、LibreOffice、pdfcpu 和 QPDF 路径，移除需要额外 Java 运行时的 PDFtk，监听限定 IPv4 回环。 |
| Chromium Headless Shell | Chromium 141.0.7390.37，Playwright 浏览器发行号 1194，归档 SHA-256 见 `evidence/native-stage.log`。基础 BSD-3-Clause 本文随包，V2 从同修订完整 Chromium 的官方浏览器发行包内置资源提取 credits，记录原始 ZIP、资源包、解压正文 SHA-256。 |
| LibreOffice | Ubuntu Noble 24.2.7.2，原版程序及配套 UI 数据包。每个二进制包的版本、源包和 SHA-256 见阶段日志，版权文件保留于 `office/usr/share/doc/`。LibreOffice 主体 MPL-2.0。 |
| unoconverter | Gotenberg Dockerfile v7.10.2 指定的 `gotenberg/unoconverter` v0.0.1，GPL-2.0-only。GPL 文本和源脚本一同保留。 |
| Python | Ubuntu Noble CPython 3.12.3，用于原版 unoconverter/pyuno。Python 主体 PSF，Ubuntu 包版权及标准库随包。 |
| QPDF 和 Poppler | QPDF 11.9.0，Poppler 24.02.0。QPDF 用于原版 PDF 引擎。Poppler 用于独立核对文本。许可随对应的 Ubuntu 包。 |
| 字体 | DejaVu、Droid Sans Fallback、OpenSymbol，版权文件保留于各 Ubuntu 包对应目录。 |

Gotenberg 采用 [上游 v7.10.2 源码](https://github.com/gotenberg/gotenberg/tree/v7.10.2)，Chromium 许可证来自 [同版本发布 tag](https://chromium.googlesource.com/chromium/src/+/refs/tags/141.0.7390.37/LICENSE)，LibreOffice 源码可从 [The Document Foundation](https://www.libreoffice.org/about-us/source-code/) 和 Ubuntu 对应源包取得。

归档内的 `runtime/SHA256SUMS`、`runtime/abi.txt`、`runtime/licenses/` 与 `office/usr/share/doc/*/copyright` 记录文件、宿主 ABI 和许可证。V2 随包提供 Gotenberg 实际入链的 57 个 Go 模块许可证、Go 1.22.2 和各 Ubuntu 运行库来源清单。Chromium credits 取自 Playwright 同版本的完整浏览器构建；Headless Shell 发行压缩包内没有单列 credits。独立来宾运行须复核其平台 glibc 与动态装载路径。
