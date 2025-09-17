from streamparse.bolt import Bolt
from collections import deque

def _is_tick(tup):
    # tick tuple: component="__system" hoặc stream="__tick"
    return getattr(tup, "component", "") == "__system" or getattr(tup, "stream", "") == "__tick"

class MovingAvgBolt(Bolt):
    # CHỈ 4 TRƯỜNG – khớp với PrintBolt
    outputs = ['symbol', 'price', 'timestamp_ms', 'moving_average']

    def initialize(self, conf, ctx):
        self.window = int(conf.get("ma.window", 10))
        self.buf = deque(maxlen=self.window)

    def process(self, tup):
        if _is_tick(tup):
            return
        symbol, price, ts_ms = tup.values
        price = float(price)
        self.buf.append(price)
        ma = sum(self.buf) / len(self.buf)
        # emit đúng 4 trường như outputs
        self.emit([symbol, price, ts_ms, ma])
