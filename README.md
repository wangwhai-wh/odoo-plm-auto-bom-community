# PLM Auto BOM（Odoo 20 Community）

生产计划自动生成物料清单（BOM）、下推制造订单，并按库存核对缺料自动汇总采购申请。

![生产计划](docs/images/01-plan-list.png)

## 功能

- **生产计划单**：录入成品、计划数量与物料明细行，支持草稿/已确认/完成/取消四态。
- **自动 BOM**：确认计划时按明细汇总生成标准制造 BOM（`mrp.bom`）。
- **自动制造订单**：同步下推 `mrp.production`，与 BOM 一一对应。
- **缺料核对**：按仓库可用量（在手 − 预留 + 本计划自身预留）核对每行需求，汇总同子件后计算缺料。
- **采购申请**：缺料自动汇总成一张采购申请，采购确认后可下推采购订单（RFQ）。
- **权限**：User / Manager 两级，记录按公司隔离。

![计划表单](docs/images/02-plan-form.png)

## 安装

```bash
# 1. 放入 addons 目录
cp -r plm_auto_bom /opt/odoo-addons/

# 2. 升级并安装
sudo systemctl stop odoo
sudo -u odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d <db> -i plm_auto_bom --stop-after-init
sudo systemctl start odoo
```

依赖：`base`、`mail`、`mrp`、`purchase`、`stock`。

## 使用

1. 制造 → 生产计划 → 新建，填成品、数量、物料明细；
2. 保存后点「确认」，系统生成 BOM + 制造订单并核对缺料；
3. 表单右上「采购申请」按钮进入缺料申请，采购确认后下推 RFQ。

![采购申请](docs/images/03-purchase-request.png)

## 修复记录（20.0.1.1.0）

| 问题 | 影响 | 修复 |
| --- | --- | --- |
| 可用量重复扣减自身预留 | 库存刚好够料也判缺料，误生成采购申请 | `_get_available_qty()` 加回本计划 MO 自身预留（`stock.move.line` 按 `production_id` 汇总） |
| 缺料逐行比较 | 同一子件拆多行时缺料被漏算 | `_check_shortage()` 先按子件聚合需求再与可用量比较一次 |
| 申请行追加写入 | 重复核对导致申请行/采购订单翻倍 | 改为 `[Command.clear()] + 行命令` 整体重算，无缺料时清空并留言 |
| 无状态守卫 | 已确认计划可重复确认，重复下推 | `action_confirm` 限 draft，`recompute_shortage` 限 confirmed |

完整技术说明见 [docs/技术指南.md](docs/技术指南.md)，操作说明见 [docs/用户指南.md](docs/用户指南.md)。

## 多语言

- 内置 `i18n/zh_CN.po` 与 `i18n/plm_auto_bom.pot`：界面标签、按钮、报错与 chatter 消息均已汉化。
- 升级后刷新译文：`sudo -u odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d <db> -u plm_auto_bom --i18n-overwrite --stop-after-init`。
- 仓库内文档截图取自英文界面，中文环境下同样的按钮与提示显示为中文。

## 许可

LGPL-3.0，见 [LICENSE](LICENSE)。
