import numpy as np
import pandas as pd


class FirstPart:
  def __init__(self, algo: "DirectionalIndexMTFV2"):
    self.algo = algo
    self.TF_ORDER = self.algo.TF_ORDER
    self.TF_ORDER_LEN = self.algo.TF_ORDER_LEN
    self.TF_ORDER_ARRAY = np.array(['UNKNOWN'] + list(self.TF_ORDER))
    self.m1_ind = self.algo.m1_ind
    self.l = self.algo.l

    self.fh_frame = pd.DataFrame([], columns=list(self.TF_ORDER))
    self.sh_frame = pd.DataFrame([], columns=list(self.TF_ORDER[1:]))
    self.adx_up = pd.DataFrame([])
    self.adx_up_shift = pd.DataFrame([])


  def build(self):



    for i in range(self.TF_ORDER_LEN):
      tf = self.TF_ORDER[i]
      self.adx_up[tf]: pd.Series = (self.m1_ind[tf]["+DI"] > self.m1_ind[tf]["-DI"])
      self.adx_up[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["+DI"])
      self.adx_up[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["-DI"])
      self.adx_up_shift[tf] = self.adx_up[tf].shift(1, fill_value=False)

      self.fh_frame[tf] = self.adx_up_shift[tf] & self.algo._cross_down(self.m1_ind[tf]["ADX"],
                                                                                      self.m1_ind[tf]["+DI"])

      if i + 1 < self.TF_ORDER_LEN:
        tf1 = self.TF_ORDER[i + 1]
        self.sh_frame[tf1] = (self.m1_ind["h1"]["ADX"] > self.m1_ind["h1"]["-DI"])
        self.sh_frame[tf1] &= (self.m1_ind["h1"]["+DI"] > self.m1_ind["h1"]["ADX"])

        self.sh_frame[tf1] &= self.algo._cross_down(self.m1_ind[tf1]["ADX"],
                                                                   self.m1_ind[tf1]["+DI"])
        self.sh_frame[tf1] &= (self.m1_ind[tf1]["ADX"] > self.m1_ind[tf1]["-DI"])
        self.sh_frame[tf1] &= (self.m1_ind[tf1]["+DI"] > self.m1_ind[tf1]["ADX"])

      self.fh_array = self.fh_frame.to_numpy(dtype=np.bool8)
      self.fh_trigger_timeframe = self.get_trigger_timeframe_array(self.fh_array)
      self.fh_summary = np.any(self.fh_array, axis=1)



      self.sh_array = self.sh_frame.to_numpy(dtype=np.bool8)
      self.sh_trigger_timeframe = self.get_trigger_timeframe_array(self.sh_array)
      self.sh_summary = np.any(self.sh_array, axis=1)

      self.long_cond = self.fh_summary | self.sh_summary

      self.fp_text = 'Триггер первой части алгоритма (Long)\n'
      self.sign_string = np.full(self.l, "", dtype=object)

      msg_all = np.char.add(
        "Триггер первой части алгоритма (Long)\nТаймфрейм триггера первой половины первой части: ",
        np.char.add(
          self.fh_trigger_timeframe.astype(str),
          np.char.add(
            "\nТаймфрейм триггера второй половины первой части: ",
            self.sh_trigger_timeframe.astype(str)
          ),
        ),
      )  # msg_all.shape == (self.l,)

      self.sign_string[self.long_cond] = msg_all[self.long_cond]


      self.sign_string = self.sign_string.astype(str)
      self.sign_string = np.char.replace(self.sign_string, "\n", "<br>")
      # self.fh_sign_string = np.char.add('Таймфрейм тригера: ', self.fh_trigger_timeframe)

  def get_trigger_timeframe_array(self, frame):
    ag = np.tile(np.arange(frame.shape[1]) + 1,
                 (frame.shape[0], 1))
    gr_union = frame * ag
    max_index = np.max(
      np.column_stack((np.zeros(gr_union.shape[0], dtype=gr_union.dtype), gr_union)), axis=1)
    trigger_timeframe = self.TF_ORDER_ARRAY[max_index]
    return trigger_timeframe


