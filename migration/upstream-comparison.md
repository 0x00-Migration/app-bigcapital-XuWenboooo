# Bigcapital 加分候选与上游对照

比较对象为完整的 Bigcapital `1194abf28bbbff2acd9350c666598681e7674f62`。下表以该版本已有接口、页面和模板为起点。四项独立开发在发票详情内，基础候选可单独构建。新增界面和组件测试均须经过安装包验收后再登记预计加分。

| 候选 | 上游已有实现 | 拟增加的用户操作与可验证差异 |
|---|---|---|
| 跨单据追溯 | `InvoiceGLEntriesTable.tsx` 打开单张发票的总账分录，`InvoicePaymentTransactionsTable.tsx` 列出分配到它的收款，另一个收款抽屉显示收款分录。两张财务报表提供组织级汇总。 | 一次读取当前发票和全部关联收款的真实分录，逐项列出科目、借贷、凭证以及两张报表对应科目在期间的实际余额。区分整笔收款与分配给本发票的数额。 |
| PDF 与账簿差异 | `SaleInvoicePdf.service.ts` 根据模板生成 PDF；`InvoicePdfPreviewDialog` 提供预览。 | 选择从应用外取回的 PDF，离线逐页提取文字与位置，分别比对发票号、账单客户及带币种的总额，列出无法识别或不符的字段。 |
| 指定日期的单张发票回款回放 | `GetInvoicePayments.service.ts` 按日期列收款；`ARAgingSummary` 生成客户级账龄。 | 任意截止日重建单张发票每次收款后的累计未收，指出到当日的逾期天数。识别含核销、贷项或资料不完整的单据。 |
| 封账后变更核查 | `AuditLog` 记录实体事件，`ReconciliationStatus` 提供银行对账报告。 | 用户保存当前组织和发票的本地核查基准。应用退出或过账修改后，重新取数并与基准比对，逐项标出发票、收款及凭证差异，拒绝跨组织或错发票比对。 |

源码位置分别在 `packages/webapp/src/containers/Drawers`、`packages/server/src/modules/SaleInvoices` 与 `packages/server/src/modules/FinancialStatements/modules`。正式复验应使用同一张真实 100 元无税发票，在收款前保存基准，收款后核对变化，再重启核对无变化。PDF 校验须同时保留原始文件和故意选错的另一张发票作为反例。
