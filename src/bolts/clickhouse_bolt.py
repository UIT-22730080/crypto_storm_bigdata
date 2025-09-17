import os
import time
from streamparse.bolt import Bolt
from clickhouse_driver import Client
from clickhouse_driver.errors import NetworkError, ServerException
import json

def _is_tick(tup):
    """Check if tuple is a system tick tuple"""
    return getattr(tup, "component", "") == "__system" or getattr(tup, "stream", "") == "__tick"

class ClickHouseBolt(Bolt):
    outputs = ['symbol', 'price', 'timestamp_ms', 'moving_average']  # Pass-through data

    def initialize(self, conf, ctx):
        """Initialize ClickHouse connection and configuration"""
        # Get ClickHouse connection parameters from environment or config
        self.ch_host = os.environ.get('CH_HOST', 'clickhouse')
        self.ch_port = int(os.environ.get('CH_PORT', 9000))
        self.ch_database = os.environ.get('CH_DB', 'crypto')
        self.ch_user = os.environ.get('CH_USER', 'storm')
        self.ch_password = os.environ.get('CH_PASS', 'storm123')
        
        # Batch configuration
        self.batch_size = int(conf.get("clickhouse.batch_size", 100))
        self.batch_timeout = float(conf.get("clickhouse.batch_timeout", 5.0))  # seconds
        
        # Initialize batch storage
        self.batch = []
        self.last_flush = time.time()
        
        # Connection retry configuration
        self.max_retries = int(conf.get("clickhouse.max_retries", 3))
        self.retry_delay = float(conf.get("clickhouse.retry_delay", 1.0))
        
        # Initialize ClickHouse client
        self.client = None
        self._connect()
        
        self.log(f"ClickHouseBolt initialized - Host: {self.ch_host}:{self.ch_port}, DB: {self.ch_database}")

    def _connect(self):
        """Establish connection to ClickHouse with retry logic"""
        for attempt in range(self.max_retries):
            try:
                self.client = Client(
                    host=self.ch_host,
                    port=self.ch_port,
                    database=self.ch_database,
                    user=self.ch_user,
                    password=self.ch_password,
                    connect_timeout=10,
                    send_receive_timeout=30
                )
                
                # Test connection
                self.client.execute('SELECT 1')
                self.log(f"Successfully connected to ClickHouse (attempt {attempt + 1})")
                return
                
            except Exception as e:
                self.log(f"Failed to connect to ClickHouse (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay * (2 ** attempt))  # Exponential backoff
                else:
                    self.log("Max connection attempts reached. Will retry on next tuple.")
                    self.client = None

    def _flush_batch(self):
        """Flush current batch to ClickHouse"""
        if not self.batch:
            return
            
        if not self.client:
            self.log("No ClickHouse connection, attempting to reconnect...")
            self._connect()
            if not self.client:
                self.log("Failed to reconnect to ClickHouse, dropping batch")
                self.batch.clear()
                return
        
        try:
            # Insert batch data
            self.client.execute(
                'INSERT INTO crypto_trades (symbol, price, timestamp_ms, moving_average) VALUES',
                self.batch
            )
            
            batch_size = len(self.batch)
            self.log(f"Successfully inserted {batch_size} records to ClickHouse")
            self.batch.clear()
            self.last_flush = time.time()
            
        except (NetworkError, ServerException) as e:
            self.log(f"ClickHouse error during batch insert: {e}")
            # Try to reconnect for next batch
            self.client = None
            self._connect()
            # Clear batch to avoid infinite retry
            self.batch.clear()
            
        except Exception as e:
            self.log(f"Unexpected error during batch insert: {e}")
            self.batch.clear()

    def _should_flush(self):
        """Check if batch should be flushed based on size or time"""
        return (len(self.batch) >= self.batch_size or 
                (time.time() - self.last_flush) >= self.batch_timeout)

    def process(self, tup):
        """Process incoming tuple and batch for ClickHouse insertion"""
        if _is_tick(tup):
            # On tick, flush if timeout reached
            if (time.time() - self.last_flush) >= self.batch_timeout:
                self._flush_batch()
            return
        
        try:
            # Extract values from tuple
            values = list(tup.values)
            symbol, price, timestamp_ms, moving_average = (values + [None] * 4)[:4]
            
            # Validate and convert data types
            symbol = str(symbol) if symbol is not None else 'unknown'
            price = float(price) if price is not None else 0.0
            timestamp_ms = int(timestamp_ms) if timestamp_ms is not None else int(time.time() * 1000)
            moving_average = float(moving_average) if moving_average is not None else 0.0
            
            # Add to batch
            self.batch.append((symbol, price, timestamp_ms, moving_average))
            
            # Check if we should flush
            if self._should_flush():
                self._flush_batch()
            
            # Emit data downstream (pass-through)
            self.emit([symbol, price, timestamp_ms, moving_average])
            
        except Exception as e:
            self.log(f"Error processing tuple: {e} | values={tup.values}")
            # Don't let processing errors kill the bolt
            return

    def cleanup(self):
        """Cleanup when bolt is shutting down"""
        try:
            # Flush any remaining batch data
            if self.batch:
                self._flush_batch()
                
            # Close ClickHouse connection
            if self.client:
                self.client.disconnect()
                self.log("ClickHouse connection closed")
                
        except Exception as e:
            self.log(f"Error during cleanup: {e}")
