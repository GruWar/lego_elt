prices = [None, 10, 20]

prices = [p for p in prices if p is not None]
max_price = max(prices) if prices else None

print(max_price)