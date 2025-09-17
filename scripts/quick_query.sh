#!/bin/bash

# Quick query script for ClickHouse data
# Uses docker compose exec to run queries directly

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_header() {
    echo -e "${YELLOW}=== $1 ===${NC}"
}

# Check if ClickHouse is running
if ! docker compose ps clickhouse | grep -q "Up"; then
    echo "❌ ClickHouse container is not running!"
    echo "Start it with: docker compose up -d clickhouse"
    exit 1
fi

# Function to execute query
execute_query() {
    local query="$1"
    docker compose exec -T clickhouse clickhouse-client --query "$query" 2>/dev/null || {
        echo "❌ Query failed: $query"
        return 1
    }
}

case "${1:-info}" in
    "info")
        print_header "Database Information"
        
        print_info "Tables:"
        execute_query "USE crypto; SHOW TABLES"
        
        echo
        print_info "Trade counts:"
        execute_query "USE crypto; SELECT count() as total_trades FROM crypto_trades"
        
        echo
        print_info "Hourly stats count:"
        execute_query "USE crypto; SELECT count() as hourly_records FROM crypto_hourly_stats"
        
        echo
        print_info "Table sizes:"
        execute_query "
        SELECT 
            table,
            formatReadableSize(sum(bytes_on_disk)) as size_on_disk,
            sum(rows) as total_rows
        FROM system.parts 
        WHERE database = 'crypto' AND active = 1
        GROUP BY table
        FORMAT TabSeparated" | while IFS=$'\t' read -r table size rows; do
            echo "  $table: $size ($rows rows)"
        done
        ;;
        
    "recent")
        LIMIT="${2:-10}"
        print_header "Recent $LIMIT Trades"
        execute_query "
        USE crypto;
        SELECT 
            symbol,
            price,
            moving_average,
            toDateTime(timestamp_ms / 1000) as trade_time
        FROM crypto_trades 
        ORDER BY timestamp_ms DESC 
        LIMIT $LIMIT
        FORMAT TabSeparated" | while IFS=$'\t' read -r symbol price ma time; do
            printf "  %-10s \$%-10.2f (MA: \$%-10.2f) %s\n" "$symbol" "$price" "$ma" "$time"
        done
        ;;
        
    "counts")
        print_header "Trade Counts by Symbol"
        execute_query "
        USE crypto;
        SELECT 
            symbol,
            count() as total_trades,
            min(toDateTime(timestamp_ms / 1000)) as first_trade,
            max(toDateTime(timestamp_ms / 1000)) as last_trade,
            avg(price) as avg_price
        FROM crypto_trades 
        GROUP BY symbol 
        ORDER BY total_trades DESC
        FORMAT TabSeparated" | while IFS=$'\t' read -r symbol count first last avg; do
            printf "  %-10s %6s trades, avg: \$%-8.2f, %s to %s\n" "$symbol" "$count" "$avg" "$first" "$last"
        done
        ;;
        
    "hourly")
        HOURS="${2:-24}"
        print_header "Hourly Stats (Last $HOURS hours)"
        execute_query "
        USE crypto;
        SELECT 
            symbol,
            hour_start,
            trade_count,
            min_price,
            max_price,
            avg_price
        FROM crypto_hourly_stats 
        WHERE hour_start >= now() - INTERVAL $HOURS HOUR
        ORDER BY hour_start DESC
        LIMIT 50
        FORMAT TabSeparated" | while IFS=$'\t' read -r symbol hour count min max avg; do
            printf "  %-10s %s: %4s trades, avg: \$%-8.2f, range: \$%-8.2f-\$%-8.2f\n" "$symbol" "$hour" "$count" "$avg" "$min" "$max"
        done
        ;;
        
    "live")
        print_header "Live Data (Press Ctrl+C to stop)"
        while true; do
            clear
            echo -e "${YELLOW}Live Crypto Data - $(date)${NC}"
            echo
            
            # Recent trades
            echo "Recent 5 trades:"
            execute_query "
            USE crypto;
            SELECT 
                symbol,
                price,
                moving_average,
                toDateTime(timestamp_ms / 1000) as trade_time
            FROM crypto_trades 
            ORDER BY timestamp_ms DESC 
            LIMIT 5
            FORMAT TabSeparated" | while IFS=$'\t' read -r symbol price ma time; do
                printf "  %-10s \$%-10.2f (MA: \$%-10.2f) %s\n" "$symbol" "$price" "$ma" "$time"
            done
            
            echo
            echo "Total trades: $(execute_query 'USE crypto; SELECT count() FROM crypto_trades')"
            
            sleep 2
        done
        ;;
        
    "test")
        print_header "Connection Test"
        if execute_query "SELECT 1"; then
            print_info "✅ ClickHouse connection successful"
            
            # Test database access
            if execute_query "USE crypto; SELECT 1"; then
                print_info "✅ Crypto database accessible"
            else
                echo "❌ Cannot access crypto database"
                exit 1
            fi
            
            # Test table access
            if execute_query "USE crypto; SELECT count() FROM crypto_trades"; then
                print_info "✅ crypto_trades table accessible"
            else
                echo "❌ Cannot access crypto_trades table"
                exit 1
            fi
            
            print_info "🎉 All tests passed!"
        else
            echo "❌ ClickHouse connection failed"
            exit 1
        fi
        ;;
        
    *)
        echo "Usage: $0 [command] [options]"
        echo
        echo "Commands:"
        echo "  info           Show database information (default)"
        echo "  recent [N]     Show recent N trades (default: 10)"
        echo "  counts         Show trade counts by symbol"
        echo "  hourly [H]     Show hourly stats for last H hours (default: 24)"
        echo "  live           Show live updating data"
        echo "  test           Test connection and database access"
        echo
        echo "Examples:"
        echo "  $0 info"
        echo "  $0 recent 20"
        echo "  $0 hourly 48"
        echo "  $0 live"
        ;;
esac
