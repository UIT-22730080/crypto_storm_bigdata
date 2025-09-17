import threading, asyncio, json, queue, time
from streamparse.spout import Spout
import websockets

class BinanceSpout(Spout):
    outputs = ['symbol', 'price', 'timestamp_ms']

    def initialize(self, conf, ctx):
        self.q = queue.Queue()
        self.symbol = conf.get("symbol", "btcusdt")
        self.running = True
        threading.Thread(target=self._runner, daemon=True).start()

    def _runner(self):
        asyncio.run(self._ws_loop())

    async def _ws_loop(self):
        uri = f"wss://stream.binance.com:9443/ws/{self.symbol}@trade"
        while self.running:
            try:
                async with websockets.connect(uri, ping_interval=20, ping_timeout=10) as ws:
                    async for msg in ws:
                        self.q.put(msg)
            except Exception as e:
                self.log(f"WS error: {e}")
                await asyncio.sleep(5)

    def next_tuple(self):
        try:
            raw = self.q.get_nowait()
        except queue.Empty:
            time.sleep(0.01)
            return
        try:
            data = json.loads(raw)
            price = float(data.get('p') or data.get('price') or 0.0)
            ts = int(data.get('T') or round(time.time()*1000))
            self.emit([self.symbol, price, ts])  # không set id → chạy non-reliable
        except Exception as e:
            self.log(f"parse error: {e}")
