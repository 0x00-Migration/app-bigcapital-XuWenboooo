# Bigcapital 源码重建

在 Ubuntu 24.04 x86_64 普通开发账号下执行。使用支持 POSIX 软链接和硬链接的原生 Linux 文件系统，预留 15 GiB 工作空间和 8 GiB 内存。构建入口使用 Python 3.12、Bash、curl、tar、zstd、coreutils 和 glibc 的 ldd。acdev 原生工具还需要 Ubuntu 的 `libfontconfig1`、`libgstreamer-plugins-base1.0-0` 和 `libpipewire-0.3-0t64`。Node 22.22.0、pnpm 9.15.9、npm 10.9.4 和 Bun 1.4.5 来自仓库锁定的构建输入。

## 复建安装包

进入本仓库检出的根目录。在同一终端运行以下命令。SDK 和重建目录都应是新路径。

```bash
set -euo pipefail
delivery=$(pwd -P)
sdk_work="$delivery/../bigcapital-acdev-1.2.3-ces.11"
build_work="$delivery/../bigcapital-semantic-files-rebuilt"
lock="$delivery/distribution/rebuild/semantic-files.lock.json"

python3 -B scripts/build-inputs.py "$delivery"
python3 -B distribution/rebuild/stage-sdk.py --lock "$lock" --work "$sdk_work"
export ACDEV_RUNTIME="$sdk_work/acdev-1.2.3-ces.11/libexec/acdev"
ldd "$ACDEV_RUNTIME"
"$sdk_work/acdev-1.2.3-ces.11/bin/acdev" --version
bash scripts/build-migration.sh "$delivery" "$sdk_work/acdev-1.2.3-ces.11" "$build_work"
sha256sum "$build_work/release/bigcapital-0.1.0-dopame.2-linux-x86_64.tar.gz"
```

第一条 Python 命令恢复仓库中的大文件分件，并按锁核对每项长度和 SHA-256。第二条从赛方分发取得 acdev 1.2.3-ces.11 官方工具并复算原件摘要。已有官方 CLI 与 Linux x86_64 运行时归档时，可为第二条命令传入 `--cache /path/to/archives`。安装包只包含运行该应用所需的内容。 [SDK 官方原件摘要](sdk-release-checksums.json)

构建入口使用冻结输入和离线缓存，从固定上游源码和迁移代码编译 Nest、Vite 及四个共享模块，随后执行 acdev 1.2.3-ces.11 check/build。生产依赖归档保留已核对的 pnpm 依赖拓扑。五份应用编译输出由本次构建生成并放入发布树。 [构建锁](semantic-files.lock.json)

## 核对结果

- `release/bigcapital-0.1.0-dopame.2-linux-x86_64.tar.gz` 为安装包。参考 SHA-256 见构建锁的 `reference.archiveSha256`。
- `release/corresponding-semantic-files.tar.gz` 是迁移应用对应源码。随包 `SOURCE.json` 记录其名称与 SHA-256。组装配方索引及依赖许可、原始源码在构建锁中逐项列出。 [依赖索引](../../DEPENDENCIES.md)
- `rebuild-report.json` 记录 Nest、Vite、生产依赖锁、安装包内容清单和最终文件 SHA-256。退出码 0 且 `BYTE_IDENTICAL` 时，当前构建与锁定包逐字节相同。退出码 2 时查看错误指出的文件或 `logs/`。退出码 3 时查看比对报告中的差异。
- 在独立干净 Dopame OS 来宾中，用普通桌面账号按应用说明安装并操作。按复验说明核对跨日账务、退出重开和第二遍业务。 [应用 README](../../README.md) · [复验说明](../../REVIEW.md)
