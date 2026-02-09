#include <math.h>
#define DEBUG true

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
    int16_t* signals,
    float* deal_close_price
) {
    int task_id = blockIdx.x * blockDim.x + threadIdx.x;

    if (task_id >= num_tasks) return;

    uint16_t current_len = data_lens[task_id];
    uint16_t current_offset = data_offsets[task_id];

    bool in_position = false;
    bool stage_cond_end = false;
    float current_price = 0.0f;
    uint16_t current_tfi = 0;
    float current_sl = 0.0f;
    int16_t current_size = 0;

    for (uint64_t i = current_offset; i < current_offset + current_len; i++) {
      const uint32_t fi = current_tfi * total_m + i;
      if (isnan(adx_frame[fi])) {

      } else if (scu[i] && !in_position) {
        in_position = true;
        stage_cond_end = false;
        current_price = close[i];
        current_tfi = sci[i];
        current_sl = low[i] * 0.98f;
        current_size = 100;

        signals[i] = current_size;
        sls[i] = current_sl;
      } else if (in_position) {
        if (low[i] < current_sl) {
          in_position = false;
          signals[i] = -current_size;
          deal_close_price[i] = current_sl;

        } else if ((adx_frame[fi] > plus_frame[fi]) && (adx_frame[fi] > minus_frame[fi]) && !stage_cond_end) {
          current_tfi = current_tfi + 1;
          current_sl = current_price * 1.01f;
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