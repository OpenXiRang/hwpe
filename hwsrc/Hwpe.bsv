package Hwpe;

import ConfigReg::*;
import RegIf::*;
import HwpeAddr::*;
import HwpeRegs::*;

typedef struct {
  Bool doubleBuf;
} HwpeCfg deriving (Bits, Eq);

interface HwpeIfc#(numeric type aw, numeric type dw, numeric type macLanes);
  interface RegIf#(aw, dw) regs;
  (* always_ready *) method Bool irq;
endinterface

module mkHwpe#(HwpeCfg cfg)(HwpeIfc#(aw, dw, macLanes))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 8, aw), Add#(_w0, 32, dw));

  HwpeRegsIfc#(aw, dw) r <- mkHwpeRegs;
  Integer nLanes = valueOf(macLanes);
  Bit#(16) nl16 = fromInteger(nLanes);

  Reg#(Int#(32)) accR  <- mkConfigReg(0);
  Reg#(Bit#(32)) addrR <- mkConfigReg(0);
  Reg#(Bool)     doneR <- mkConfigReg(False);

  Reg#(Bool)     cmdP[2] <- mkCReg(2, False);
  Reg#(Bit#(8))  cmdV[2] <- mkCReg(2, 0);

  (* no_implicit_conditions, fire_when_enabled *)
  rule drive_regs;
    r.arch_id_in(32'h0600_0088);
    r.cap_in({ 15'b0, pack(cfg.doubleBuf), nl16 });
    r.version_in(32'h0001_0000);
    r.acc_out_in(pack(accR));
    r.addr_out_in(addrR);
    r.sts_in({ 30'b0, pack(cfg.doubleBuf), pack(doneR) });
  endrule

  rule step_hwpe (cmdP[0]);
    cmdP[0] <= False;
    if (cmdV[0] == 8'h02) begin
      accR  <= 0;
      addrR <= 0;
      doneR <= False;
    end else if (cmdV[0] == 8'h01) begin
      Int#(32) nAcc = macStepInt16(accR, r.operands[15:0], r.operands[31:16]);
      Bit#(32) nAdr = hwpeAddr2d(r.base_addr, r.strides[15:0], r.strides[31:16], r.idx_ij[7:0], r.idx_ij[15:8]);
      accR  <= nAcc;
      addrR <= nAdr;
      doneR <= True;
    end
  endrule

  interface RegIf regs;
    method ActionValue#(RegRsp#(dw)) access(RegReq#(aw, dw) req);
      Bit#(8) a = truncate(req.addr);
      if (req.write && r.ctrl[0] == 1'b1) begin
        Bit#(32) v = truncate(req.wdata);
        if (a == 8'h14 && v[7:0] != 0) begin
          cmdP[1] <= True;
          cmdV[1] <= v[7:0];
        end
      end
      let rsp <- r.regs.access(req);
      return rsp;
    endmethod
  endinterface

  method Bool irq = doneR && (r.ctrl[1] == 1'b1);
endmodule

endpackage
