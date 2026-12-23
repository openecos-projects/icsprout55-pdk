// SPDX-FileCopyrightText: © 2025 LibreLane Template Contributors
// SPDX-License-Identifier: Apache-2.0
//
// demo_chip with the generated IO library ics55io (--pad ics55io, experimental: not silicon
// proven, not ESD / latch-up qualified, no power-on control: VDD must be up before IOVDD and
// IOVDD down before VDD). Small chip: 16 pads, 0.9 x 0.9 mm.

`default_nettype none

module chip_top #(
    parameter NUM_VDD_PADS = 1,
    parameter NUM_VSS_PADS = 1,
    // one IOVDD / IOVSS pair per side (hacking/io_gen/ESD_LATCHUP_REVIEW.md, fix 1)
    parameter NUM_IOVDD_PADS = 4,
    parameter NUM_IOVSS_PADS = 4,
    parameter NUM_INPUT_PADS  = 1,
    parameter NUM_OUTPUT_PADS = 2,
    parameter NUM_BIDIR_PADS  = 1
    )(
    `ifdef USE_POWER_PINS
    inout wire IOVDD,
    inout wire IOVSS,
    inout wire VDD,
    inout wire VSS,
    `endif
    inout  wire clk_PAD,
    inout  wire rst_n_PAD,
    inout  wire [NUM_INPUT_PADS-1 :0] input_PAD,
    inout  wire [NUM_OUTPUT_PADS-1:0] output_PAD,
    inout  wire [NUM_BIDIR_PADS-1 :0] bidir_PAD
);

    wire clk_PAD2CORE;
    wire rst_n_PAD2CORE;
    wire [NUM_INPUT_PADS-1 :0] input_PAD2CORE;
    wire [NUM_OUTPUT_PADS-1:0] output_CORE2PAD;
    wire [NUM_BIDIR_PADS-1 :0] bidir_PAD2CORE;
    wire [NUM_BIDIR_PADS-1 :0] bidir_CORE2PAD;
    wire [NUM_BIDIR_PADS-1 :0] bidir_CORE2PAD_OE;

    // Supply pads: every ics55io cell has the four ring supplies vss / vdd (core) and
    // iovss / iovdd (IO); the ring tracks connect them by abutment.
    generate
    for (genvar i=0; i<NUM_IOVDD_PADS; i++) begin : iovdd_pads
        (* keep *)
        C4MIO_IOPadIOVdd iovdd_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS)
            `endif
        );
    end
    for (genvar i=0; i<NUM_IOVSS_PADS; i++) begin : iovss_pads
        (* keep *)
        C4MIO_IOPadIOVss iovss_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS)
            `endif
        );
    end
    for (genvar i=0; i<NUM_VDD_PADS; i++) begin : vdd_pads
        (* keep *)
        C4MIO_IOPadVdd vdd_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS)
            `endif
        );
    end
    for (genvar i=0; i<NUM_VSS_PADS; i++) begin : vss_pads
        (* keep *)
        C4MIO_IOPadVss vss_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS)
            `endif
        );
    end
    endgenerate

    // Clock and reset inputs
    C4MIO_IOPadIn clk_pad (
        `ifdef USE_POWER_PINS
        .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS),
        `endif
        .pad(clk_PAD), .p2c(clk_PAD2CORE)
    );
    C4MIO_IOPadIn rst_n_pad (
        `ifdef USE_POWER_PINS
        .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS),
        `endif
        .pad(rst_n_PAD), .p2c(rst_n_PAD2CORE)
    );

    generate
    for (genvar i=0; i<NUM_INPUT_PADS; i++) begin : inputs
        C4MIO_IOPadIn input_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS),
            `endif
            .pad(input_PAD[i]), .p2c(input_PAD2CORE[i])
        );
    end
    for (genvar i=0; i<NUM_OUTPUT_PADS; i++) begin : outputs
        C4MIO_IOPadOut16mA output_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS),
            `endif
            .pad(output_PAD[i]), .c2p(output_CORE2PAD[i])
        );
    end
    for (genvar i=0; i<NUM_BIDIR_PADS; i++) begin : bidirs
        C4MIO_IOPadInOut4mA bidir_pad (
            `ifdef USE_POWER_PINS
            .vdd(VDD), .vss(VSS), .iovdd(IOVDD), .iovss(IOVSS),
            `endif
            .pad(bidir_PAD[i]), .c2p(bidir_CORE2PAD[i]), .c2p_en(bidir_CORE2PAD_OE[i]),
            .p2c(bidir_PAD2CORE[i])
        );
    end
    endgenerate

    // Core design
    (* keep *) chip_core #(
        .NUM_INPUT_PADS  (NUM_INPUT_PADS),
        .NUM_OUTPUT_PADS (NUM_OUTPUT_PADS),
        .NUM_BIDIR_PADS  (NUM_BIDIR_PADS)
    ) i_chip_core (
        .clk        (clk_PAD2CORE),
        .rst_n      (rst_n_PAD2CORE),
        .input_in   (input_PAD2CORE),
        .output_out (output_CORE2PAD),
        .bidir_in   (bidir_PAD2CORE),
        .bidir_out  (bidir_CORE2PAD),
        .bidir_oe   (bidir_CORE2PAD_OE)
    );

endmodule

`default_nettype wire
