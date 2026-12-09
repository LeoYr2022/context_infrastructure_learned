# 独立验证记录（`2010` DFT Chain 分析与修复代码）

- **验证脚本**：[verify_tcl_fixes.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/deep_dive/verify_tcl_fixes.tcl)
- **本机 Tcl 解释器**：`C:\ActiveTcl\bin\tclsh.exe`（`ActiveTcl 8.6.13`）
- **原始脚本状态**：[dft_chain_sys_top_wrap_2010.tcl](file:///d:/context-infrastructure/adhoc_jobs/2010/scr/dft_chain_sys_top_wrap_2010.tcl) 保持只读，未做任何修改。

---

## 一、五类证据与验证状态总览

> 原则：严格区分纯标准 Tcl 实测与 Mock 测试；未执行的 Genus / STA 实机测试一律标记为 **⏳ 未执行（待 Genus / STA 实机验证）**，绝不标为通过。

| 证据类别 | 覆盖内容 | 验证状态 |
|---|---|---|
| **1. 标准 Tcl 8.6 实测** | Mini-OCC 归属算法 10 组场景（正常多块、`notu_bt_top` 左边界重名、嵌套子块、全局持久作用域脏数据清理与重复执行、完全相同 4 个 EDT 全部 `4! = 24` 种排列、`.` 歧义拒绝、未分配、同深度重复分配、`u_blk[0]` vs `u_blk0` 数组实例字面匹配、嵌套数组实例 `u_blk[0]/u_sub[1]`）；`format` 构造总线引脚；SDC 生成语句在 Tcl 8.6 下 `eval` 零命令替换报错 | ✅ **19 / 19 通过**（`ActiveTcl 8.6.13`） |
| **2. Mock 测试** | 模拟 `get_db scan_segments` 返回 `0`、`1`、`>1` 个对象及跨 EDT 重复对象句柄时的两阶段门禁（校验失败则 `connect_scan_chains` 调用次数为 `0`）；模拟 Legacy UI `fanout`/`get_attr`/`get_property`/`vname` 执行 6 个多 pin 连续 SDC 生成、`NO_CLOCK`/`NO_SOURCE`/`MULTI_SOURCE` 分类及 `eligible == generated + skipped` 守恒 | ✅ **11 / 11 通过**（`ActiveTcl 8.6.13` Mock） |
| **3. Genus 22.1 手册事实** | `define_scan_abstract_segment`（`p.141–143`）、`dft_exclude_tdrc_fail_seg`（`p.142, 152`）、`dft_identify_top_level_test_clocks`（`p.149`）、`dft_dont_scan` 继承（`p.187–189`）、`add_user_test_point`（`p.228–229`）、`Table 9-1/9-2` 与 `Figures 9-19~9-22`（`p.322–340`）、`define_scan_fixed_segment` / `ORDERED`（`p.353, 404`）、`connect_scan_chains -incremental`（`p.376`）、`convert_to_scan` / `DFT-512`（`p.289, 985, 1112`） | ✅ **已核对手册原文与原图** |
| **4. 工程推断** | OCC `clock`/`slow_clock`/`ltest_clk` 电路角色、通道 0 隔离意图、TCK mux 低功耗门控（`_lp_`）在芯片功能态的选通极性、`C24` 规则背景、`CPR @ bist` 时钟树同源语义 | ℹ️ **推断结论（已在各专题显式标注）** |
| **5. Genus / STA 实机验证** | `DFT-006`（Genus 是否拦截 `[0]`/`[$i]` 总线下标）、`DFT-007`（L348/L356 `inst:` 句柄拼接行为）、`DFT-008`（L502/L510 `.name==$module` 匹配是否为空）、`DFT-009`（`-chains *_chain_*` 通配符）、`DFT-010`（`eval_legacy` 传 CUI 列表）、`bist_brc.sdc` 在目标 STA 工具中 `read_sdc` 匹配率、Mermaid 在 IDE 预览窗的目视检查 | ⏳ **未执行（待 Genus / STA 实机与 IDE 目视验证）** |

---

## 二、ActiveTcl 8.6.13 实测与 Mock 测试实际输出（共 30 / 30 通过）

执行命令：

```powershell
C:\ActiveTcl\bin\tclsh.exe d:\context-infrastructure\adhoc_jobs\2010\deep_dive\verify_tcl_fixes.tcl
```

实际输出（原样摘录）：

```text
=== ActiveTcl version: 8.6.13 ===

--- Test Suite 1: Mini-OCC Ownership Algorithm [标准 Tcl 实测] ---
  [PASS] 1.1 Normal: bt gets m0
  [PASS] 1.1 Normal: aon gets own m1 + top_glue m2
  [PASS] 1.2 Left boundary: u_bt_top matches only u_bt_top/...
  [PASS] 1.2 Left boundary: notu_bt_top NOT stolen by edt_bt, falls back to aon
  [PASS] 1.3 Nested: deeper u_block_top/u_bt_top wins its own mini-occ
  [PASS] 1.3 Nested: parent u_block_top gets sibling mini-occ
  [PASS] 1.4 Persistent global scope repeated run: stale data purged & no {SEG SEG}
  [PASS] 1.5 Order invariance: all 24 permutations (4!) of exact same 4 EDTs yield identical ownership
  [PASS] 1.6 Ambiguous ('.' before AON) rejected: Ambiguous edt_cfg: wildcard '.' cannot coexist with other EDT entries
  [PASS] 1.6 Ambiguous (AON before '.') rejected: Ambiguous edt_cfg: wildcard '.' cannot coexist with other EDT entries
  [PASS] 1.7 Unassigned mini-occ rejected: Mini-OCC ownership check failed: unassigned=1, duplicated=0
  [PASS] 1.8 Duplicated assignment rejected: Mini-OCC ownership check failed: unassigned=0, duplicated=1
  [PASS] 1.9 Array literal: u_blk[0] matches ONLY u_blk[0]/...
  [PASS] 1.9 Array literal: u_blk0 matches ONLY u_blk0/... (no glob collision)
  [PASS] 1.9 Array literal: u_blk[1] falls back to aon
  [PASS] 1.10 Nested array: deeper u_blk[0]/u_sub[1] wins m0
  [PASS] 1.10 Nested array: u_blk[0]/u_sub1 goes to parent u_blk[0] (not u_sub[1])
  [PASS] 1.10 Nested array: u_blk0/u_sub[1] NOT stolen by u_blk[0], falls back to aon

--- Test Suite 2: Final Segment Cardinality & Two-Phase Gate [Mock 测试] ---
  [PASS] 2.1 Mock cardinality=1: all EDTs validated then connected (2 chains)
  [PASS] 2.2 Mock cardinality=0 rejected before any connect_scan_chains: Cardinality check failed: scan_segment 'ab_seg_mini_occ_1' returned 0 objects
  [PASS] 2.3 Mock cardinality>1 rejected before any connect_scan_chains: Cardinality check failed: scan_segment 'ab_seg_mini_occ_0' returned 2 objects (scan_segment:top/segA scan_segment:top/segB), expected 1
  [PASS] 2.4 Mock cross-EDT duplicate object rejected before any connect_scan_chains: Duplicate scan_segment object across EDTs: scan_segment:top/SHARED_OCC_OBJ (prev=edt_bt, curr=edt_aon)

--- Test Suite 3: Full foreach SDC Generator & Safe Quoting [Mock + 标准 Tcl 实测] ---
  [PASS] 3.1 Multi-pin conservation: eligible(5) == generated(2) + skipped(3)
  [PASS] 3.2 Skip reason 1 classified as NO_CLOCK
  [PASS] 3.3 Skip reason 2 classified as NO_SOURCE
  [PASS] 3.4 Skip reason 3 classified as MULTI_SOURCE
  [PASS] 3.5 All 4 generated SDC lines eval cleanly in Tcl 8.6 (2 gen_clocks + 2 clock_groups)
  [PASS] 3.6 Pin 0 picked min-period ck_fast and safely quoted clk[2] & u_bist[0]/u_buf/Y
  [PASS] 3.7 Pin 1 safely quoted pin source u_pll/clk_div[1] & u_bist[1]/u_buf/Y

--- Test Suite 4: Standard Tcl Bus Pin Formatting [标准 Tcl 实测] ---
  [PASS] 4.1 format produces exact pin string without invoking command '3'

=== Summary: 30 / 30 tests PASSED ===
```
