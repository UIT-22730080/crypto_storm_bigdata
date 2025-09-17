from streamparse import Topology
from spouts.binance_spout import BinanceSpout
from bolts.moving_avg_bolt import MovingAvgBolt
from bolts.clickhouse_bolt import ClickHouseBolt
from bolts.print_bolt import PrintBolt

class CryptoStormTopology(Topology):
    binance = BinanceSpout.spec() # Spout: đọc trade realtime từ Binance qua WebSocket
    ma      = MovingAvgBolt.spec(inputs=[binance]) # Bolt tính trung bình động (moving average)
    ch      = ClickHouseBolt.spec(inputs=[ma]) # Bolt lưu dữ liệu vào ClickHouse
    pr      = PrintBolt.spec(inputs=[ch]) # Bolt in kết quả ra log (JSON)
