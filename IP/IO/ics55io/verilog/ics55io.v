// ics55io IO cells (c4m-flexio port to ICsprout 55 nm, hacking/io_gen)
// EXPERIMENTAL: not silicon proven, not ESD / latch-up qualified. The pads have no
// power-on control: VDD must be up before IOVDD, IOVDD down before VDD (README).
`timescale 1ns/1ps

module C4MIO_IOPadIOVss (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_IOPadIOVdd (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_IOPadVss (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_IOPadVdd (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_IOPadAnalog (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  inout pad,
  inout padres
);
endmodule

module C4MIO_IOPadIn (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  output p2c,
  input pad
);
  assign p2c = pad;
endmodule

module C4MIO_IOPadOut4mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  input c2p,
  output pad
);
  assign pad = c2p;
endmodule

module C4MIO_IOPadOut16mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  input c2p,
  output pad
);
  assign pad = c2p;
endmodule

module C4MIO_IOPadOut30mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  input c2p,
  output pad
);
  assign pad = c2p;
endmodule

module C4MIO_IOPadTriOut4mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  input c2p,
  input c2p_en,
  output pad
);
  assign pad = c2p_en ? c2p : 1'bz;
endmodule

module C4MIO_IOPadTriOut16mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  input c2p,
  input c2p_en,
  output pad
);
  assign pad = c2p_en ? c2p : 1'bz;
endmodule

module C4MIO_IOPadTriOut30mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  input c2p,
  input c2p_en,
  output pad
);
  assign pad = c2p_en ? c2p : 1'bz;
endmodule

module C4MIO_IOPadInOut4mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  output p2c,
  input c2p,
  input c2p_en,
  inout pad
);
  assign pad = c2p_en ? c2p : 1'bz;
  assign p2c = pad;
endmodule

module C4MIO_IOPadInOut16mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  output p2c,
  input c2p,
  input c2p_en,
  inout pad
);
  assign pad = c2p_en ? c2p : 1'bz;
  assign p2c = pad;
endmodule

module C4MIO_IOPadInOut30mA (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd,
`endif
  output p2c,
  input c2p,
  input c2p_en,
  inout pad
);
  assign pad = c2p_en ? c2p : 1'bz;
  assign p2c = pad;
endmodule

module C4MIO_Corner (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Filler200 (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Filler400 (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Filler1000 (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Filler2000 (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Filler4000 (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Filler10000 (
`ifdef USE_POWER_PINS
  inout vss,
  inout vdd,
  inout iovss,
  inout iovdd
`endif
);
endmodule

module C4MIO_Bondpad (
  inout pad
);
endmodule
