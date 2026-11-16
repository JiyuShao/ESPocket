#pragma once
// Host-only ROM boundary adapter. zlib verifies the real packed stream; this
// does not claim to execute ESP32-S3 ROM code. Device acceptance covers that.
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <zlib.h>
struct tinfl_decompressor { bool initialized; uint8_t huffman_tables[11264]; };
inline constexpr int TINFL_FLAG_PARSE_ZLIB_HEADER=1;
inline constexpr int TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF=4;
enum tinfl_status { TINFL_STATUS_FAILED=-1,TINFL_STATUS_DONE=0,TINFL_STATUS_NEEDS_MORE_INPUT=1,TINFL_STATUS_HAS_MORE_OUTPUT=2 };
inline int orbit_test_rom_status=0;
inline int orbit_test_rom_consumed_delta=0,orbit_test_rom_produced_delta=0;
inline void tinfl_init(tinfl_decompressor *state) { state->initialized=true; }
inline tinfl_status tinfl_decompress(tinfl_decompressor *state,const uint8_t *input,size_t *input_bytes,
    uint8_t *output_start,uint8_t *output_next,size_t *output_bytes,int flags)
{
    assert(state->initialized && output_start==output_next);
    assert(flags==(TINFL_FLAG_PARSE_ZLIB_HEADER|TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF));
    if(orbit_test_rom_status)return static_cast<tinfl_status>(orbit_test_rom_status);
    uLong in=*input_bytes;uLongf out=*output_bytes;
    int result=uncompress2(output_start,&out,input,&in);
    *input_bytes=in+orbit_test_rom_consumed_delta;*output_bytes=out+orbit_test_rom_produced_delta;
    return result==Z_OK?TINFL_STATUS_DONE:TINFL_STATUS_FAILED;
}
