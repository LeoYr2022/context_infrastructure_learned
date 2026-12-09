# ==============================================================================
# verify_tcl_fixes.tcl
# 独立标准 Tcl 8.6 + Mock 验证脚本（保留原有 17 项测试并全面扩展）
#
# 区分测试性质：
#   - [标准 Tcl 实测]：纯 Tcl 8.6 语法、列表/数组作用域、字面路径比较、方括号引用与 eval
#   - [Mock 测试]：模拟 Genus get_db / connect_scan_chains / Legacy UI 属性查询接口
#   - 注：不替代 Genus / STA 实机验证
# ==============================================================================

puts "=== ActiveTcl version: [info patchlevel] ==="

set total_tests 0
set passed_tests 0

proc assert_true {expr_str msg} {
    global total_tests passed_tests
    incr total_tests
    set ok [uplevel 1 [list expr $expr_str]]
    if {$ok} {
        incr passed_tests
        puts "  \[PASS\] $msg"
    } else {
        puts "  \[FAIL\] $msg"
        error "Assertion failed: $msg"
    }
}

# ------------------------------------------------------------------------------
# 被测算法 1（P1-01）：规范化路径 + 字面层次段列表比较（零 glob、零正则）
#   杜绝 string match 把 [0] 解释为 glob 字符类（如 u_blk[0] 误匹配 u_blk0）
# ------------------------------------------------------------------------------
proc normalize_hier_path {p} {
    set p [string trim $p]
    set p [string trim $p "/"]
    regsub -all {/{2,}} $p "/" p
    return $p
}

proc path_is_under_literal {m_path inst_norm} {
    set m_segs [split [normalize_hier_path $m_path] "/"]
    set i_segs [split [normalize_hier_path $inst_norm] "/"]
    set m_len [llength $m_segs]
    set i_len [llength $i_segs]
    if {$i_len == 0 || $i_len > $m_len} { return 0 }
    set max_start [expr {$m_len - $i_len}]
    for {set s 0} {$s <= $max_start} {incr s} {
        if {[lrange $m_segs $s [expr {$s + $i_len - 1}]] eq $i_segs} {
            return 1
        }
    }
    return 0
}

# 在全局持久作用域（::mini_occ_seg_map / ::mini_occ_owner / ::mini_occ_assign_cnt）执行分配，
# 真实检验 array unset 在跨次调用时的清理效果
proc assign_mini_occ {edt_cfg mini_occ_paths} {
    global mini_occ_seg_map mini_occ_owner mini_occ_assign_cnt

    # 1. 显式清空全局持久数组，防止同一会话多次执行残留叠加
    array unset mini_occ_seg_map
    array unset mini_occ_owner
    array unset mini_occ_assign_cnt

    set cnt 0
    foreach raw_p $mini_occ_paths {
        set m_norm [normalize_hier_path $raw_p]
        set mini_occ_seg_map($m_norm) "ab_seg_mini_occ_${cnt}"
        set mini_occ_assign_cnt($m_norm) 0
        incr cnt
    }

    # 2. 校验兜底配置唯一性："." 仅允许用于单 EDT 全芯片模式
    set has_dot 0
    set edt_count 0
    set specific_entries [list]
    set aon_entries [list]
    set dot_entries [list]

    foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
        incr edt_count
        set inst_norm [normalize_hier_path $inst]
        if {$inst_norm eq "."} {
            set has_dot 1
            lappend dot_entries [list $name $inst_norm]
        } elseif {$inst_norm eq "u_aon_top"} {
            lappend aon_entries [list $name $inst_norm]
            lappend specific_entries [list $name $inst_norm 1 [string length $inst_norm]]
        } else {
            set depth [llength [split $inst_norm "/"]]
            lappend specific_entries [list $name $inst_norm $depth [string length $inst_norm]]
        }
    }

    if {$has_dot && $edt_count > 1} {
        error "Ambiguous edt_cfg: wildcard '.' cannot coexist with other EDT entries"
    }
    if {[llength $aon_entries] > 1} {
        error "Ambiguous edt_cfg: multiple u_aon_top entries found"
    }

    # 按层次深度降序、路径长度降序排序，确保嵌套子块优先命中更深层 EDT
    set specific_entries [lsort -command {apply {{a b} {
        set d1 [lindex $a 2]; set d2 [lindex $b 2]
        if {$d1 != $d2} { return [expr {$d2 - $d1}] }
        return [expr {[lindex $b 3] - [lindex $a 3]}]
    }}} $specific_entries]

    # 3. 第一轮：所有明确子块（含 u_aon_top 自身子树）按字面层次段列表匹配
    foreach m_norm [lsort [array names mini_occ_seg_map]] {
        set matched_depth -1
        set matched_owners [list]
        foreach entry $specific_entries {
            lassign $entry ename ein edepth _
            if {[path_is_under_literal $m_norm $ein]} {
                if {$matched_depth == -1} {
                    set matched_depth $edepth
                    lappend matched_owners $ename
                } elseif {$edepth == $matched_depth} {
                    lappend matched_owners $ename
                }
            }
        }
        foreach owner $matched_owners {
            lappend mini_occ_owner($owner) $mini_occ_seg_map($m_norm)
            incr mini_occ_assign_cnt($m_norm)
        }
    }

    # 4. 第二轮：唯一兜底项（单 EDT "." 或 u_aon_top）接管剩余未分配 Mini-OCC
    set fallback_name ""
    if {[llength $dot_entries] == 1} {
        set fallback_name [lindex [lindex $dot_entries 0] 0]
    } elseif {[llength $aon_entries] == 1} {
        set fallback_name [lindex [lindex $aon_entries 0] 0]
    }
    if {$fallback_name ne ""} {
        foreach m_norm [lsort [array names mini_occ_seg_map]] {
            if {$mini_occ_assign_cnt($m_norm) == 0} {
                lappend mini_occ_owner($fallback_name) $mini_occ_seg_map($m_norm)
                incr mini_occ_assign_cnt($m_norm)
            }
        }
    }

    # 5. 归属守恒校验
    set unassigned_cnt 0
    set duplicated_cnt 0
    foreach {m_norm c} [array get mini_occ_assign_cnt] {
        if {$c == 0} { incr unassigned_cnt }
        if {$c > 1}  { incr duplicated_cnt }
    }
    if {$unassigned_cnt > 0 || $duplicated_cnt > 0} {
        error "Mini-OCC ownership check failed: unassigned=$unassigned_cnt, duplicated=$duplicated_cnt"
    }

    # 6. 段名级唯一性与完整性校验
    array unset seen_seg
    set total_assigned 0
    foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
        if {[info exists mini_occ_owner($name)]} {
            foreach seg $mini_occ_owner($name) {
                if {[info exists seen_seg($seg)]} {
                    error "Duplicate segment in final connect list: $seg"
                }
                set seen_seg($seg) $name
                incr total_assigned
            }
        }
    }
    if {$total_assigned != [array size mini_occ_seg_map]} {
        error "Total segment mismatch: assigned=$total_assigned, expected=[array size mini_occ_seg_map]"
    }

    return [array get mini_occ_owner]
}

# ------------------------------------------------------------------------------
# 被测算法 2（P1-02）：两阶段 segment 对象解析、基数校验与全局唯一性校验
#   全部 EDT 校验通过后，才开始执行 connect_scan_chains
# ------------------------------------------------------------------------------
proc validate_and_connect_occ_chains {edt_cfg} {
    global mini_occ_seg_map mini_occ_owner
    array unset final_occ_objs
    array unset seen_obj
    set resolved_mini_cnt 0

    # Phase 1: 逐 EDT 解析对象并执行基数/唯一性/完整性校验（不触碰网表连接）
    foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
        set blk_objs [mock_get_db_scan_segments "block" $name]
        set edt_objs [list]
        foreach obj $blk_objs {
            if {[info exists seen_obj($obj)]} {
                error "Duplicate scan_segment object across EDTs: $obj (prev=$seen_obj($obj), curr=$name)"
            }
            set seen_obj($obj) $name
            lappend edt_objs $obj
        }

        if {[info exists mini_occ_owner($name)]} {
            foreach seg_n $mini_occ_owner($name) {
                set seg_objs [mock_get_db_scan_segments "exact" $seg_n]
                set card [llength $seg_objs]
                if {$card == 0} {
                    error "Cardinality check failed: scan_segment '$seg_n' returned 0 objects"
                } elseif {$card > 1} {
                    error "Cardinality check failed: scan_segment '$seg_n' returned $card objects ($seg_objs), expected 1"
                }
                set obj [lindex $seg_objs 0]
                if {[info exists seen_obj($obj)]} {
                    error "Duplicate resolved Mini-OCC object: $obj (prev=$seen_obj($obj), curr=$name)"
                }
                set seen_obj($obj) $name
                lappend edt_objs $obj
                incr resolved_mini_cnt
            }
        }
        set final_occ_objs($name) $edt_objs
    }

    if {$resolved_mini_cnt != [array size mini_occ_seg_map]} {
        error "Completeness check failed: resolved_mini=$resolved_mini_cnt, expected=[array size mini_occ_seg_map]"
    }

    # Phase 2: 全部 EDT 校验通过后，才统一执行 connect_scan_chains
    foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
        if {[llength $final_occ_objs($name)]} {
            mock_connect_scan_chains "occ_chain_${name}" $final_occ_objs($name)
        }
    }
    return [array get final_occ_objs]
}

# ------------------------------------------------------------------------------
# 被测算法 3（P1-03）：完整 foreach BIST SDC 生成器 + 数量守恒校验
# ------------------------------------------------------------------------------
proc generate_bist_brc_sdc {design_prefix pins_bist_brc} {
    set sdc_lines [list]
    set bist_brc_num 0
    set eligible_pins 0
    set skipped_bist_pins [list]

    foreach pin_el $pins_bist_brc {
        if {![llength [mock_fanout $pin_el]]} {
            continue
        }
        incr eligible_pins
        set pin_name [mock_vname $pin_el]
        set ck_on_pin [mock_get_attr_clocks $pin_el]
        if {![llength $ck_on_pin]} {
            lappend skipped_bist_pins [list $pin_name "" NO_CLOCK]
            continue
        }
        if {[llength $ck_on_pin] > 1} {
            set min_p_ck [lindex $ck_on_pin 0]
            set min_p [mock_get_attr_period $min_p_ck]
            foreach ck_el $ck_on_pin {
                set now_p [mock_get_attr_period $ck_el]
                if {$now_p < $min_p} {
                    set min_p_ck $ck_el
                    set min_p $now_p
                }
            }
            set ck_on_pin $min_p_ck
        }
        set cksrc [mock_get_attr_base_name $ck_on_pin]
        set src_objs [mock_get_clock_sources $cksrc]
        set n_src [llength $src_objs]
        if {$n_src == 0} {
            lappend skipped_bist_pins [list $pin_name $cksrc NO_SOURCE]
            continue
        } elseif {$n_src > 1} {
            lappend skipped_bist_pins [list $pin_name $cksrc MULTI_SOURCE $src_objs]
            continue
        }

        set src_s [lindex $src_objs 0]
        set src_name [mock_vname $src_s]
        if {[string match "*/ports_*" $src_s]} {
            set src_cmd [format {[get_ports %s]} [list $src_name]]
        } else {
            set src_cmd [format {[get_pins %s]} [list $src_name]]
        }
        set target_cmd [format {[get_pins %s]} [list $pin_name]]
        set gen_clk [format {clk_bist_brc_%s_%d} $design_prefix $bist_brc_num]
        lappend sdc_lines [format {create_generated_clock -name %s -source %s -divide_by 1 -combinational -master_clock %s -add %s} \
            [list $gen_clk] $src_cmd [list $cksrc] $target_cmd]
        incr bist_brc_num
    }

    # 守恒断言：eligible == generated + skipped
    if {$eligible_pins != ($bist_brc_num + [llength $skipped_bist_pins])} {
        error "SDC conservation failed: eligible=$eligible_pins != generated=$bist_brc_num + skipped=[llength $skipped_bist_pins]"
    }

    if {$bist_brc_num > 0} {
        lappend sdc_lines [format {set_clock_groups -asynchronous -group [get_clocks %s] -name %s} \
            [list "clk_bist_brc_${design_prefix}_*"] [list "clk_bist_${design_prefix}_async_to_others"]]
    }
    if {$bist_brc_num > 1} {
        set grp_parts [list]
        for {set i 0} {$i < $bist_brc_num} {incr i} {
            lappend grp_parts [format {-group [get_clocks %s]} [list "clk_bist_brc_${design_prefix}_${i}"]]
        }
        lappend sdc_lines [format {set_clock_groups -asynchronous %s -name %s} \
            [join $grp_parts " "] [list "clk_bist_${design_prefix}_async_to_each_other"]]
    }

    return [list $eligible_pins $bist_brc_num $skipped_bist_pins $sdc_lines]
}

# ==============================================================================
# Test Suite 1: Mini-OCC 归属算法 [标准 Tcl 实测]（保留原 1.1–1.8 + 扩展 1.9–1.11）
# ==============================================================================
puts "\n--- Test Suite 1: Mini-OCC Ownership Algorithm \[标准 Tcl 实测\] ---"

# Case 1.1: 正常多块 + 顶层剩余归 AON
set cfg_normal {
    edt_mcu  180 220 834 5 2 u_block_top/u_mcu_top  sm
    edt_bt   180 220 584 2 1 u_block_top/u_bt_top   sm
    edt_sens 180 220 201 2 1 u_block_top/u_sens_top sm
    edt_aon  180 220 57  1 1 u_aon_top              sm
}
set minis_normal {
    u_block_top/u_bt_top/u_m0_tessent_sib_sti_inst
    u_aon_top/u_m1_tessent_sib_sti_inst
    u_top_glue/u_m2_tessent_sib_sti_inst
}
array unset res1; array set res1 [assign_mini_occ $cfg_normal $minis_normal]
assert_true {$res1(edt_bt) eq "ab_seg_mini_occ_0"} "1.1 Normal: bt gets m0"
assert_true {[lsort $res1(edt_aon)] eq "ab_seg_mini_occ_1 ab_seg_mini_occ_2"} "1.1 Normal: aon gets own m1 + top_glue m2"

# Case 1.2: 左边界重名防护 (notu_bt_top 不得匹配 u_bt_top)
set minis_prefix {
    u_bt_top/u_ok_tessent_sib_sti_inst
    notu_bt_top/u_bad_tessent_sib_sti_inst
}
set cfg_prefix {
    edt_bt  180 220 584 2 1 u_bt_top  sm
    edt_aon 180 220 57  1 1 u_aon_top sm
}
array unset res2; array set res2 [assign_mini_occ $cfg_prefix $minis_prefix]
assert_true {$res2(edt_bt) eq "ab_seg_mini_occ_0"} "1.2 Left boundary: u_bt_top matches only u_bt_top/..."
assert_true {$res2(edt_aon) eq "ab_seg_mini_occ_1"} "1.2 Left boundary: notu_bt_top NOT stolen by edt_bt, falls back to aon"

# Case 1.3: 嵌套子块 (u_block_top 与 u_block_top/u_bt_top 共存，最深前缀优先)
set cfg_nested {
    edt_blk 180 220 500 2 1 u_block_top          sm
    edt_bt  180 220 584 2 1 u_block_top/u_bt_top sm
    edt_aon 180 220 57  1 1 u_aon_top            sm
}
set minis_nested {
    u_block_top/u_bt_top/u_in_bt_tessent_sib_sti_inst
    u_block_top/u_other/u_in_blk_tessent_sib_sti_inst
}
array unset res3; array set res3 [assign_mini_occ $cfg_nested $minis_nested]
assert_true {$res3(edt_bt) eq "ab_seg_mini_occ_0"} "1.3 Nested: deeper u_block_top/u_bt_top wins its own mini-occ"
assert_true {$res3(edt_blk) eq "ab_seg_mini_occ_1"} "1.3 Nested: parent u_block_top gets sibling mini-occ"

# Case 1.4: 同一全局持久作用域连续执行两次（预先注入脏数据，检验 global array unset 清理）
set ::mini_occ_owner(edt_bt) "STALE_SEG_FROM_PREV_RUN"
set ::mini_occ_seg_map(stale/path) "STALE_SEG"
array unset res4a; array set res4a [assign_mini_occ $cfg_prefix $minis_prefix]
array unset res4b; array set res4b [assign_mini_occ $cfg_prefix $minis_prefix]
assert_true {$res4a(edt_bt) eq "ab_seg_mini_occ_0" && $res4b(edt_bt) eq "ab_seg_mini_occ_0" && [llength $::mini_occ_owner(edt_bt)] == 1 && ![info exists ::mini_occ_seg_map(stale/path)]} "1.4 Persistent global scope repeated run: stale data purged & no {SEG SEG}"

# Case 1.5: 全排列顺序无关性（完全相同的 4 个 EDT 的全部 4! = 24 种排列）
proc permute {lst} {
    if {[llength $lst] <= 1} { return [list $lst] }
    set result [list]
    for {set i 0} {$i < [llength $lst]} {incr i} {
        set elem [lindex $lst $i]
        set rest [lreplace $lst $i $i]
        foreach p [permute $rest] {
            lappend result [linsert $p 0 $elem]
        }
    }
    return $result
}
set four_edts {
    {edt_mcu  180 220 834 5 2 u_block_top/u_mcu_top  sm}
    {edt_bt   180 220 584 2 1 u_block_top/u_bt_top   sm}
    {edt_sens 180 220 201 2 1 u_block_top/u_sens_top sm}
    {edt_aon  180 220 57  1 1 u_aon_top              sm}
}
set minis_4 {
    u_block_top/u_mcu_top/u_m0_tessent_sib_sti_inst
    u_block_top/u_bt_top/u_m1_tessent_sib_sti_inst
    u_block_top/u_sens_top/u_m2_tessent_sib_sti_inst
    u_aon_top/u_m3_tessent_sib_sti_inst
    u_top_glue/u_m4_tessent_sib_sti_inst
}
set all_perms [permute $four_edts]
set perm_ok 1
foreach perm $all_perms {
    set flat_cfg [list]
    foreach row $perm { lappend flat_cfg {*}$row }
    array unset rp; array set rp [assign_mini_occ $flat_cfg $minis_4]
    if {$rp(edt_mcu) ne "ab_seg_mini_occ_0" ||
        $rp(edt_bt) ne "ab_seg_mini_occ_1" ||
        $rp(edt_sens) ne "ab_seg_mini_occ_2" ||
        [lsort $rp(edt_aon)] ne "ab_seg_mini_occ_3 ab_seg_mini_occ_4"} {
        set perm_ok 0
        break
    }
}
assert_true {[llength $all_perms] == 24 && $perm_ok == 1} "1.5 Order invariance: all 24 permutations (4!) of exact same 4 EDTs yield identical ownership"

# Case 1.6: "." 与其它分块共存必须显式报错（无论顺序）
set cfg_dot_aon1 {
    edt_all 180 220 500 2 1 .         sm
    edt_aon 180 220 57  1 1 u_aon_top sm
}
set cfg_dot_aon2 {
    edt_aon 180 220 57  1 1 u_aon_top sm
    edt_all 180 220 500 2 1 .         sm
}
set c1 [catch {assign_mini_occ $cfg_dot_aon1 $minis_prefix} err1]
set c2 [catch {assign_mini_occ $cfg_dot_aon2 $minis_prefix} err2]
assert_true {$c1 == 1} "1.6 Ambiguous ('.' before AON) rejected: $err1"
assert_true {$c2 == 1} "1.6 Ambiguous (AON before '.') rejected: $err2"

# Case 1.7: 无兜底条目导致未分配时必须报错
set cfg_no_fallback {
    edt_bt 180 220 584 2 1 u_bt_top sm
}
set c3 [catch {assign_mini_occ $cfg_no_fallback $minis_prefix} err3]
assert_true {$c3 == 1 && [string match "*unassigned=1*" $err3]} "1.7 Unassigned mini-occ rejected: $err3"

# Case 1.8: 同深度重名 EDT 冲突（重复分配）必须报错
set cfg_dup {
    edt_bt1 180 220 584 2 1 u_bt_top sm
    edt_bt2 180 220 584 2 1 u_bt_top sm
}
set c4 [catch {assign_mini_occ $cfg_dup {u_bt_top/u_m0_tessent_sib_sti_inst}} err4]
assert_true {$c4 == 1 && [string match "*duplicated=1*" $err4]} "1.8 Duplicated assignment rejected: $err4"

# Case 1.9 (P1-01 新增): 数组实例 u_blk[0] 与 u_blk0 不得因 glob 误匹配
set cfg_arr {
    edt_blk0_arr 180 220 300 2 1 {u_blk[0]} sm
    edt_blk0_lit 180 220 300 2 1 u_blk0     sm
    edt_aon      180 220 57  1 1 u_aon_top  sm
}
set minis_arr {
    {u_blk[0]/u_m0_tessent_sib_sti_inst}
    {u_blk0/u_m1_tessent_sib_sti_inst}
    {u_blk[1]/u_m2_tessent_sib_sti_inst}
}
array unset res9; array set res9 [assign_mini_occ $cfg_arr $minis_arr]
assert_true {$res9(edt_blk0_arr) eq "ab_seg_mini_occ_0"} "1.9 Array literal: u_blk\[0\] matches ONLY u_blk\[0\]/..."
assert_true {$res9(edt_blk0_lit) eq "ab_seg_mini_occ_1"} "1.9 Array literal: u_blk0 matches ONLY u_blk0/... (no glob collision)"
assert_true {$res9(edt_aon) eq "ab_seg_mini_occ_2"} "1.9 Array literal: u_blk\[1\] falls back to aon"

# Case 1.10 (P1-01 新增): 嵌套数组实例 u_top/u_blk[0] 与 u_top/u_blk[0]/u_sub[1]
set cfg_nested_arr {
    edt_p   180 220 300 2 1 {u_top/u_blk[0]}          sm
    edt_c   180 220 300 2 1 {u_top/u_blk[0]/u_sub[1]} sm
    edt_aon 180 220 57  1 1 u_aon_top                 sm
}
set minis_nested_arr {
    {u_top/u_blk[0]/u_sub[1]/u_m0_tessent_sib_sti_inst}
    {u_top/u_blk[0]/u_sub1/u_m1_tessent_sib_sti_inst}
    {u_top/u_blk0/u_sub[1]/u_m2_tessent_sib_sti_inst}
}
array unset res10; array set res10 [assign_mini_occ $cfg_nested_arr $minis_nested_arr]
assert_true {$res10(edt_c) eq "ab_seg_mini_occ_0"} "1.10 Nested array: deeper u_blk\[0\]/u_sub\[1\] wins m0"
assert_true {$res10(edt_p) eq "ab_seg_mini_occ_1"} "1.10 Nested array: u_blk\[0\]/u_sub1 goes to parent u_blk\[0\] (not u_sub\[1\])"
assert_true {$res10(edt_aon) eq "ab_seg_mini_occ_2"} "1.10 Nested array: u_blk0/u_sub\[1\] NOT stolen by u_blk\[0\], falls back to aon"

# ==============================================================================
# Test Suite 2 (P1-02 新增): 最终 segment 对象基数/唯一性/两阶段门禁 [Mock 测试]
# ==============================================================================
puts "\n--- Test Suite 2: Final Segment Cardinality & Two-Phase Gate \[Mock 测试\] ---"

set ::mock_connect_log [list]
proc mock_connect_scan_chains {chain objs} {
    lappend ::mock_connect_log [list $chain $objs]
}

# 准备有效归属
assign_mini_occ $cfg_prefix $minis_prefix

# Case 2.1: 正常每段返回 1 个唯一对象 -> 两阶段通过并执行 connect_scan_chains
set ::mock_connect_log [list]
proc mock_get_db_scan_segments {mode key} {
    if {$mode eq "block"} { return [list "scan_segment:top/ab_seg_${key}_occ0"] }
    return [list "scan_segment:top/${key}"]
}
array unset conn_ok; array set conn_ok [validate_and_connect_occ_chains $cfg_prefix]
assert_true {[llength $::mock_connect_log] == 2} "2.1 Mock cardinality=1: all EDTs validated then connected (2 chains)"

# Case 2.2: 某段返回 0 个对象 -> 报错且 connect_scan_chains 调用次数为 0
set ::mock_connect_log [list]
proc mock_get_db_scan_segments {mode key} {
    if {$mode eq "block"} { return [list "scan_segment:top/ab_seg_${key}_occ0"] }
    if {$key eq "ab_seg_mini_occ_1"} { return [list] }
    return [list "scan_segment:top/${key}"]
}
set c_zero [catch {validate_and_connect_occ_chains $cfg_prefix} err_zero]
assert_true {$c_zero == 1 && [string match "*returned 0 objects*" $err_zero] && [llength $::mock_connect_log] == 0} "2.2 Mock cardinality=0 rejected before any connect_scan_chains: $err_zero"

# Case 2.3: 某段返回 >1 个对象 -> 报错且 connect_scan_chains 调用次数为 0
set ::mock_connect_log [list]
proc mock_get_db_scan_segments {mode key} {
    if {$mode eq "block"} { return [list "scan_segment:top/ab_seg_${key}_occ0"] }
    if {$key eq "ab_seg_mini_occ_0"} { return [list "scan_segment:top/segA" "scan_segment:top/segB"] }
    return [list "scan_segment:top/${key}"]
}
set c_multi [catch {validate_and_connect_occ_chains $cfg_prefix} err_multi]
assert_true {$c_multi == 1 && [string match "*returned 2 objects*" $err_multi] && [llength $::mock_connect_log] == 0} "2.3 Mock cardinality>1 rejected before any connect_scan_chains: $err_multi"

# Case 2.4: 跨 EDT 实际对象句柄重复 -> 报错且 connect_scan_chains 调用次数为 0
set ::mock_connect_log [list]
proc mock_get_db_scan_segments {mode key} {
    if {$mode eq "block"} { return [list "scan_segment:top/SHARED_OCC_OBJ"] }
    return [list "scan_segment:top/${key}"]
}
set c_dupobj [catch {validate_and_connect_occ_chains $cfg_prefix} err_dupobj]
assert_true {$c_dupobj == 1 && [string match "*Duplicate scan_segment object*" $err_dupobj] && [llength $::mock_connect_log] == 0} "2.4 Mock cross-EDT duplicate object rejected before any connect_scan_chains: $err_dupobj"

# ==============================================================================
# Test Suite 3 (P1-03 扩展): 完整 foreach SDC 生成器 + 守恒 + 模拟回读 [Mock 测试 + 标准 Tcl 实测]
# ==============================================================================
puts "\n--- Test Suite 3: Full foreach SDC Generator & Safe Quoting \[Mock + 标准 Tcl 实测\] ---"

proc mock_fanout {p} {
    if {$p eq "pin_no_fo"} { return {} }
    return {load_ff/CK}
}
proc mock_vname {obj} {
    switch -- $obj {
        "pin_no_clk"    { return {u_bist_nc/u_buf/Y} }
        "pin_no_src"    { return {u_bist_ns/u_buf/Y} }
        "pin_multi_src" { return {u_bist_ms/u_buf/Y} }
        "pin_ok_0"      { return {u_bist[0]/u_buf/Y} }
        "pin_ok_1"      { return {u_bist[1]/u_buf/Y} }
        "/designs/top/ports_in/clk[2]"     { return {clk[2]} }
        "/designs/top/u_pll/clk_div[1]"    { return {u_pll/clk_div[1]} }
        default { return $obj }
    }
}
proc mock_get_attr_clocks {p} {
    switch -- $p {
        "pin_no_clk"    { return {} }
        "pin_no_src"    { return {ck_nosrc} }
        "pin_multi_src" { return {ck_multisrc} }
        "pin_ok_0"      { return {ck_slow ck_fast} }
        "pin_ok_1"      { return {ck_div} }
        default { return {} }
    }
}
proc mock_get_attr_period {ck} {
    switch -- $ck {
        "ck_slow" { return 10.0 }
        "ck_fast" { return 2.5 }
        default   { return 5.0 }
    }
}
proc mock_get_attr_base_name {ck} { return $ck }
proc mock_get_clock_sources {ck} {
    switch -- $ck {
        "ck_nosrc"    { return {} }
        "ck_multisrc" { return {/designs/top/ports_in/clk[0] /designs/top/ports_in/clk[1]} }
        "ck_fast"     { return {/designs/top/ports_in/clk[2]} }
        "ck_div"      { return {/designs/top/u_pll/clk_div[1]} }
        default       { return {} }
    }
}

# Mock STA commands for standard Tcl 8.6 eval verification
set ::eval_clocks_created [list]
set ::eval_groups_created [list]
proc get_ports  {name} { return "PORT<$name>" }
proc get_pins   {name} { return "PIN<$name>" }
proc get_clocks {name} { return "CLK<$name>" }
proc create_generated_clock {args} { lappend ::eval_clocks_created $args }
proc set_clock_groups {args} { lappend ::eval_groups_created $args }

set multi_pins {pin_no_fo pin_no_clk pin_no_src pin_multi_src pin_ok_0 pin_ok_1}
lassign [generate_bist_brc_sdc "sys" $multi_pins] elig gen skipped sdc_lines

assert_true {$elig == 5 && $gen == 2 && [llength $skipped] == 3} "3.1 Multi-pin conservation: eligible(5) == generated(2) + skipped(3)"
assert_true {[lindex [lindex $skipped 0] 2] eq "NO_CLOCK"} "3.2 Skip reason 1 classified as NO_CLOCK"
assert_true {[lindex [lindex $skipped 1] 2] eq "NO_SOURCE"} "3.3 Skip reason 2 classified as NO_SOURCE"
assert_true {[lindex [lindex $skipped 2] 2] eq "MULTI_SOURCE"} "3.4 Skip reason 3 classified as MULTI_SOURCE"

# 真实 eval 全部生成的 SDC 语句，验证带 [2] / [0] / [1] 的行在标准 Tcl 8.6 下零命令替换报错
set ::eval_clocks_created [list]
set ::eval_groups_created [list]
foreach sline $sdc_lines {
    eval $sline
}
assert_true {[llength $::eval_clocks_created] == 2 && [llength $::eval_groups_created] == 2} "3.5 All 4 generated SDC lines eval cleanly in Tcl 8.6 (2 gen_clocks + 2 clock_groups)"
set c0_str [lindex $::eval_clocks_created 0]
set c1_str [lindex $::eval_clocks_created 1]
assert_true {[string first {PORT<clk[2]>} $c0_str] >= 0 && [string first {PIN<u_bist[0]/u_buf/Y>} $c0_str] >= 0 && [string first {ck_fast} $c0_str] >= 0} "3.6 Pin 0 picked min-period ck_fast and safely quoted clk\[2\] & u_bist\[0\]/u_buf/Y"
assert_true {[string first {PIN<u_pll/clk_div[1]>} $c1_str] >= 0 && [string first {PIN<u_bist[1]/u_buf/Y>} $c1_str] >= 0} "3.7 Pin 1 safely quoted pin source u_pll/clk_div\[1\] & u_bist\[1\]/u_buf/Y"

# ==============================================================================
# Test Suite 4: 标准 Tcl 方括号 format 构造验证 [标准 Tcl 实测]
# ==============================================================================
puts "\n--- Test Suite 4: Standard Tcl Bus Pin Formatting \[标准 Tcl 实测\] ---"
set edt_name "u_top/u_edt_bt_inst"
set i 3
set p_in [format {%s/edt_scan_in[%d]} $edt_name $i]
assert_true {$p_in eq {u_top/u_edt_bt_inst/edt_scan_in[3]}} "4.1 format produces exact pin string without invoking command '3'"

puts "\n=== Summary: $passed_tests / $total_tests tests PASSED ==="
