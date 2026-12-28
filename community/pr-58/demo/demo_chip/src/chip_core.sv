// SPDX-FileCopyrightText: © 2025 XXX Authors
// SPDX-License-Identifier: Apache-2.0

`default_nettype none

module chip_core #(
    parameter NUM_INPUT_PADS,
    parameter NUM_OUTPUT_PADS,
`ifdef ANALOG_COMPATIBLE
    parameter NUM_ANALOG_PADS,
`endif
    parameter NUM_BIDIR_PADS
    )(
    input  logic clk,       // clock
    input  logic rst_n,     // reset (active low)
    
`ifdef ANALOG_COMPATIBLE
    inout  wire [NUM_ANALOG_PADS-1:0] analog,     // Analog
`endif
    input  wire [NUM_INPUT_PADS-1 :0] input_in,   // Input value
    output wire [NUM_OUTPUT_PADS-1:0] output_out, // Output value
    input  wire [NUM_BIDIR_PADS-1 :0] bidir_in,   // Input value
    output logic [NUM_BIDIR_PADS-1 :0] bidir_out, // Output value
    output wire [NUM_BIDIR_PADS-1 :0] bidir_oe    // Output enable
);

    // Set all bidir as output
    assign bidir_oe = '1;

    logic _unused;
    assign _unused = &bidir_in;

    // 8 bit counter, enabled when all inputs are high; its top bits drive the outputs
    localparam int W = 8;
    logic [W-1:0] count;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            count <= '0;
        end else begin
            if (&input_in) begin
                count <= count + 1;
            end
        end
    end

    assign output_out = count[W-1 -: NUM_OUTPUT_PADS];

    logic [3:0] count1;
    logic [3:0] count2;

    counter counter_1 (
        .clk  (clk),
        .count  (count1)
    );

    counter counter_2 (
        .clk  (clk),
        .count  (count2)
    );

    // bidir[0]: parity of both macro counters and the low bits of the core counter, the
    // other bidirs (if any) low
    always_comb begin
        bidir_out = '0;
        bidir_out[0] = (^count1) ^ (^count2) ^ (^count[W-NUM_OUTPUT_PADS-1:0]);
    end

endmodule

`default_nettype wire
