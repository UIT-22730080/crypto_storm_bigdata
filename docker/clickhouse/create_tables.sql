-- Use the crypto database
USE crypto;

-- Create table for crypto trading data
CREATE TABLE IF NOT EXISTS crypto_trades (
    symbol String,
    price Float64,
    timestamp_ms UInt64,
    moving_average Float64,
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(toDateTime(timestamp_ms / 1000))
ORDER BY (symbol, timestamp_ms)
TTL toDateTime(timestamp_ms / 1000) + INTERVAL 30 DAY
SETTINGS index_granularity = 8192;

-- Create materialized view for hourly aggregations
CREATE MATERIALIZED VIEW IF NOT EXISTS crypto_hourly_stats
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(hour_start)
ORDER BY (symbol, hour_start)
AS SELECT
    symbol,
    toStartOfHour(toDateTime(timestamp_ms / 1000)) as hour_start,
    count() as trade_count,
    min(price) as min_price,
    max(price) as max_price,
    avg(price) as avg_price,
    avg(moving_average) as avg_moving_average
FROM crypto_trades
GROUP BY symbol, hour_start;

-- Create table for daily statistics
CREATE TABLE IF NOT EXISTS crypto_daily_stats (
    symbol String,
    date Date,
    trade_count UInt64,
    min_price Float64,
    max_price Float64,
    avg_price Float64,
    open_price Float64,
    close_price Float64,
    volume Float64,
    created_at DateTime DEFAULT now()
) ENGINE = ReplacingMergeTree(created_at)
PARTITION BY toYYYYMM(date)
ORDER BY (symbol, date)
SETTINGS index_granularity = 8192;

