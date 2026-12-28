// SPDX-FileCopyrightText: © 2025 LibreLane Template Contributors
// SPDX-License-Identifier: Apache-2.0

`default_nettype none

module chip_top #(
    // Power/ground pads for core
    parameter NUM_VDD_PADS = 1,
    parameter NUM_VSS_PADS = 1,
    
    // Power/ground pads for I/O
    parameter NUM_IOVDD_PADS = 1,
    parameter NUM_IOVSS_PADS = 1,
    
    // Signal pads
`ifdef ANALOG_COMPATIBLE
    parameter NUM_ANALOG_PADS = 0,
`endif
    parameter NUM_INPUT_PADS  = 10,
    parameter NUM_OUTPUT_PADS = 8,
    parameter NUM_BIDIR_PADS  = 8
    )(
    `ifdef USE_POWER_PINS
    inout wire IOVDD,
    inout wire IOVSS,
    inout wire VDD,
    inout wire VSS,
    `endif
    inout  wire clk_PAD,
    inout  wire rst_n_PAD,
`ifdef ANALOG_COMPATIBLE
    inout  wire [NUM_ANALOG_PADS-1:0] analog_PAD,
`endif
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
`ifdef ANALOG_COMPATIBLE
    wire [NUM_ANALOG_PADS-1:0] analog_PADRES;
`endif

    // Pads of IC055L_GPIO3P3V_CDG. Supplies of the ring: VDD / VSS core, VDDD / VSSD IO, and
    // POC, the power-on control signal that the one PVDDPOC pad drives along the ring (the
    // cells connect it by abutment).
`ifdef USE_POWER_PINS
    wire POC;
`endif

    // Power/ground pad instances
    generate
    // exactly one PVDDPOC per pad ring: further IO supply pads are PVDD2, in a loop of their own
    for (genvar i=0; i<NUM_IOVDD_PADS; i++) begin : iovdd_pads
        (* keep *)
        PVDDPOC iovdd_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC)
            `endif
        );
    end
    for (genvar i=0; i<NUM_IOVSS_PADS; i++) begin : iovss_pads
        (* keep *)
        PVSS2 iovss_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC)
            `endif
        );
    end
    for (genvar i=0; i<NUM_VDD_PADS; i++) begin : vdd_pads
        (* keep *)
        PVDD1 vdd_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC)
            `endif
        );
    end
    for (genvar i=0; i<NUM_VSS_PADS; i++) begin : vss_pads
        (* keep *)
        PVSS1 vss_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC)
            `endif
        );
    end
    endgenerate

    // Signal IO pad instances

    // Clock input (the oscillator cell is POSCX)
    PDISDU clk_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC),
            `endif
            .PAD    (clk_PAD),
            .C      (clk_PAD2CORE),
            .IE     (1'b1),
            .PU     (1'b0),
            .PD     (1'b0),
            .ST     (1'b0)
        );

    // Reset input
    PDISDU rst_n_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC),
            `endif
            .PAD    (rst_n_PAD),
            .C      (rst_n_PAD2CORE),
            .IE     (1'b1),
            .PU     (1'b0),
            .PD     (1'b0),
            .ST     (1'b0)
        );

    generate
    for (genvar i=0; i<NUM_INPUT_PADS; i++) begin : inputs
        PDISDU input_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC),
            `endif
            .PAD    (input_PAD[i]),
            .C      (input_PAD2CORE[i]),
            .IE     (1'b1),
            .PU     (1'b0),
            .PD     (1'b0),
            .ST     (1'b0)
        );
    end
    endgenerate

    wire [NUM_OUTPUT_PADS-1:0] output_C_unused;
    generate
    for (genvar i=0; i<NUM_OUTPUT_PADS; i++) begin : outputs
        PDBSDU output_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC),
            `endif
            .PAD    (output_PAD[i]),
            .A      (output_CORE2PAD[i]),    // core to pad
            .OE     (1'b1),
            .C      (output_C_unused[i]),     // pad to core, gated by IE
            .IE     (1'b0),
            .PU     (1'b0),
            .PD     (1'b0),
            .S0     (1'b0),    // drive strength
            .S1     (1'b0),
            .S2     (1'b0),
            .ST     (1'b0)     // Schmitt trigger
        );
    end
    endgenerate

    generate
    for (genvar i=0; i<NUM_BIDIR_PADS; i++) begin : bidirs
        PDBSDU bidir_pad (
            `ifdef USE_POWER_PINS
            .VDD    (VDD),
            .VSS    (VSS),
            .VDDD   (IOVDD),
            .VSSD   (IOVSS),
            .POC    (POC),
            `endif
            .PAD    (bidir_PAD[i]),
            .A      (bidir_CORE2PAD[i]),    // core to pad
            .OE     (bidir_CORE2PAD_OE[i]),
            .C      (bidir_PAD2CORE[i]),     // pad to core, gated by IE
            .IE     (!bidir_CORE2PAD_OE[i]),
            .PU     (1'b0),
            .PD     (1'b0),
            .S0     (1'b0),    // drive strength
            .S1     (1'b0),
            .S2     (1'b0),
            .ST     (1'b0)     // Schmitt trigger
        );
    end
    endgenerate

`ifdef ANALOG_COMPATIBLE
    generate
    for (genvar i=0; i<NUM_ANALOG_PADS; i++) begin : analogs
        (* keep *)
        PANA2 analog_pad (
            `ifdef USE_POWER_PINS
            .AVDDD  (IOVDD), // TODO: analog supplies of their own (PVDDANA2 / PVSSANA2)
            .AVSSD  (IOVSS),
            .VSS    (VSS),
            `endif
            .PAD    (analog_PAD[i])
        );
    end
    endgenerate
`endif

    // Core design

    (* keep *) chip_core #(
`ifdef ANALOG_COMPATIBLE
        .NUM_ANALOG_PADS (NUM_ANALOG_PADS),
`endif
        .NUM_INPUT_PADS  (NUM_INPUT_PADS),
        .NUM_OUTPUT_PADS (NUM_OUTPUT_PADS),
        .NUM_BIDIR_PADS  (NUM_BIDIR_PADS)
    ) i_chip_core (
        .clk        (clk_PAD2CORE),
        .rst_n      (rst_n_PAD2CORE),
`ifdef ANALOG_COMPATIBLE
        .analog     (analog_PADRES)
`endif
        .input_in   (input_PAD2CORE),
        .output_out (output_CORE2PAD),
        .bidir_in   (bidir_PAD2CORE),
        .bidir_out  (bidir_CORE2PAD),
        .bidir_oe   (bidir_CORE2PAD_OE)
    );

endmodule

`default_nettype wire
