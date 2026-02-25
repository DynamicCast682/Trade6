#if 0
#include "dmi.cuh"
#endif
#ifndef KERNEL_CONCATENATED
#include "dmi.cuh"
#endif
#include <float.h>
#define PREV_DMI_COUNT 28


extern "C" __global__
void realtime_imitation_dmi(

  const float *high,
  const float *low,
  const float *close,

  const float *prev_high_tf_high,
  const float *prev_high_tf_low,
  const float *prev_high_tf_close,


  const unsigned int *data_lens,
  const unsigned int *data_offsets,

  const unsigned int num_tasks,

  float *realtime_plus,
  float *realtime_minus,
  float *realtime_adx,
  float *debug

) {
  const uint64_t task_id = blockIdx.x * blockDim.x + threadIdx.x;

  if (task_id >= num_tasks) return;

  const unsigned int current_data_len = data_lens[task_id];
  const unsigned int current_data_offset = data_offsets[task_id];

  const uint64_t prev_data_offset = task_id * (PREV_DMI_COUNT - 1);

  float current_high = high[current_data_offset];
  float current_low = low[current_data_offset];
  float current_close = close[current_data_offset];

  for (uint64_t i = current_data_offset; i < current_data_offset + current_data_len; i++) {
    debug[i] = close[i];
    current_high = fmaxf(current_high, high[i]);
    current_low = fminf(current_low, low[i]);
    current_close = close[i];

    float high_mass[PREV_DMI_COUNT];
    float low_mass[PREV_DMI_COUNT];
    float close_mass[PREV_DMI_COUNT];


    // len(prev_high_tf_high) = PREV_DMI_COUNT - 1
    for (uint64_t mass_i = 0; mass_i < PREV_DMI_COUNT - 1; mass_i++) {
      const uint64_t prev_index = prev_data_offset + mass_i;
      if (!isnan(prev_high_tf_high[prev_index]) && !isnan(prev_high_tf_low[prev_index]) && !isnan(
            prev_high_tf_close[prev_index])) {
        high_mass[mass_i] = prev_high_tf_high[prev_index];
        low_mass[mass_i] = prev_high_tf_low[prev_index];
        close_mass[mass_i] = prev_high_tf_close[prev_index];
      } else {
        debug[i] = -1.0;
        return;
      }
    }
    const unsigned int mass_last_index = PREV_DMI_COUNT - 1;
    high_mass[mass_last_index] = current_high;
    low_mass[mass_last_index] = current_low;
    close_mass[mass_last_index] = current_close;

    const DMI new_dmi = calculate_dmi_fixed(high_mass, low_mass, close_mass);
    realtime_plus[i] = new_dmi.plus_di;
    realtime_minus[i] = new_dmi.minus_di;
    realtime_adx[i] = new_dmi.adx;
  }
}
