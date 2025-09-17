from streamparse.bolt import Bolt
import json

class PrintBolt(Bolt):
    outputs = []  

    def process(self, tup):
        try:
            v = list(tup.values)
            symbol, price, ts_ms, ma = (v + [None]*4)[:4]
            out = {
                "symbol": str(symbol),
                "price": float(price),
                "timestamp_ms": int(ts_ms),
                "moving_average": float(ma),
            }
            # log JSON 1 dòng để grep/follow
            self.log("PRINT: " + json.dumps(out, ensure_ascii=False))
        except Exception as e:
            # đừng để bolt chết – log lỗi rồi bỏ qua
            self.log(f"PRINT_ERR: {e} | values={tup.values}")
            return



