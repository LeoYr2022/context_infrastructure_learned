# 删减 STIL 输出的方法

来源：用户提供的脚本截图（2026-12-17）。截图展示了在导出 pattern 时限定使用的端口，并对 scan pattern 指定结束位置；工具名称、版本及参数的精确定义尚未核实。

```tcl
dofile ./needports
set_write_patterns_options -existing_used_ports $portsNeeded

write_patterns <chain_output.ser.stil.gz> -stil -ser -pattern_set chain -PARAMeter_file ../scr/parameter_stil.f -rep
write_patterns <scan_output.ser.stil.gz> -end 50000 -stil -ser -pattern_set scan -PARAMeter_file ../scr/parameter_stil.f -rep
write_patterns <scan_output.par.stil.gz> -end 50000 -stil -par -pattern_set scan -PARAMeter_file ../scr/parameter_stil.f -rep
```

先执行 `needports`，再将 `$portsNeeded` 传给 `-existing_used_ports`，以指定输出中使用的端口。导出 scan pattern 时加 `-end 50000`，并分别用 `-ser`、`-par` 生成串行和并行 STIL；截图中的 chain 输出没有 `-end`。尖括号内的输出路径为占位符，需替换成实际路径。使用前确认 `needports` 定义了 `$portsNeeded`，并根据工具版本确认 `-end` 的编号范围及端口选项的具体行为。
