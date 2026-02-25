#ifndef DMI_FIXED_CUH
#define DMI_FIXED_CUH
// #include <float.h>

struct DMI {
    float plus_di;
    float minus_di;
    float adx;
};

template<int PERIOD = 14>
__device__ DMI calculate_dmi_fixed(
    const float (&high)[PERIOD * 2],
    const float (&low)[PERIOD * 2],
    const float (&close)[PERIOD * 2]
) {
    DMI result = {0.0f, 0.0f, 0.0f};

    float sum_tr = 0.0f;
    float sum_plus_dm = 0.0f;
    float sum_minus_dm = 0.0f;

    for (int i = 1; i <= PERIOD; i++) {
        float h_l = high[i] - low[i];
        float h_c = fabsf(high[i] - close[i-1]);
        float l_c = fabsf(low[i] - close[i-1]);
        float tr = fmaxf(h_l, fmaxf(h_c, l_c));

        float up = high[i] - high[i-1];
        float down = low[i-1] - low[i];

        float plus_dm = (up > down && up > 0) ? up : 0.0f;
        float minus_dm = (down > up && down > 0) ? down : 0.0f;

        sum_tr += tr;
        sum_plus_dm += plus_dm;
        sum_minus_dm += minus_dm;
    }

    float smooth_tr = sum_tr;
    float smooth_plus_dm = sum_plus_dm;
    float smooth_minus_dm = sum_minus_dm;

    for (int i = PERIOD + 1; i < PERIOD * 2; i++) {
        float h_l = high[i] - low[i];
        float h_c = fabsf(high[i] - close[i-1]);
        float l_c = fabsf(low[i] - close[i-1]);
        float tr = fmaxf(h_l, fmaxf(h_c, l_c));

        float up = high[i] - high[i-1];
        float down = low[i-1] - low[i];

        float plus_dm = (up > down && up > 0) ? up : 0.0f;
        float minus_dm = (down > up && down > 0) ? down : 0.0f;

        smooth_tr = smooth_tr - (smooth_tr / PERIOD) + tr;
        smooth_plus_dm = smooth_plus_dm - (smooth_plus_dm / PERIOD) + plus_dm;
        smooth_minus_dm = smooth_minus_dm - (smooth_minus_dm / PERIOD) + minus_dm;
    }

    if (smooth_tr > 0.0f) {
        result.plus_di = 100.0f * smooth_plus_dm / smooth_tr;
        result.minus_di = 100.0f * smooth_minus_dm / smooth_tr;

        float sum_di = result.plus_di + result.minus_di;
        if (sum_di > 0.0f) {
            result.adx = 100.0f * fabsf(result.plus_di - result.minus_di) / sum_di;
        }
    }

    return result;
}
#endif