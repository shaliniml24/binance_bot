"""
Binance Futures Testnet Trading Bot
Supports market, limit, stop-limit, and OCO orders
"""

import logging
import sys
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any
from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceOrderException
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'trading_bot_{datetime.now().strftime("%Y%m%d")}.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class BinanceFuturesBot:
    """
    A trading bot for Binance Futures Testnet with support for multiple order types.
    """
    
    TESTNET_URL = "https://testnet.binancefuture.com"
    
    def __init__(self, api_key: str, api_secret: str, testnet: bool = True):
        """
        Initialize the trading bot.
        
        Args:
            api_key: Binance API key
            api_secret: Binance API secret
            testnet: Whether to use testnet (default: True)
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        
        try:
            self.client = Client(api_key, api_secret, testnet=testnet)
            if testnet:
                self.client.API_URL = self.TESTNET_URL
            
            logger.info(f"Bot initialized - Testnet: {testnet}")
            self._test_connection()
        except Exception as e:
            logger.error(f"Failed to initialize bot: {e}")
            raise
    
    def _test_connection(self) -> bool:
        """Test API connection and log account info."""
        try:
            account = self.client.futures_account()
            logger.info(f"Connection successful - Balance: {account.get('totalWalletBalance')} USDT")
            return True
        except BinanceAPIException as e:
            logger.error(f"API connection failed: {e}")
            return False
    
    def _log_request(self, action: str, params: Dict) -> None:
        """Log API request details."""
        logger.info(f"REQUEST - {action}: {json.dumps(params, indent=2)}")
    
    def _log_response(self, action: str, response: Dict) -> None:
        """Log API response details."""
        logger.info(f"RESPONSE - {action}: {json.dumps(response, indent=2)}")
    
    def _validate_symbol(self, symbol: str) -> bool:
        """Validate if symbol exists on the exchange."""
        try:
            info = self.client.futures_exchange_info()
            symbols = [s['symbol'] for s in info['symbols']]
            return symbol.upper() in symbols
        except Exception as e:
            logger.error(f"Symbol validation failed: {e}")
            return False
    
    def _validate_quantity(self, symbol: str, quantity: float) -> bool:
        """Validate order quantity against symbol filters."""
        try:
            info = self.client.futures_exchange_info()
            for s in info['symbols']:
                if s['symbol'] == symbol.upper():
                    for f in s['filters']:
                        if f['filterType'] == 'LOT_SIZE':
                            min_qty = float(f['minQty'])
                            max_qty = float(f['maxQty'])
                            step_size = float(f['stepSize'])
                            
                            if quantity < min_qty or quantity > max_qty:
                                logger.error(f"Quantity {quantity} outside range [{min_qty}, {max_qty}]")
                                return False
                            
                            # Check step size
                            if step_size > 0:
                                remainder = (quantity - min_qty) % step_size
                                if remainder > 1e-8:
                                    logger.error(f"Quantity {quantity} doesn't match step size {step_size}")
                                    return False
                    return True
            return False
        except Exception as e:
            logger.error(f"Quantity validation failed: {e}")
            return False
    
    def get_account_balance(self) -> Dict:
        """Get account balance information."""
        try:
            account = self.client.futures_account()
            balance_info = {
                'totalWalletBalance': account.get('totalWalletBalance'),
                'availableBalance': account.get('availableBalance'),
                'totalUnrealizedProfit': account.get('totalUnrealizedProfit')
            }
            logger.info(f"Account Balance: {balance_info}")
            return balance_info
        except BinanceAPIException as e:
            logger.error(f"Failed to get balance: {e}")
            return {}
    
    def get_current_price(self, symbol: str) -> Optional[float]:
        """Get current market price for a symbol."""
        try:
            ticker = self.client.futures_symbol_ticker(symbol=symbol.upper())
            price = float(ticker['price'])
            logger.info(f"Current price for {symbol}: {price}")
            return price
        except BinanceAPIException as e:
            logger.error(f"Failed to get price for {symbol}: {e}")
            return None
    
    def place_market_order(self, symbol: str, side: str, quantity: float) -> Optional[Dict]:
        """
        Place a market order.
        
        Args:
            symbol: Trading pair (e.g., 'BTCUSDT')
            side: 'BUY' or 'SELL'
            quantity: Order quantity
            
        Returns:
            Order details or None if failed
        """
        params = {
            'symbol': symbol.upper(),
            'side': side.upper(),
            'type': 'MARKET',
            'quantity': quantity
        }
        
        self._log_request("MARKET ORDER", params)
        
        try:
            # Validate inputs
            if not self._validate_symbol(symbol):
                raise ValueError(f"Invalid symbol: {symbol}")
            
            if side.upper() not in ['BUY', 'SELL']:
                raise ValueError(f"Invalid side: {side}. Must be 'BUY' or 'SELL'")
            
            if not self._validate_quantity(symbol, quantity):
                raise ValueError(f"Invalid quantity: {quantity}")
            
            # Place order
            order = self.client.futures_create_order(
                symbol=params['symbol'],
                side=params['side'],
                type=params['type'],
                quantity=params['quantity']
            )
            
            self._log_response("MARKET ORDER", order)
            
            # Format output
            result = {
                'orderId': order['orderId'],
                'symbol': order['symbol'],
                'side': order['side'],
                'type': order['type'],
                'status': order['status'],
                'quantity': order['origQty'],
                'executedQty': order['executedQty'],
                'price': order.get('avgPrice', 'N/A'),
                'timestamp': datetime.fromtimestamp(order['updateTime'] / 1000).strftime('%Y-%m-%d %H:%M:%S')
            }
            
            logger.info(f"✓ Market order placed successfully: {result['orderId']}")
            return result
            
        except (BinanceAPIException, BinanceOrderException) as e:
            logger.error(f"✗ Market order failed: {e}")
            return None
        except ValueError as e:
            logger.error(f"✗ Validation error: {e}")
            return None
    
    def place_limit_order(self, symbol: str, side: str, quantity: float, price: float, 
                         time_in_force: str = 'GTC') -> Optional[Dict]:
        """
        Place a limit order.
        
        Args:
            symbol: Trading pair (e.g., 'BTCUSDT')
            side: 'BUY' or 'SELL'
            quantity: Order quantity
            price: Limit price
            time_in_force: Time in force (GTC, IOC, FOK)
            
        Returns:
            Order details or None if failed
        """
        params = {
            'symbol': symbol.upper(),
            'side': side.upper(),
            'type': 'LIMIT',
            'quantity': quantity,
            'price': price,
            'timeInForce': time_in_force
        }
        
        self._log_request("LIMIT ORDER", params)
        
        try:
            # Validate inputs
            if not self._validate_symbol(symbol):
                raise ValueError(f"Invalid symbol: {symbol}")
            
            if side.upper() not in ['BUY', 'SELL']:
                raise ValueError(f"Invalid side: {side}. Must be 'BUY' or 'SELL'")
            
            if not self._validate_quantity(symbol, quantity):
                raise ValueError(f"Invalid quantity: {quantity}")
            
            if price <= 0:
                raise ValueError(f"Invalid price: {price}")
            
            # Place order
            order = self.client.futures_create_order(
                symbol=params['symbol'],
                side=params['side'],
                type=params['type'],
                quantity=params['quantity'],
                price=params['price'],
                timeInForce=params['timeInForce']
            )
            
            self._log_response("LIMIT ORDER", order)
            
            # Format output
            result = {
                'orderId': order['orderId'],
                'symbol': order['symbol'],
                'side': order['side'],
                'type': order['type'],
                'status': order['status'],
                'quantity': order['origQty'],
                'price': order['price'],
                'timeInForce': order.get('timeInForce', 'GTC'),
                'timestamp': datetime.fromtimestamp(order['updateTime'] / 1000).strftime('%Y-%m-%d %H:%M:%S')
            }
            
            logger.info(f"✓ Limit order placed successfully: {result['orderId']}")
            return result
            
        except (BinanceAPIException, BinanceOrderException) as e:
            logger.error(f"✗ Limit order failed: {e}")
            return None
        except ValueError as e:
            logger.error(f"✗ Validation error: {e}")
            return None
    
    def place_stop_limit_order(self, symbol: str, side: str, quantity: float, 
                              stop_price: float, limit_price: float,
                              time_in_force: str = 'GTC') -> Optional[Dict]:
        """
        Place a stop-limit order.
        
        Args:
            symbol: Trading pair (e.g., 'BTCUSDT')
            side: 'BUY' or 'SELL'
            quantity: Order quantity
            stop_price: Stop/trigger price
            limit_price: Limit price after trigger
            time_in_force: Time in force (GTC, IOC, FOK)
            
        Returns:
            Order details or None if failed
        """
        params = {
            'symbol': symbol.upper(),
            'side': side.upper(),
            'type': 'STOP',
            'quantity': quantity,
            'stopPrice': stop_price,
            'price': limit_price,
            'timeInForce': time_in_force
        }
        
        self._log_request("STOP-LIMIT ORDER", params)
        
        try:
            # Validate inputs
            if not self._validate_symbol(symbol):
                raise ValueError(f"Invalid symbol: {symbol}")
            
            if side.upper() not in ['BUY', 'SELL']:
                raise ValueError(f"Invalid side: {side}. Must be 'BUY' or 'SELL'")
            
            if not self._validate_quantity(symbol, quantity):
                raise ValueError(f"Invalid quantity: {quantity}")
            
            if stop_price <= 0 or limit_price <= 0:
                raise ValueError(f"Invalid prices - Stop: {stop_price}, Limit: {limit_price}")
            
            # Place order
            order = self.client.futures_create_order(
                symbol=params['symbol'],
                side=params['side'],
                type=params['type'],
                quantity=params['quantity'],
                price=params['price'],
                stopPrice=params['stopPrice'],
                timeInForce=params['timeInForce']
            )
            
            self._log_response("STOP-LIMIT ORDER", order)
            
            # Format output
            result = {
                'orderId': order['orderId'],
                'symbol': order['symbol'],
                'side': order['side'],
                'type': order['type'],
                'status': order['status'],
                'quantity': order['origQty'],
                'stopPrice': order.get('stopPrice', 'N/A'),
                'price': order['price'],
                'timeInForce': order.get('timeInForce', 'GTC'),
                'timestamp': datetime.fromtimestamp(order['updateTime'] / 1000).strftime('%Y-%m-%d %H:%M:%S')
            }
            
            logger.info(f"✓ Stop-limit order placed successfully: {result['orderId']}")
            return result
            
        except (BinanceAPIException, BinanceOrderException) as e:
            logger.error(f"✗ Stop-limit order failed: {e}")
            return None
        except ValueError as e:
            logger.error(f"✗ Validation error: {e}")
            return None
    
    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """Get all open orders or for a specific symbol."""
        try:
            if symbol:
                orders = self.client.futures_get_open_orders(symbol=symbol.upper())
            else:
                orders = self.client.futures_get_open_orders()
            
            logger.info(f"Retrieved {len(orders)} open orders")
            return orders
        except BinanceAPIException as e:
            logger.error(f"Failed to get open orders: {e}")
            return []
    
    def cancel_order(self, symbol: str, order_id: int) -> bool:
        """Cancel a specific order."""
        try:
            result = self.client.futures_cancel_order(
                symbol=symbol.upper(),
                orderId=order_id
            )
            logger.info(f"✓ Order {order_id} cancelled successfully")
            self._log_response("CANCEL ORDER", result)
            return True
        except BinanceAPIException as e:
            logger.error(f"✗ Failed to cancel order {order_id}: {e}")
            return False
    
    def cancel_all_orders(self, symbol: str) -> bool:
        """Cancel all open orders for a symbol."""
        try:
            result = self.client.futures_cancel_all_open_orders(symbol=symbol.upper())
            logger.info(f"✓ All orders for {symbol} cancelled successfully")
            self._log_response("CANCEL ALL ORDERS", result)
            return True
        except BinanceAPIException as e:
            logger.error(f"✗ Failed to cancel all orders for {symbol}: {e}")
            return False
    
    def get_order_status(self, symbol: str, order_id: int) -> Optional[Dict]:
        """Get status of a specific order."""
        try:
            order = self.client.futures_get_order(
                symbol=symbol.upper(),
                orderId=order_id
            )
            logger.info(f"Order {order_id} status: {order['status']}")
            return order
        except BinanceAPIException as e:
            logger.error(f"Failed to get order status: {e}")
            return None


def print_banner():
    """Print application banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║         Binance Futures Testnet Trading Bot              ║
    ║                    Version 1.0                            ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_menu():
    """Print main menu."""
    menu = """
    ┌─────────────────── MAIN MENU ───────────────────┐
    │  1. Place Market Order                          │
    │  2. Place Limit Order                           │
    │  3. Place Stop-Limit Order                      │
    │  4. View Account Balance                        │
    │  5. Get Current Price                           │
    │  6. View Open Orders                            │
    │  7. Cancel Order                                │
    │  8. Cancel All Orders (Symbol)                  │
    │  9. Check Order Status                          │
    │  0. Exit                                        │
    └─────────────────────────────────────────────────┘
    """
    print(menu)


def get_user_input(prompt: str, input_type: type = str, validation_func=None):
    """Get and validate user input."""
    while True:
        try:
            user_input = input(prompt).strip()
            if user_input.lower() == 'exit':
                return None
            
            value = input_type(user_input)
            
            if validation_func and not validation_func(value):
                print("Invalid input. Please try again.")
                continue
            
            return value
        except ValueError:
            print(f"Invalid input type. Expected {input_type.__name__}.")
        except KeyboardInterrupt:
            print("\nOperation cancelled.")
            return None


def main():
    """Main CLI application."""
    print_banner()
    
    print("Welcome! Please enter your API credentials.")
    print("(Type 'exit' at any prompt to quit)\n")
    
    # Get API credentials
    api_key = input("API Key: ").strip()
    if not api_key:
        print("API key is required!")
        return
    
    api_secret = input("API Secret: ").strip()
    if not api_secret:
        print("API secret is required!")
        return
    
    # Initialize bot
    try:
        bot = BinanceFuturesBot(api_key, api_secret, testnet=True)
        print("\n✓ Bot initialized successfully!\n")
    except Exception as e:
        print(f"\n✗ Failed to initialize bot: {e}")
        return
    
    # Main loop
    while True:
        print_menu()
        choice = input("Select an option (0-9): ").strip()
        print()
        
        try:
            if choice == '0':
                print("Goodbye! 👋")
                break
            
            elif choice == '1':  # Market Order
                print("=== PLACE MARKET ORDER ===")
                symbol = get_user_input("Symbol (e.g., BTCUSDT): ", str)
                if symbol is None: continue
                
                side = get_user_input("Side (BUY/SELL): ", str, 
                                     lambda x: x.upper() in ['BUY', 'SELL'])
                if side is None: continue
                
                quantity = get_user_input("Quantity: ", float, lambda x: x > 0)
                if quantity is None: continue
                
                result = bot.place_market_order(symbol, side, quantity)
                if result:
                    print("\n✓ ORDER PLACED SUCCESSFULLY!")
                    print(f"Order ID: {result['orderId']}")
                    print(f"Status: {result['status']}")
                    print(f"Executed: {result['executedQty']} @ {result['price']}")
                else:
                    print("\n✗ Order failed. Check logs for details.")
            
            elif choice == '2':  # Limit Order
                print("=== PLACE LIMIT ORDER ===")
                symbol = get_user_input("Symbol (e.g., BTCUSDT): ", str)
                if symbol is None: continue
                
                side = get_user_input("Side (BUY/SELL): ", str,
                                     lambda x: x.upper() in ['BUY', 'SELL'])
                if side is None: continue
                
                quantity = get_user_input("Quantity: ", float, lambda x: x > 0)
                if quantity is None: continue
                
                price = get_user_input("Price: ", float, lambda x: x > 0)
                if price is None: continue
                
                result = bot.place_limit_order(symbol, side, quantity, price)
                if result:
                    print("\n✓ ORDER PLACED SUCCESSFULLY!")
                    print(f"Order ID: {result['orderId']}")
                    print(f"Status: {result['status']}")
                    print(f"Price: {result['price']}")
                else:
                    print("\n✗ Order failed. Check logs for details.")
            
            elif choice == '3':  # Stop-Limit Order
                print("=== PLACE STOP-LIMIT ORDER ===")
                symbol = get_user_input("Symbol (e.g., BTCUSDT): ", str)
                if symbol is None: continue
                
                side = get_user_input("Side (BUY/SELL): ", str,
                                     lambda x: x.upper() in ['BUY', 'SELL'])
                if side is None: continue
                
                quantity = get_user_input("Quantity: ", float, lambda x: x > 0)
                if quantity is None: continue
                
                stop_price = get_user_input("Stop Price: ", float, lambda x: x > 0)
                if stop_price is None: continue
                
                limit_price = get_user_input("Limit Price: ", float, lambda x: x > 0)
                if limit_price is None: continue
                
                result = bot.place_stop_limit_order(symbol, side, quantity, 
                                                   stop_price, limit_price)
                if result:
                    print("\n✓ ORDER PLACED SUCCESSFULLY!")
                    print(f"Order ID: {result['orderId']}")
                    print(f"Status: {result['status']}")
                    print(f"Stop: {result['stopPrice']}, Limit: {result['price']}")
                else:
                    print("\n✗ Order failed. Check logs for details.")
            
            elif choice == '4':  # Account Balance
                print("=== ACCOUNT BALANCE ===")
                balance = bot.get_account_balance()
                if balance:
                    print(f"Total Balance: {balance.get('totalWalletBalance')} USDT")
                    print(f"Available: {balance.get('availableBalance')} USDT")
                    print(f"Unrealized P&L: {balance.get('totalUnrealizedProfit')} USDT")
            
            elif choice == '5':  # Current Price
                symbol = get_user_input("Symbol (e.g., BTCUSDT): ", str)
                if symbol is None: continue
                
                price = bot.get_current_price(symbol)
                if price:
                    print(f"\n{symbol} current price: ${price:,.2f}")
            
            elif choice == '6':  # Open Orders
                symbol = input("Symbol (press Enter for all): ").strip() or None
                orders = bot.get_open_orders(symbol)
                
                if orders:
                    print(f"\n=== OPEN ORDERS ({len(orders)}) ===")
                    for order in orders:
                        print(f"\nOrder ID: {order['orderId']}")
                        print(f"Symbol: {order['symbol']}")
                        print(f"Side: {order['side']} | Type: {order['type']}")
                        print(f"Quantity: {order['origQty']} | Price: {order.get('price', 'N/A')}")
                        print(f"Status: {order['status']}")
                else:
                    print("\nNo open orders found.")
            
            elif choice == '7':  # Cancel Order
                symbol = get_user_input("Symbol: ", str)
                if symbol is None: continue
                
                order_id = get_user_input("Order ID: ", int)
                if order_id is None: continue
                
                if bot.cancel_order(symbol, order_id):
                    print("\n✓ Order cancelled successfully!")
                else:
                    print("\n✗ Failed to cancel order.")
            
            elif choice == '8':  # Cancel All Orders
                symbol = get_user_input("Symbol: ", str)
                if symbol is None: continue
                
                confirm = input(f"Cancel ALL orders for {symbol}? (yes/no): ")
                if confirm.lower() == 'yes':
                    if bot.cancel_all_orders(symbol):
                        print("\n✓ All orders cancelled successfully!")
                    else:
                        print("\n✗ Failed to cancel orders.")
            
            elif choice == '9':  # Order Status
                symbol = get_user_input("Symbol: ", str)
                if symbol is None: continue
                
                order_id = get_user_input("Order ID: ", int)
                if order_id is None: continue
                
                order = bot.get_order_status(symbol, order_id)
                if order:
                    print(f"\n=== ORDER STATUS ===")
                    print(f"Order ID: {order['orderId']}")
                    print(f"Symbol: {order['symbol']}")
                    print(f"Status: {order['status']}")
                    print(f"Side: {order['side']} | Type: {order['type']}")
                    print(f"Quantity: {order['origQty']} (Executed: {order['executedQty']})")
                    print(f"Price: {order.get('price', 'N/A')}")
            
            else:
                print("Invalid option. Please select 0-9.")
        
        except KeyboardInterrupt:
            print("\n\nOperation cancelled. Returning to menu...")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            print(f"\n✗ An error occurred: {e}")
        
        print("\n" + "="*60 + "\n")


if __name__ == "__main__":
    main()