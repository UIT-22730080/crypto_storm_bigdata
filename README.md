# Crypto Storm - Real-time Crypto Data Pipeline

A real-time cryptocurrency data processing pipeline using Apache Storm, Binance WebSocket API, and ClickHouse for data storage.

## Architecture
```
Binance WebSocket → BinanceSpout → MovingAvgBolt → ClickHouseBolt → PrintBolt
                                                        ↓
                                                   ClickHouse DB
```

## Quick Start

### 1. Start the system
```bash
# Build and start all services
docker compose build supervisor submitter
docker compose up -d zk nimbus ui supervisor clickhouse

# Submit topology
docker compose run --rm submitter \
  env LEIN_ROOT=1 \
  wait-nimbus sparse submit --environment docker --name crypto_storm
```

### 2. Create ClickHouse tables (first time only)
```bash
docker compose exec -T clickhouse clickhouse-client < docker/clickhouse/create_tables.sql
```

## ClickHouse Data Access

### Direct CLI Access
```bash
# Interactive ClickHouse client
docker compose exec clickhouse clickhouse-client

# Then run queries:
USE crypto;
SELECT * FROM crypto_trades LIMIT 10;
```

### Essential Query Commands

#### Recent Trades
```bash
docker compose exec -T clickhouse clickhouse-client --query "USE crypto; SELECT symbol, price, moving_average, toDateTime(timestamp_ms/1000) as trade_time FROM crypto_trades ORDER BY timestamp_ms DESC LIMIT 10"
```

#### Trade Statistics
```bash
docker compose exec -T clickhouse clickhouse-client --query "USE crypto; SELECT count() as total_trades, min(price) as min_price, max(price) as max_price, avg(price) as avg_price FROM crypto_trades"
```

#### Hourly Aggregations
```bash
docker compose exec -T clickhouse clickhouse-client --query "USE crypto; SELECT * FROM crypto_hourly_stats ORDER BY hour_start DESC LIMIT 24"
```

#### Database Info
```bash
docker compose exec -T clickhouse clickhouse-client --query "USE crypto; SHOW TABLES"
docker compose exec -T clickhouse clickhouse-client --query "USE crypto; SELECT count() FROM crypto_trades"
```

### Quick Query Scripts
```bash
# Database overview
./scripts/quick_query.sh info

# Recent trades  
./scripts/quick_query.sh recent 10

# Live monitoring
./scripts/quick_query.sh live

# Hourly statistics
./scripts/quick_query.sh hourly 24
```

### Web Interface
- **Storm UI**: http://localhost:8080
- **ClickHouse HTTP**: http://localhost:8123

### Common SQL Queries
```sql
-- Use crypto database
USE crypto;

-- Recent trades with formatted time
SELECT 
    symbol,
    price,
    moving_average,
    toDateTime(timestamp_ms/1000) as trade_time
FROM crypto_trades 
ORDER BY timestamp_ms DESC 
LIMIT 20;

-- Price movements vs moving average
SELECT 
    toDateTime(timestamp_ms/1000) as time,
    price,
    moving_average,
    price - moving_average as deviation
FROM crypto_trades 
ORDER BY timestamp_ms DESC 
LIMIT 50;

-- Hourly trade statistics
SELECT 
    toStartOfHour(toDateTime(timestamp_ms/1000)) as hour,
    count() as trades,
    avg(price) as avg_price,
    min(price) as min_price,
    max(price) as max_price
FROM crypto_trades 
GROUP BY hour 
ORDER BY hour DESC 
LIMIT 24;
```

## Management Commands

### Check Status
```bash
docker compose ps
docker compose logs clickhouse
docker compose logs supervisor
```

### Stop/Start
```bash
# Kill topology
docker compose run --rm submitter env LEIN_ROOT=1 \
  wait-nimbus sparse kill --environment docker -n crypto_storm

# Clean restart
docker compose down -v
docker compose up -d
```

## Sample Output
```json
{"symbol":"btcusdt","price":116759.11,"timestamp_ms":1758100485000,"moving_average":116759.11}
```