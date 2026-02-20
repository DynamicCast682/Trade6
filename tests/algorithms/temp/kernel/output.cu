#include <math.h>
#include <stdio.h>
#include <stdint.h>
#include <float.h>

#define DEBUG true
#define MAX_TF 8

struct InputArrays {
  const bool *scu;
  const unsigned short int *sci;
  const float *low;
  const float *close;
  const unsigned int *data_lens;
  const unsigned int *data_offsets;
};

struct Frames {
  const float *plus_frame;
  const float *minus_frame;
  const float *adx_frame;
};

struct TradeConsts {
  unsigned int num_tasks;
  unsigned int total_m;
  unsigned int tf_count;
  uint64_t current_len;
  uint64_t current_offset;
  unsigned short int candles_offset;
  float slmk;
  float slpk;
  uint64_t last_candle_index_p1;
};

struct TradeState {
  bool in_position;
  bool allow_slop_loss_finder;
  bool block_trade;
  bool stage_cond_end;
  float current_price;
  unsigned short int current_tfi;
  unsigned short int deal_open_tfi;
  float current_sl;
  float current_commission_sl;
  short int current_size;
  uint64_t current_index;
};

struct OutputArrays {
  float *sls;
  short int *signals;
  float *deal_close_price;
  unsigned short int *part_deal_exit_tfis;
  bool *is_final_close;
  float *debug;
  uint64_t *debug_task_id;
};

struct StopLossState {
  uint64_t stage;
  uint64_t last_stage;
  unsigned short int tfi;
  bool last_is_minus_more_plus;
  float min_low;
};

__device__ float define_current_sl(
  const InputArrays *input_arrays,
  const Frames *frames,
  const TradeConsts *trade_consts,
  const TradeState *state
) {
  bool join = false;


  float max_minus = -FLT_MAX;
  float max_minus_sl = input_arrays->low[state->current_index];

  for (uint64_t i = state->current_index; i > 0; i--) {
    const uint64_t fi = max(state->current_tfi - 1, 0) * trade_consts->total_m + i;
    if (isnan(frames->adx_frame[fi])) {
      break;
    }

    if (frames->minus_frame[fi] > frames->plus_frame[fi]) {
      join = true;
      if (frames->minus_frame[fi] > max_minus) {
        max_minus = frames->minus_frame[fi];
        max_minus_sl = input_arrays->low[i];
      }
    } else if (join) {
      break;
    }
  }
  return max_minus_sl;
}

__device__ void clear_stop_loss_states(StopLossState *states) {
  for (unsigned short int i = 0; i < MAX_TF; i++) {
    states[i].last_is_minus_more_plus = false;
    states[i].min_low = FLT_MAX;
    states[i].stage = 0;
    states[i].tfi = i;
  }
}

extern "C" __global__
void build_signals_batch(


  const bool *scu, // (m, )
  const unsigned short int *sci, // (m, )
  const float *low,
  const float *close,

  const float *plus_frame, // (8, m)
  const float *minus_frame, // (8, m)
  const float *adx_frame, // (8, m)

  const unsigned int *data_lens,
  const unsigned int *data_offsets,

  const unsigned int num_tasks,
  const unsigned int total_m,
  const unsigned int tf_count,

  float *sls,
  short int *signals,
  float *deal_close_price,
  unsigned short int *part_deal_exit_tfis,
  bool *is_final_close,
  float *debug,
  uint64_t *debug_task_id
) {
  const uint64_t task_id = blockIdx.x * blockDim.x + threadIdx.x;

  if (task_id >= num_tasks) return;

  const InputArrays input = {scu, sci, low, close, data_lens, data_offsets};
  const Frames frames = {plus_frame, minus_frame, adx_frame};
  OutputArrays output = {sls, signals, deal_close_price, part_deal_exit_tfis, is_final_close, debug, debug_task_id};
  TradeState state = {false, false, false, false, 0.0f, 0, 0, 0.0f, 0.0f, 0, 0};


  output.debug_task_id[task_id] = task_id;

  uint64_t current_len = input.data_lens[task_id];
  uint64_t current_offset = input.data_offsets[task_id];

  const TradeConsts trade_consts = {
    num_tasks,
    total_m,
    tf_count,
    current_len,
    current_offset,
    10,
    0.998f,
    1.001f,
    current_offset + current_len
  };
  StopLossState sl_states[MAX_TF];
  clear_stop_loss_states(sl_states);


  if (trade_consts.current_len <= trade_consts.candles_offset) {
    for (uint64_t i = trade_consts.current_offset; i < trade_consts.last_candle_index_p1; i++) {
      output.debug[i] = -1.0f;
    }
    return;
  }


  for (uint64_t i = trade_consts.current_offset; i < trade_consts.last_candle_index_p1; i++) {
    state.current_index = i;
    output.debug[i] = input.close[i];
    if ((i <= trade_consts.current_offset + trade_consts.candles_offset) || (
          i >= trade_consts.last_candle_index_p1 - trade_consts.candles_offset)) {
      if (state.in_position) {
        output.signals[i] = -state.current_size;
        output.deal_close_price[i] = input.close[i];
        output.is_final_close[i] = true;
        state.in_position = false;
      }
    } else {
      const uint64_t fi = state.current_tfi * total_m + i;
      if (isnan(frames.adx_frame[fi])) {
        output.debug[i] = -1.0f;
      } else {
        if (input.scu[i] && !state.in_position) {
          clear_stop_loss_states(sl_states);
          state.allow_slop_loss_finder = false;
          state.in_position = true;
          state.stage_cond_end = false;
          state.current_price = input.close[i];
          state.current_tfi = input.sci[i];
          state.deal_open_tfi = input.sci[i];
          state.current_size = 100;
          state.current_commission_sl = input.close[i] * trade_consts.slpk;
          // state.current_sl = define_current_sl(&input, &frames, &trade_consts, &state);
          state.current_sl = input.low[i] * trade_consts.slmk;

          output.signals[i] = state.current_size;
          output.sls[i] = state.current_sl;
        } else if (state.in_position) {
          const uint64_t deal_open_fi = state.deal_open_tfi * total_m + i;
          const uint64_t deal_open_fi_p1 = min(state.deal_open_tfi + 1, MAX_TF - 1) * total_m + i;
          const bool final_deal_close_cond = ((minus_frame[deal_open_fi] > adx_frame[deal_open_fi]) && (
                                                adx_frame[deal_open_fi] > plus_frame[deal_open_fi])) && (
                                               (minus_frame[deal_open_fi_p1] > adx_frame[deal_open_fi_p1]) && (
                                                 adx_frame[deal_open_fi_p1] > plus_frame[deal_open_fi_p1]));

          if (input.low[i] < state.current_sl) {
            state.in_position = false;
            output.signals[i] = -state.current_size;
            output.deal_close_price[i] = state.current_sl;
          } else if (final_deal_close_cond) {
            state.in_position = false;
            output.signals[i] = -state.current_size;
            output.is_final_close[i] = true;
          } else if ((frames.adx_frame[fi] > frames.plus_frame[fi]) && (frames.adx_frame[fi] > frames.minus_frame[fi])
                     && !state.stage_cond_end) {
            clear_stop_loss_states(sl_states);
            state.allow_slop_loss_finder = true;
            output.part_deal_exit_tfis[i] = state.current_tfi;

            state.current_size -= 10;

            output.signals[i] = -10;
            output.deal_close_price[i] = input.close[i];

            if (state.current_tfi >= MAX_TF - 1) {
              state.stage_cond_end = true;
            }
            state.current_tfi = min(MAX_TF - 1, state.current_tfi + 1);
            if (state.current_size <= 0) {
              state.in_position = false;
            }
          }
          if (state.allow_slop_loss_finder) {
            const unsigned short int finder_current_tfi = state.current_tfi - 1;
            for (int finder_tfi = finder_current_tfi; finder_tfi >= 0; finder_tfi--) {
              const uint64_t finder_fi = finder_tfi * total_m + i;
              if (i <= 0 || isnan(adx_frame[finder_fi])) {
                continue;
              }
              const bool minus_more_plus = minus_frame[finder_fi] > plus_frame[finder_fi];
              if ((plus_frame[finder_fi] > adx_frame[finder_fi]) && (
                    plus_frame[finder_fi - 1] <= adx_frame[finder_fi - 1])) {
                const float min_low = sl_states[finder_tfi].min_low == FLT_MAX
                                        ? state.current_commission_sl
                                        : sl_states[finder_tfi].min_low;
                state.current_sl = max(state.current_commission_sl, min_low);
                state.allow_slop_loss_finder = false;

                output.sls[i] = state.current_sl;
                break;
              }
              if (!sl_states[finder_tfi].last_is_minus_more_plus && minus_more_plus) {
                sl_states[finder_tfi].min_low = FLT_MAX;
              }
              if (minus_more_plus) {
                sl_states[finder_tfi].min_low = min(sl_states[finder_tfi].min_low, low[i]);
              }
              sl_states[finder_tfi].last_is_minus_more_plus = minus_more_plus;
            }
          }
        }
      }
    }
  }
}
