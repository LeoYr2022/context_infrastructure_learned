#----------------------------------------------------------------------------------------------------------------------
# Please Attention : if scr interrupt, please add foreach scr before , and set edt_cfg, which hasn't been executed yet
#----------------------------------------------------------------------------------------------------------------------
#set edt_cfg "
#edt_bt    180  220        584       2            1         u_block_top/u_bt_top    $vars(scan_mode)
#edt_sens  180  220        201       2            1         u_block_top/u_sens_top  $vars(scan_mode)
#edt_aon   180  220        57        1            1         u_aon_top               $vars(scan_mode)
#"

foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
   if { [string match . ${inst}]} {set inst_n *} else {set inst_n ${inst}}
   if { [string match u_aon_top ${inst_n}]} {
   set occlist(${name}) [get_db hinsts *tessent_occ*_inst]
} else {
   set occlist(${name}) [get_db hinsts *$inst_n*tessent_occ*_inst]
}
   foreach occ_ins $occlist($name) {
     set occ_module [get_db $occ_ins .module.base_name]
     edit_netlist disconnect [get_db hpins [get_db [get_db $occ_ins .hports */scan_in ] .name]]
     edit_netlist disconnect [get_db hpins [get_db [get_db $occ_ins .hports */scan_out] .name]]
     set_db $occ_ins .dft_dont_scan false
     if {[string match *child* $occ_ins ]} {
       puts "cocc chain with : $occ_module"
       define_dft abstract_segment -module $occ_module -name ab_seg_${name}_$occ_module -sdi scan_in -sdo scan_out -clock_port clock -length 6 -shift_enable_port scan_en -active high -skew_flop -skew_safe
     } else {
       puts "pocc chain with : $occ_module"
       define_dft abstract_segment -module $occ_module -name ab_seg_${name}_$occ_module -sdi scan_in -sdo scan_out -clock_port slow_clock -length 6 -shift_enable_port scan_en -active high -skew_flop -skew_safe
     }
   }
   set edt_ins($name) [get_db [get_db hinsts *$inst_n*tessent_edt_${name}_inst] .name]
   disconnect [get_db hpins $edt_ins($name)/edt_scan_out[0]]
   define_scan_chain -name occ_chain_$name -sdi $edt_ins($name)/edt_scan_in[0] -sdo $edt_ins($name)/edt_scan_out[0]
   
   set occ_seg_one [get_db scan_segments -if .base_name==*ab_seg_${name}*]
   set_db $occ_seg_one .dft_dont_scan false
}

########################################################################
set mini_occ_list [get_db hinsts *_tessent_sib_sti_inst]
set mini_occ_cnt 0
foreach mini_occ_inst $mini_occ_list {
    edit_netlist disconnect [get_db hpins [get_db [get_db $mini_occ_inst .hports */ltest_si ] .name]]
    edit_netlist disconnect [get_db hpins [get_db [get_db $mini_occ_inst .hports */ltest_so ] .name]]
    set mini_occ_module [get_db $mini_occ_inst .module.base_name]
    define_dft abstract_segment -module $mini_occ_module -sdi ltest_si -sdo ltest_so \
      -clock_port ltest_clk -length 7 -shift_enable_port ltest_scan_en -active high \
      -name ab_seg_mini_occ_${mini_occ_cnt} -skew_flop -skew_safe
    incr mini_occ_cnt
    set_db ui_respects_preserve false
    set mini_sd_buf [get_db insts *u_tessent_persistent_cell_miniocc_sd*_buf] ;#TODO
    if {[llength $mini_sd_buf]>0} {
        set_db $mini_sd_buf .preserve false
        eval_legacy "edit_netlist delete   $mini_sd_buf"
    }
    set mini_sd_buf_a7 [get_db insts *u_tessent_persistent_cell_a7_miniocc_sd*_buf]  ;#TODO
    if {[llength $mini_sd_buf_a7]>0} {
        set_db $mini_sd_buf_a7 .preserve false
        eval_legacy "edit_netlist delete   $mini_sd_buf_a7"
    }
    set_db ui_respects_preserve true
}

check_dft_rule
#------------------------------------------------------------------------------
#  Please Attention : if scr interrupt , please open this, rerun set edt_cfg
#------------------------------------------------------------------------------
#set edt_cfg "
#edt_mcu   180  220        834       5            2         u_block_top/u_mcu_top   $vars(scan_mode)
#edt_bt    180  220        584       2            1         u_block_top/u_bt_top    $vars(scan_mode)
#edt_sens  180  220        201       2            1         u_block_top/u_sens_top  $vars(scan_mode)
#edt_aon   180  220        57        1            1         u_aon_top               $vars(scan_mode)
#"
set mini_occ_ins_n [get_db [get_db hinsts *_tessent_sib_sti_inst] .name]
foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
  if { [string match . ${inst}]} {set inst_n *} else {set inst_n ${inst}}
  if {[string match *${inst_n}* $mini_occ_ins_n]||[string match u_aon_top ${inst_n}]} {
    set occ_seg [concat [get_db scan_segments -if .base_name==*ab_seg_${name}*] [get_db scan_segments -if .base_name==*ab_seg_mini_occ_*]]
  } else {
    set occ_seg [get_db scan_segments -if .base_name==*ab_seg_${name}*]
  }
  connect_scan_chains -incremental -chains occ_chain_$name -element $occ_seg
}
#connect_scan_chains -chains occ_chain -element [concat $occ_seg $tp_seg]

report_scan_chains > rpt_dft_chain_occ


#########################################################################
#set_attribute avoid false       SDFRPQ*BWP240H8P57PDSVT
#set_attribute preserve false    SDFRPQ*BWP240H8P57PDSVT
#set_attribute avoid false        DFRPQ*BWP240H8P57PDSVT
#set_attribute preserve false     DFRPQ*BWP240H8P57PDSVT

set clock_cell_module {
    clock_gate*
    clock_gate_sync*
    clock_switch*
    clock_switch_en*
    clock_buf8*
    clock_buf20*
    clock_inv8*
    clock_inv20*
    clock_mux*
    clock_polarity_sel*
    clock_and*
    clock_or*
    clock_end*
    clock_delay*
    clock_dffrn*
    clock_dffrnn*
    clock_root*
    dx_inv_chain*
}

foreach module $clock_cell_module {
    set_db [get_db modules $module] .dont_touch false
}

#source ${script_home}/DFT/SYN/scr/dft_dontscan_common.tcl
#source $vars(INPUT_dir)/dft_dontscan.$vars(design).tcl
source $script_home/DFT/SYN/input/dft_dontscan.$vars(design).tcl

set_db dft_identify_top_level_test_clocks false

check_dft_rules

#set_attr preserve false [filter  dft_status "Passes*" [find [find  / -inst *] -inst instances_seq/*]]
set_db [get_db [get_db insts -if .is_sequential] -if {.dft_status=="Passes*"}] .preserve false

#write_db -to_file db/before_connect_block_chain.db

replace_scan
#convert_to_scan ;#replace_scan

write_db -all_root_attributes -to_file tmp_after_replace_scan.db
#########################################################################
#TODO
#set mbst_bap_ins [find / -inst *_rd1_tessent_mbist_bap_inst]
set mbst_bap_ins [get_db hinsts -if .base_name==*_rd1_tessent_mbist_bap_inst]
set_db ${mbst_bap_ins} .dft_dont_scan true 
foreach {name lcmin lcmax c_cnt i_cnt o_cnt inst sm} $edt_cfg {
    if { [string match . ${inst}]} {set inst_n *} else {set inst_n ${inst}}
    set ins [get_db hinsts -if .name==${inst_n}]
#   set edt_ins  [get_db hinsts -if .base_name==$edt_inst]
    if { [string match u_aon_top ${inst}] } {
        set_db current_design .dft_dont_scan false
        foreach {name_i lcmin_i lcmax_i c_cnt_i i_cnt_i o_cnt_i inst_i sm_i} $edt_cfg {
            if {! [string match u_aon_top ${inst_i}] } {
                set_db [get_db hinsts -if .name==${inst_i}] .dft_dont_scan true
            }
        }
        set_db  ${ins} .dft_dont_scan false
        set_db  ${mbst_bap_ins} .dft_dont_scan false
        set bg_chain 1
    } elseif {[string match sys_top ${vars(design)}]} {
	if {[string match u_mem_wrap ${inst}]} {
		set_db current_design .dft_dont_scan false
		set_db u_dsp .dft_dont_scan true
		set_db u_m55 .dft_dont_scan true
		set_db u_display_top .dft_dont_scan true
		}  else {
		set_db current_design .dft_dont_scan ture
		set_db ${ins} .dft_dont_scan false
			}
	} else {
        set_db current_design .dft_dont_scan true
        set_db  ${ins} .dft_dont_scan false
        set_db  ${mbst_bap_ins} .dft_dont_scan false
        set bg_chain 1
    }
#   source $vars(INPUT_dir)/dft_dontscan.$vars(design).tcl
    source $script_home/DFT/SYN/input/dft_dontscan.$vars(design).tcl

#   set_attr dft_dont_scan false [find / -instance  *u_dft_rst*_tp_*]
    #check_dft_rules
    #rm /designs/btc_top/dft/scan_chains/*   
    #'set edt_scan_in_num_pls1 [llength [find ${edt_ins}/pins_out/edt_scan_in*]]
    #`for {set i ${bg_chain}} {$i<${edt_scan_in_num_pls1}} {incr i} {
    #`    edit_netlist disconnect ${edt_ins}/pins_out/edt_scan_in[$i]
    #`    edit_netlist disconnect ${edt_ins}/pins_in/edt_scan_out[$i]
    #`    #define_dft scan_chain -name ${scan_inst}_chain_[expr ${i} - 1]

    #`    define_dft scan_chain -name ${scan_inst}_chain_${i} \
    #`    -sdi ${edt_ins}/pins_out/edt_scan_in[$i] \
    #`    -sdo ${edt_ins}/pins_in/edt_scan_out[$i] 
    #`    
    #`}
    set edt_ins($name) [get_db [get_db hinsts *$inst_n*tessent_edt_${name}_inst] .name]
    set edt_scan_in_num_pls1 [llength [get_db [get_db hpins $edt_ins($name)/edt_scan_in*] .name]]
    for {set i ${bg_chain}} {$i<${edt_scan_in_num_pls1}} {incr i} {
        disconnect [get_db hpins $edt_ins($name)/edt_scan_out[$i]]
        disconnect [get_db hpins $edt_ins($name)/edt_scan_out[$i]]
        define_scan_chain -name ${name}_chain_${i} \
        -sdi [get_db hpins $edt_ins($name)/edt_scan_in[$i]] \
        -sdo [get_db hpins $edt_ins($name)/edt_scan_out[$i]] 
        
    }
    check_dft_rules
    report_dft_violations > $vars(rpt_dir)/rpt_dft_vio_${name}.gz 
    set sc_ins_list ""
    foreach sc_ins {"u_ckdiv*" "u_div2*" "u_ckgts*" "u_cksw*" "u_ckgt*"} {
      set sc_ins_col [get_db $ins .hinsts -if .base_name==$sc_ins]
      if {[llength $sc_ins_col]} {
        set sc_ins_l [get_db $sc_ins_col .insts -if {.is_sequential && .dft_status=="Passes*" }]
        append sc_ins_list $sc_ins_l
        append sc_ins_list " "
        puts "sc_ins_l list is : $sc_ins_l"
      }
      puts "find sc_ins_l list with : $sc_ins"
    }
#    connect_scan_chains -elements $sc_ins_list -chains ${scan_inst}_chain_0 -incremental 
    if {[llength ${sc_ins_list}]} {
    #    define_dft fixed_segment -name scan_segment_${scan_inst}_ckdiv_seg $sc_ins_list
        define_scan_fixed_segment -name scan_segment_${name}_ckdiv_seg $sc_ins_list
        set_db $sc_ins_list .preserve false
    }


#####for sys_top_wrap 4 power domain

##x-: todo #PD_M55 (57876)/320 = 180  ////303
##x-: todo if {[string match sys_top_wrap ${vars(design)}]} {
##x-: todo set chains [list]
##x-: todo for {set i 1} {$i<=234} {incr i} {
##x-: todo   lappend chains ${name}_chain_$i
##x-: todo }
##x-: todo connect_scan_chains -elements [get_db hinsts u_sys_wrap/u_sys_m55_cp_wrap] -chains $chains -incr
##x-: todo set_db  [get_db hinsts *u_bt_rf_interface_pd] .dft_dont_scan true
##x-: todo }
##x-: todo #PD_ZSP (41201)/320 = 128      ////////294
##x-: todo if {[string match sys_top_wrap ${vars(design)}]} {
##x-: todo set chains [list]
##x-: todo for {set i 235} {$i<=235+165} {incr i} {
##x-: todo   lappend chains ${name}_chain_$i
##x-: todo }
##x-: todo connect_scan_chains -elements [get_db hinsts u_sys_wrap/u_sys_zsp_wrap] -chains $chains -incr
##x-: todo set_db  [get_db hinsts *u_wifi_pd0] .dft_dont_scan true
##x-: todo }
##x-: todo #PD_DIS 68602/320 = 215  //////300
##x-: todo if {[string match sys_top_wrap ${vars(design)}]} {
##x-: todo set chains [list]
##x-: todo for {set i 401} {$i<=401+276} {incr i} {
##x-: todo   lappend chains ${name}_chain_$i
##x-: todo }
##x-: todo connect_scan_chains -elements [get_db hinsts u_sys_wrap/u_sys_display_wrap] -chains $chains -incr
##x-: todo set_db  [get_db hinsts *u_wifi_pd1] .dft_dont_scan true
##x-: todo }
##x-: todo 
##x-: todo #PD_SYS left 4176/300 = 14  //////300




    #replace_scan
    connect_scan_chains -incremental -chains ${name}_chain_* 
#    connect_scan_chains -incremental 
#   report dft_chains > rpt_dft_chain_${name}
    report_scan_chains > rpt_dft_chain_1${name}
    if {[llength ${sc_ins_list}]} {
        set_db $sc_ins_list .preserve size_ok
    }
    set_db  ${ins} .dft_dont_scan true
}

write_db -all_root_attributes -to_file db/connect_pd_chain.db
set_db current_design .dft_dont_scan false
set_db [get_db insts -if .is_sequential] .dft_dont_scan inherited
set_db [get_db hinsts] .dft_dont_scan inherited
#set_attr dft_dont_scan false $vars(design)
#set_attr dft_dont_scan inherited [find $vars(design) -inst instances_seq/* ]
#set_attr dft_dont_scan inherited [find $vars(design) -inst instances_hier/* ]

#source $vars(INPUT_dir)/dft_dontscan.$vars(design).tcl
source $script_home/DFT/SYN/input/dft_dontscan.$vars(design).tcl

check_dft_rules
report_dft_vio > $vars(rpt_dir)/rpt_dft_vio_f.gz

set memlist [open $vars(INPUT_dir)/memlist.txt w]
get_db insts -if {.is_sequential && .is_memory} -foreach {puts $memlist $obj(.name)} 
close $memlist

#write_db -all_root_attributes -to_file  db/map_connected_chains.db

### ############# fix C24 issue
 
set_db remove_assigns true 
delete_unloaded_undriven -disconnect $vars(design)

########################################################################################
set_db ui_respects_preserve false
################ remove red. persistent cell
#set pscell_edt_sdo [find / -inst u_tessent_persistent_cell_edt_sdo_*]
#foreach pscell_edt_sdo_el $pscell_edt_sdo {
#    set fi_el [fanin -structural ${pscell_edt_sdo_el}/pins_in/${CELL_I}]
#    if { [string match *constants\/0* $fi_el] } {
#        set_attr preserve false  ${pscell_edt_sdo_el}
#	set hier_pin [get_attr load [get_attr hnet ${pscell_edt_sdo_el}/pins_out/${CELL_O}]]
#	edit_netlist   disconnect $hier_pin 
#	edit_netlist   connect /designs/btc_top/instances_hier/u_aon_top/constants/0 $hier_pin 
#        edit_netlist   delete ${pscell_edt_sdo_el}
#    }
#}
set pscell_edt_sdo [get_db insts -if .base_name==u_tessent_persistent_cell_edt_sdo_*]
foreach pscell_edt_sdo_el $pscell_edt_sdo {
    set fo_el [fanout -structural [get_db ${pscell_edt_sdo_el} .name]/${CELL_O}]
    if { ![llength $fo_el] } {
        set_db ${pscell_edt_sdo_el} .preserve false
        echo "!!!WARN: delete $pscell_edt_sdo_el for fo_el:$fo_el"
        eval_legacy "edit_netlist      delete ${pscell_edt_sdo_el}"
    }
}

set pscell_edt_sdo [get_db insts -if .base_name==u_tessent_persistent_cell_*]
foreach pscell_edt_sdo_el $pscell_edt_sdo {
    set fo_el [fanout -structural [get_db ${pscell_edt_sdo_el} .name]/${CELL_O}]
    if { ![llength $fo_el] } {
        set_db  ${pscell_edt_sdo_el} .preserve false
        echo "!!!WARN: delete $pscell_edt_sdo_el for fo_el:$fo_el"
        eval_legacy "edit_netlist      delete ${pscell_edt_sdo_el}"
    }
}
set_db ui_respects_preserve true
########################################################################################
set_db ui_respects_preserve false
set pocc_ins [get_db hinsts -if .base_name==*pocc*inst]
foreach pocc_ins_el $pocc_ins {
    set fan_i [fanin [get_db ${pocc_ins_el} .name]/scan_in]
    if { [llength $fan_i] } {
        puts "SKIP : [get_db $pocc_ins_el .name] ... "
    } else {
        puts "CONSTANT 1 for $pocc_ins_el"
        connect -constant 1 [get_db ${pocc_ins_el} .name]/scan_in
    }
}
set_db ui_respects_preserve true
#########################################################################################
foreach tckmx_ins [get_db insts -if .base_name==tessent_persistent_cell_tck_mux_clock_mux] {
   set select_pin [get_db $tckmx_ins .name]/${CELL_S}
   #set lib_dom [get_attr library_domain [dirname [vname $select_pin]]]
   add_user_test_point -cell $vars(dft_or) -location ${select_pin} \
   -cfi ${CELL_OR1} -cfo ${CELL_O} \
   -connect "$CELL_OR2 $vars(bist_mode)" \
   -name u_dft_bist_ck_lp_or
}

foreach tckmx_ins [get_db insts -if .base_name==u_dft_bist_ck_lp_or*] {
   set select_pin $tckmx_ins/$CELL_OR2
   #set lib_dom [get_attr library_domain [dirname [vname $select_pin]]]
   add_user_test_point -cell $vars(dft_inv) -location ${select_pin} \
   -cfi ${CELL_I} -cfo ${CELL_ON} \
   -name u_dft_bist_ck_lp_inv
}

foreach tckmx_ins [get_db insts -if .base_name==u_dft_bist_ck_lp_inv*] {
   set select_pin $tckmx_ins/$CELL_I
   #set lib_dom [get_attr library_domain [dirname [vname $select_pin]]]
   add_user_test_point -cell $vars(dft_or) -location ${select_pin} \
   -cfi ${CELL_OR1} -cfo ${CELL_O} \
   -connect "$CELL_OR2 $vars(scan_mode)" \
   -name u_dft_bist_ck_lp_inv_dft_mode
}

set_db [get_db insts -if .base_name==u_dft_bist_ck_lp_or*] .preserve size_ok
set_db [get_db insts -if .base_name==u_dft_bist_ck_lp_inv*] .preserve size_ok
set_db [get_db insts -if .base_name==u_dft_bist_ck_lp_inv_dft_mode*] .preserve size_ok

#########################################################################################
set_db ui_respects_preserve false

foreach ckgt_ins [get_db insts -if {.is_sequential && .base_name==*u_gate_cell*}] {
    set fo_ins [fanout [get_db $ckgt_ins .name]/$CELL_CG]
    if {![llength $fo_ins]} {
        puts "DELETE no-loading ckgt : $ckgt_ins"
        set_db  $ckgt_ins .preserve false
        eval_legacy "edit_netlist delete $ckgt_ins"
    }
}

foreach bist_brc_ins [get_db [get_db hinsts -if .base_name==*u_bist_brc_*] .insts -if {.is_combinational && .base_name==u_buf*cell}] {
    set fo_ins [fanout [get_db $bist_brc_ins .name]/${CELL_O}]
    if {![llength $fo_ins]} {
        puts "DELETE no-loading buf : $bist_brc_ins"
        set_db $bist_brc_ins .preserve false
        eval_legacy "edit_netlist delete $bist_brc_ins"
    }
}

set_db   common_ui false
set_attr ui_respects_preserve true
#########################################################################################
##### QIAOLING TODO : create_clock and read_in syn if prod. test freq >= function freq !!!
# CPR @ bist
set bist_brc_fh [open $vars(OUTPUT_dir)/bist_brc.sdc w]
set pins_bist_brc [find / -pin u_bist_brc*_clock_buf/u_buf8_cell/pins_out/${CELL_O}]
set bist_brc_num 0
foreach pin_el $pins_bist_brc {                                                                    
    if {[llength [fanout $pin_el]]} { 
    puts "---------------------------"      
    puts [vname $pin_el]                    
    set ck_on_pin [get_attr clocks $pin_el]
    if {[llength $ck_on_pin] > 1} {
        set min_p_ck [lindex $ck_on_pin 0]
        set min_p    [get_attr period $min_p_ck]
        foreach ck_el $ck_on_pin {
            set now_p    [get_attr period $ck_el]
            if { $now_p < $min_p } {
                set min_p_ck $ck_el
                set min_p    $now_p
            }
        }
      set ck_on_pin $min_p_ck
    } 
        set cksrc [get_attr base_name $ck_on_pin]
        puts "CK : $cksrc"
        puts $bist_brc_fh "create_generated_clock -name clk_bist_brc_${vars(design,prefix)}_$bist_brc_num -source [vname [get_property [get_clocks $cksrc] sources]] \\"
        puts $bist_brc_fh "   -divide_by 1 -combinational -master_clock $cksrc -add \\"
        puts $bist_brc_fh "   \[get_pins [vname $pin_el]\]"
        puts $bist_brc_fh ""
        incr bist_brc_num
  }
}

puts $bist_brc_fh "set_clock_groups -asynchronous -group \[get_clocks clk_bist_brc_${vars(design,prefix)}_*\] -name 'clk_bist_${vars(design)}_async_to_others'"
puts $bist_brc_fh ""

puts $bist_brc_fh "set_clock_groups -asynchronous \\"
for { set i 0 } {$i < $bist_brc_num} {incr i} {
puts $bist_brc_fh " -group \[get_clocks clk_bist_brc_${vars(design,prefix)}_${i}\] \\"
}
puts $bist_brc_fh " -name 'clk_bist_${vars(design,prefix)}_async_to_each_other'"
puts $bist_brc_fh ""
#puts $bist_brc_fh "#set_clock_uncertainty 0.3 \[get_clocks clk_bist_brc_*\]"
close $bist_brc_fh

#########################################################################################
check_design -und > undr.chk_d

set_attr ui_respects_preserve false
change_name -verilog -system_verilog
change_name -restricted {[ ]} -net -replace_str _
change_name -restricted {[ ]} -instance -replace_str _
set_attr ui_respects_preserve true
set_attr common_ui true

#########################################################################################

set bd_f [open $vars(output_dir)/keep_boundary.tcl w]

set bd_opt_f_subd [get_db modules -if {.boundary_opto==false || .boundary_opto==strict_no}]
#set bd_opt_f_subd [filter -regexp boundary_opto {false|strict_no} [find / -subdesign *]]
foreach hd_opt_f_subd_el $bd_opt_f_subd {
  set hins [string map {"\}" "" "\{" ""} [get_db  $hd_opt_f_subd_el .hinst.name]]
  if {[llength $hins]!=1} {
     puts "Error"
     suspend
  } else {
     puts $bd_f $hins
  }
}
close $bd_f

#########################################################################################
report_area > $vars(output_dir)/report_area_after_chain.gz
report_qor  > $vars(output_dir)/report_qor_after_chain.gz
report_scan_registers -dont_scan > $vars(output_dir)/rpt_dft_dont_scan_after_chain
report_scan_registers -fail_tdrc >> $vars(output_dir)/rpt_dft_dont_scan_after_chain

#########################################################################################

set mem_ck_fh [open $vars(output_dir)/mem_ck.tcl w]
foreach mem_inst [get_db insts -if {.is_sequential && .is_memory}] {
    set mem_ck_list [get_db [get_db $mem_inst .pins -if {.is_clock  && .direction==in}] .name]
    foreach mem_ck_el $mem_ck_list {
        puts $mem_ck_fh $mem_ck_el
    }
}
close $mem_ck_fh 

set clock_cell_module {
    clock_gate*
    clock_gate_sync*
    clock_switch*
    clock_switch_en*
    clock_buf8*
    clock_buf20*
    clock_inv8*
    clock_inv20*
    clock_mux*
    clock_polarity_sel*
    clock_and*
    clock_or*
    clock_end*
    clock_delay*
    clock_dffrn*
    clock_dffrnn*
    clock_root*
    dx_inv_chain*
}

foreach module $clock_cell_module {
    set_db [get_db modules -if .name==$module] .preserve size_ok
}
set_db [get_db insts -if .base_name==u_buf_cell] .preserve size_ok
set clock_cell_module {
    clock_delay*
    dx_inv_chain*
}
foreach module $clock_cell_module {
    set_db [get_db modules -if .name==$module] .dont_touch true
}
