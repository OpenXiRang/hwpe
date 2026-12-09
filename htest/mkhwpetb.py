"""HWPE behavioral testbench: 2D strided address gen and signed fixed-point MAC."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs") or {}
ml = int(k.get("macLanes", 2))
db = bool(k.get("doubleBuf", True))

(out / f"Hwpe{label}Tb.bsv").write_text(f'''package Hwpe{label}Tb;

import ConfigReg::*;
import RegIf::*;
import Hwpe::*;

(* synthesize *)
module mkHwpe{label}Tb(Empty);
  HwpeIfc#(8, 32, {ml}) dut <- mkHwpe(HwpeCfg {{ doubleBuf: {str(db).title()} }});
  Reg#(Bit#(8)) step <- mkConfigReg(0);
  Reg#(Bool) bad <- mkConfigReg(False);
  Reg#(Bool) irqObs <- mkConfigReg(False);
  Reg#(Bit#(16)) wdCyc <- mkConfigReg(0);

  rule watchdog;
    wdCyc <= wdCyc + 1;
    if (wdCyc > 500) begin $display("FAIL TIMEOUT HwpeTb"); $finish(1); end
  endrule

  rule obs_irq;
    irqObs <= dut.irq;
  endrule

  rule run;
    Bool failNow = False;
    case (step)
      0: noAction;
      1: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h3, wstrb: 4'hF }});
      end
      2: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'h2000_0000, wstrb: 4'hF }});
      end
      3: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h08, write: True, wdata: 32'h0010_0004, wstrb: 4'hF }}); // s1=16, s0=4
      end
      4: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h0C, write: True, wdata: 32'h0000_0203, wstrb: 4'hF }}); // i1=2, i0=3 -> +44
      end
      5: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h10, write: True, wdata: 32'h0005_FFFC, wstrb: 4'hF }}); // 5 * (-4) = -20
      end
      6: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'h1, wstrb: 4'hF }});
      end
      9: begin
        let acc <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        let adr <- dut.regs.access(RegReq {{ addr: 8'h1C, write: False, wdata: 0, wstrb: 4'hF }});
        if (!irqObs || acc.rdata != 32'hFFFF_FFEC || adr.rdata != 32'h2000_002C) begin
          $display("FAIL hwpe acc=%08h adr=%08h irq=%b", acc.rdata, adr.rdata, irqObs); failNow = True;
        end
      end
      default: if (step >= 11) begin
        if (bad || failNow) $finish(1);
        else begin $display("PASS HwpeTb"); $finish(0); end
      end
    endcase
    if (failNow) bad <= True;
    step <= step + 1;
  endrule
endmodule

endpackage
''', encoding="utf-8", newline="\n")
