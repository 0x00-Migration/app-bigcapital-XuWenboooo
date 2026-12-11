# Bigcapital for Dopame

## 安装和打开

在 Linux x86-64 的 Dopame OS 中登录准备使用 Bigcapital 的普通桌面账户。进入安装归档所在目录，在该账户的终端执行以下命令。

```sh
tar -xzf bigcapital-0.1.0-dopame.2-linux-x86_64.tar.gz
sh bigcapital/install.sh
```

安装脚本核对包内文件的 SHA-256，再用官方 `acdev install` 注册 **Bigcapital**。Dopame OS 20261209-1 使用 `acdev 1.2.3-ces.11`。安装完成后，在当前桌面会话从「应用」中搜索并打开 **Bigcapital**。仅当旧版原生 CLI 明确不支持 `install` 命令时，脚本才用该桌面账户的应用目录注册。初次打开会依次显示本地 MySQL 初始化、服务启动和账务迁移进度。慢速存储首次建库时，启动界面会显示 MySQL 已写入的 MiB 数。建库进程连续 10 分钟没有读写进展，或总计超过 45 分钟时，会报告失败。等登录页面显示后开始使用；以后打开会复用原账簿。MySQL、Redis、Garage 和 PDF 渲染服务在本机回环地址启动。 Redis 与 MySQL 使用随包 ELF 加载器和库，Redis 数据仍写入当前账户的应用数据目录。MySQL 保留 InnoDB 持久化并限制缓存和连接池，Bun 使用低内存模式。

应用提供下列账务操作、发票核查工作台和官方应用动作。用 `SOURCE.json` 确认本版本的对应源码归档，再打开归档内的 `bigcapital-source/dopame-build/ACCEPTANCE.md` 查看扩展界面的逐项操作和验法。

若安装后 Dopame 的「应用」搜索没有显示 **Bigcapital**，从左上角选择 **Dopame → 注销…**，确认 **注销**，重新登录同一账号，再从「应用」搜索 **Bigcapital**。该操作会启动新的桌面会话，已经安装的包无需再安装。

应用清单声明 `heapMb: 1024`，供支持该配置的 Dopame OS 为本地会计服务和 PDF 渲染分配内存。旧运行时若仍将应用限制在 1 GiB，首次预览发票 PDF 可能超时。

Chromium 在打开应用时预热。启动页在这个阶段显示 **Starting the invoice PDF service…**。慢存储上 Chromium 预热最多等待 150 秒，PDF 服务就绪检查最多等待 210 秒。Chromium 空闲约 15 至 23 秒后退出并释放内存，下次预览或导出时按需启动。

本地 MySQL 接收查询前，启动页会显示实际等待秒数。该步骤等待上限为约 8 分钟。首次启动会显示已应用的系统迁移数量。只要数量仍有增长，应用会继续等待。连续 6 分钟没有新增记录，或系统迁移总计超过 45 分钟时，启动会报告错误。迁移完成后，启动页显示 **Opening the accounting application…**。应用服务就绪后会自动显示登录页。首次启动时该阶段最多等待 10 分钟。

## 用一张 100 元发票走完整流程

用一个专门的示例组织演练。界面操作按默认英文标签书写。以下发票、收款和报表均使用人民币 CNY。

### 1. 注册并建组织

1. 在登录页点击 **Sign up**，填写 **First Name**、**Last Name**、**Email** 和 **Password**，点击 **Register**。
2. 在 **Legal Organization Name** 填写组织名，在 **Select Business Location...** 选择 **China**，在 **Select Base Currency...** 选择 **CNY - Chinese Yuan**。
3. 在 **Select Fiscal Year...** 选择 **January - December**。在 **Select Time Zone...** 搜索 `Shanghai`，选择 **China - Beijing (GMT+8)**。完整时间名称随系统语言显示。
4. 点击 **Save & Continue** 一次。等待页会定期查询实际建账任务，显示正在执行的阶段和可读取的已应用迁移数。需要立即重查时，点击 **Check progress** 并查看最后检查时间。重查只读取任务状态。组织就绪后，点击 **Go to dashboard** 并在侧栏核对组织名称。

### 2. 建客户并开具发票

1. 在侧栏打开 **Contacts**，选择 **New Customer**，填写客户名字、姓氏和公司名。在 **Display Name** 选择要显示的客户名，点击 **Save**。
2. 在 **Items** 选择 **New Service**。填写服务名称和唯一编码，**Sell Price** 填 `100`，收入科目选择 **Sales of Product Income**。**Cost Price** 填 `0`，成本科目选择 **Cost of Goods Sold**，点击 **Save**。
3. 在侧栏打开 **Sales** 并选择 **New Invoice**。选择刚创建的客户，在 **Enter an item...** 搜索并选择这项服务。把开票日设为前一天，核对数量 `1`、单价 `100`、税额 `0` 和总计 CNY `100.00`。
4. 保留发票编号的自动分配设置，点击 **Save & Deliver** 将发票过账。以成功提示或发票列表中的号码为准，记下服务器分配的发票号。打开该发票，确认 **Due amount** 为 `100.00`。

复验草稿时，由发票列表重新打开第二张票并选择 **Edit Invoice**，分别核对页首金额、行额、小计、总额和应收。此前一个 100 元草稿曾出现编辑页显示 1,000 元，原草稿当时未从该页保存。此版把行金额与税额转换为数值后再累加。若重开后金额不一致，请保留原单并记录详情与编辑页的差异。

### 3. 登记收款

打开上一步的发票，点击 **Add Payment**。在 **Select Account** 搜索并选择 **Petty Cash**，填写收款金额 `100`，收款日期用今天，可另填界面上的参考号，便于查账。参考号和收款单号是两个字段。点击 **Make Payment**。核对同号发票显示 **Paid**，**Due amount** 为 `0.00`，**Payment amount** 为 `100.00`。

### 4. 用两张报表核对同一笔账

在 **Reports** 打开 **Balance Sheet** 和 **Profit/Loss Sheet**。把报表日期范围设为覆盖发票和收款日期，使用权责发生制 **Accrual**。示例组织在这笔收款后，资产负债表的 **Petty Cash** 为 CNY `100.00`，该笔应收已结清。利润表的 **Sales of Product Income** 仍为 CNY `100.00`。

### 5. 导出这张发票的 PDF

从 **Sales → Invoices** 打开同号发票，点击 **Print**。在预览中填写 **PDF filename**，点击 **Save PDF to Downloads**。出现保存成功提示后，从系统「文件」打开「下载」里的同名文件，核对发票号、客户、总额 CNY `100.00` 和余额 `0.00`。该入口使用 Bigcapital 在系统中获准访问的「下载」文件夹。若系统提示授权，请在系统界面检查并同意此次文件夹访问。已有同名文件时，请换一个名字。预览中的 **Download** 也可以打开系统另存窗口。

## 发票核查和 Dopame 总管

从 **Sales → Invoices** 打开示例发票，滚动到 **发票核查**。下面的操作复用同一笔 100 元零税业务。

1. 点击 **追溯发票、收款与报表分录**。核对页面上的发票号、收款、总账借贷及对应报表科目。
2. 点击 **从下载文件夹选择发票 PDF**，选中正常导出的原票并点 **使用所选发票 PDF**，再点 **核对发票号、客户与总额**。用另一客户的同额发票重做，核对三项的结果分别为发票号不一致、客户不一致、总额一致。
3. 在截止日输入框分别输入开票日和次日收款日，每次点击 **计算当日应收**。示例交易在两个日期应分别显示未收 100 元和 0 元。
4. 在收款前点击 **保存当前发票的基准到下载文件夹**。完成收款后点 **从下载文件夹选择先前的基准**，选中该 JSON 并点 **使用所选先前的基准**，再点 **核查封账后变更** 查看应收、凭证和收款差异。保存付清后的新基准，退出后重开原票并复核，新基准应显示 **本票与基准一致**。

四项核查的上游功能与候选差异可逐项对照。 [固定上游对照](https://github.com/0x00-Migration/app-bigcapital-XuWenboooo/blob/3f1fdb75cac7ecab70995bea8f8452f1b445704c/migration/upstream-comparison.md)

### Q21 总管界面操作

在普通账号桌面打开 Bigcapital。在总管中提供本节五个步骤所用的合成组织、客户、商品、日期和预期金额。请总管用应用界面的具名控件完成注册、开票、收款、报表核对和原票保存。让总管在 PDF 预览中用 **PDF filename** 填写本轮文件名，通过 **Save PDF to Downloads** 保存并读回成功提示。评测者可从系统「文件」独立打开已保存的文档核对结果。系统弹出授权或确认时，由评测者在系统界面确认。

### Q22 官方动作直接调用

在 Dopame OS 官方镜像 20261209-1 和 `acdev 1.2.3-ces.11` 的桌面会话中使用应用动作。启动 **Bigcapital**，首次建账从未登录的桌面窗口开始。样例中的邮箱和密码均只用于一次性合成测试，业务账套的密码不要写入总管对话。评测者根据系统显示的风险操作提示审核本次测试的注册、过账、收款和导出。使用新的轮次后缀可避免客户编码、单据号码和 PDF 重名。

| 核心要求 | 声明动作和输入 | 结果判据 |
| --- | --- | --- |
| 注册并建组织 | `register_account` 输入名字 `Test`、姓氏 `Operator`、邮箱 `bigcapital-<本轮后缀>@example.test` 和本次一次性测试密码。接着 `initialize_organization` 输入组织 `Dopame Books <后缀>`、`country=CN`、`currency=CNY`、`timezone=Asia/Shanghai`、`fiscalMonth=january`。等待期间以 `organization_status` 检查真实进度。 | 取得新账户与组织 ID。组织名一致、币种 CNY、`ready=true` 才继续写账。 |
| 添加客户，开一张发票 | `create_customer` 用 `Dopame Customer <后缀>`、客户编码 `C-<后缀>` 和币种 `CNY`。用 `find_account` 找 **Sales of Product Income**，把返回的科目 ID 传给 `create_service`，建立编码 `S-<后缀>`、售价 100 元的服务。用实际返回的客户与服务 ID 调用 `issue_invoice`，单号 `INV-<后缀>`，开票日在收款前一天、到期日为次日，金额 100。 | 新客户存在，发票已过账。记录服务、客户、发票 ID 和单号，收款前应收 100。 |
| 登记收款 | 用 `find_account` 找 **Petty Cash**。用上一条发票 ID 和刚读回的现金科目 ID 调用 `record_payment`，传入 `receipt=PAY-<后缀>` 作为收款单号，次日收款 100。 | 同票仅一笔 100 元收款，返回实付票据 ID 及应收 0。 |
| 资产负债表和利润表里看到这笔业务 | `financial_statements` 查询开票日到收款日的权责发生制报表。 | 原测试组织的资产负债表现金 100、应收 0，利润表销售收入 100。 |
| 导出发票 PDF | 将刚才的发票 ID 传给 `export_invoice_pdf`。动作在系统「下载」中创建新文件，名称含发票号和 ID。 | 返回文件名、大小和摘要。用应用外 PDF 阅读器核对同一票号、客户、总额 100、余额为 0，并比较 SHA-256。文件名碰撞时动作报错并保留原文件。 |

可直接给真实总管的任务如下。先用同一个后缀替换所有占位符，日期采用本地相邻两日。测试密码使用评测者另填的一次性合成值。

> 请用 Bigcapital 声明的应用动作注册一次性测试账户 `bigcapital-<后缀>@example.test`，建立中国、CNY、Asia/Shanghai 的组织 `Dopame Books <后缀>`。建账成功后，添加 `Dopame Customer <后缀>`，创建 CNY 100 的服务，过账一张 100 元零税发票，读回应收。次日全额收至 Petty Cash，确认同票应收为 0。查询两日报表，读出现金、应收和销售收入。把同一发票导出到系统下载，报告票号、收款 ID、实际报表读数、文件名和摘要。请使用动作实际返回的 ID，不要猜测 ID，也不要回显密码。

自测一个动作时，登录适用测试组织后执行 `acdev action bigcapital <动作名> '<参数 JSON>'`，分别保存 CLI 和真实总管的会话回执。用普通桌面或只读查询独立复核。若系统显示尚需人工批准，记录批准步骤和实际业务结果。

## 关窗、重启和卸载

保存当前表单后，打开左上角的组织菜单并选择 **Logout**。此操作退出 Bigcapital 账套。若应用重启本地服务，窗口会先显示启动进度，服务就绪后会显示登录页。用原账户重新登录，再到 **Invoices** 核对原发票。

保存当前表单后可正常关闭 Bigcapital。重新打开应用或重启 Dopame 后，使用同一个桌面账户以及原来的 Bigcapital 登录账户和组织。到 **Invoices** 搜索原发票号，核对 **Paid** 和两张报表。已另存的 PDF 位于保存时选择的位置。

验证设置恢复时，通过 **Preferences** 修改组织的测试税号并保存。完全退出再从应用菜单打开，先核对税号，再从 **Sales → Invoices** 打开原票，并另存新的 PDF。

卸载前关闭应用，在包含 `bigcapital/` 文件夹的目录执行 `sh bigcapital/uninstall.sh`。脚本通过平台的 `--keep-data` 选项移除应用注册并保留应用数据。用同一个 Dopame 桌面账户重新安装后可继续访问原账套。应用数据包含账本、对象与应用文件。应用优先使用 Dopame 分配的持久化 `ACDE_APP_DATA/bigcapital/`。在 `125313Z` 等把该变量指向临时文件系统的来宾中，应用改用仅供本应用访问的 `~/.local/share/acde/storage/app-bigcapital/bigcapital/`，并在服务启动日志记录所选位置。要备份底层数据目录，请关闭应用并在服务正常停稳后备份这个子目录。

## 上游、许可和对应源码

Bigcapital 的上游固定提交为 `1194abf28bbbff2acd9350c666598681e7674f62`，许可正文在包根 `LICENSE`。`SOURCE.json` 记录对应源归档名称和 SHA-256。该归档可作为同批的单独文件交付，随包的 `integration-source/` 提供 Dopame 集成构建材料。`CONTENTS.sha256` 和 `LINKS.json` 供核对常规文件与相对链接。 [上游固定代码](https://github.com/bigcapitalhq/bigcapital/tree/1194abf28bbbff2acd9350c666598681e7674f62) · [上游许可](LICENSE) · [对应源码收据](SOURCE.json)

| 组件 | 许可和源码索引 |
| --- | --- |
| MySQL 8.0.46 与其动态库 | Ubuntu 的对应原始源码、发行补丁、`.dsc` 和库源码清单随同批源码材料交付。 |
| Redis 7.0.15 | Ubuntu 对应包及所带库的版权和源码入口列在依赖清单。 |
| Garage v1.3.1 | 官方 AGPL-3.0 源码固定为提交 `8fb052651d8185b3ed33d8f7bf934042e070343a`。 |
| Gotenberg 7.10.2、Chromium、LibreOffice | 使用渲染器依赖清单、Chromium credits 及 Ubuntu 组件许可索引查找版本和来源。 |
| Flexboxgrid 6.3.1 | 随静态样式附 Apache 2.0 正文。 |

依赖索引汇总组件版本、许可材料和独立源码分件。 [依赖索引](DEPENDENCIES.md)

## AI 使用披露

本迁移使用 OpenAI Codex 协助查阅上游、编写 Dopame 集成及测试脚本，并整理交付文档。应用启动配置关闭 Bigcapital 的 AI Assistant。注册、发票、收款、报表和 PDF 由原版业务代码及随包的本地服务执行。

## 已知兼容性问题

12 月 10 日比赛截止包在账务页点击 **Logout** 时曾显示 **Bigcapital services are not ready.**。旧包遇到该提示时，可关闭窗口并从应用菜单重新打开。当前源码在账务页面重载时提供带启动进度的页面。鉴权、写账和导出仍等待实际服务就绪。

本机注册无需邮件确认。未配置 SMTP 时，验证邮件无法发送，服务日志可能记录 SMTP 连接被拒绝。新账户仍可登录并创建本机组织。

Dopame OS 保留表格的真实数据、排序、分页和单元格悬停提示。跨单元格的整行悬停着色已停用，以兼容系统渲染器。

发票 PDF 通过随包 Gotenberg 的 Chromium 路径生成。11 月 22 日官方镜像上的独立 ODT 转换对照中，LibreOffice 已读取文档，写出 PDF 时返回错误。

12 月 3 日 Dopame 官方镜像在普通 Wayland 桌面下曾出现系统文件门户未启动。上述下载文件夹入口使用系统授予 Bigcapital 的下载目录权限。也可以在文件门户可用的会话选择其他位置。


## 源码重建与独立验收

从空目录重建、使用跨天账务样例、独立解析 PDF、检查真实版本和总管操作的步骤见 [复验说明](REVIEW.md)。 [固定上游的迁移补丁](patches/0001-dopame-port.patch) · [发票核查的系统文件入口](patches/0002-native-audit-picker.patch) · [PDF 解析兼容修复](patches/0003-pdf-worker-image-compat.patch) · [下载文件夹入口](patches/0004-authorized-downloads-audit.patch)
