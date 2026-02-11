#include <math.h>
#include <stdio.h>
#include <stdint.h>
#define DEBUG true

struct TradeConsts {
  unsigned int num_tasks;
  unsigned int total_m;
  uint64_t current_len;
  uint64_t current_offset;
  unsigned short int candles_offset;
  float slmk;
  float slpk;
  uint64_t last_candle_index_p1;
};

__device__ float define_current_sl(
  const TradeConsts* trade_consts
) {
  const bool join = false;
  const bool end = false;
  while (!join || !end) {
    break;
  }
  return 1.0f;
}

extern "C" __global__
void build_signals_batch(


    const bool* scu, // (m, )
    const unsigned short int* sci, // (m, )
    const float* low,
    const float* close,
    const float* plus_frame, // (8, m)
    const float* minus_frame, // (8, m)
    const float* adx_frame, // (8, m)

    const unsigned int* data_lens,
    const unsigned int* data_offsets,

    const unsigned int num_tasks,
    const unsigned int total_m,

    float* sls,
    short int* signals,
    float* deal_close_price,
    unsigned short int* part_deal_exit_tfis,
    float* debug,
    uint64_t* debug_task_id
) {
    const uint64_t task_id = blockIdx.x * blockDim.x + threadIdx.x;

    if (task_id >= num_tasks) return;
    debug_task_id[task_id] = task_id;


    uint64_t current_len = data_lens[task_id];
    uint64_t current_offset = data_offsets[task_id];

    const TradeConsts trade_consts = {
      num_tasks,
      total_m,
      current_len,
      current_offset,
      10,
      0.998f,
      1.001f,
      current_offset + current_len
    };

    bool in_position = false;
    bool block_trade = false;
    bool stage_cond_end = false;
    float current_price = 0.0f;
    unsigned short int current_tfi = 0;
    float current_sl = 0.0f;
    short int current_size = 0;




    if (trade_consts.current_len <= trade_consts.candles_offset) {
      for (uint64_t i = trade_consts.current_offset; i < trade_consts.last_candle_index_p1; i++) {
        debug[i] = -1.0f;
      }
      return;
    }


    for (uint64_t i = trade_consts.current_offset; i < trade_consts.last_candle_index_p1; i++) {
      const uint64_t fi = current_tfi * total_m + i;
      debug[i] = close[i];
      if (i <= trade_consts.current_offset + trade_consts.candles_offset) {

      } else if (i >= trade_consts.last_candle_index_p1 - trade_consts.candles_offset) {
        if (in_position) {
          signals[i] = -current_size;
          deal_close_price[i] = close[i];
          in_position = false;
        }


      } else if (isnan(adx_frame[fi])) {
        debug[i] = -1.0f;
      } else if (scu[i] && !in_position) {
        in_position = true;
        stage_cond_end = false;
        current_price = close[i];
        current_tfi = sci[i];
        current_sl = low[i] * trade_consts.slmk;
        current_size = 100;

        signals[i] = current_size;
        sls[i] = current_sl;
      } else if (in_position) {
        if (low[i] < current_sl) {
          in_position = false;
          signals[i] = -current_size;
          deal_close_price[i] = current_sl;

        }
         else if ((adx_frame[fi] > plus_frame[fi]) && (adx_frame[fi] > minus_frame[fi]) && !stage_cond_end) {
          part_deal_exit_tfis[i] = current_tfi;
          current_tfi = current_tfi + 1;
          current_sl = current_price * trade_consts.slpk;
          current_size -= 10;

          signals[i] = -10;
          sls[i] = current_sl;
          deal_close_price[i] = close[i];
          if (current_tfi >= 7) {
            stage_cond_end = true;
          }
          if (current_size <= 0) {
            in_position = false;
          }
        }
      }
    }
}