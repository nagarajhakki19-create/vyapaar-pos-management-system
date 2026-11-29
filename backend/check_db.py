import sqlite3, os
db_path = 'vyapaarvoice.db'
if not os.path.exists(db_path):
    print('DB NOT FOUND')
else:
    print(f'DB size: {os.path.getsize(db_path)} bytes')
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cur.fetchall()]
    print('Tables:', tables)
    for t in tables:
        cur.execute(f'SELECT COUNT(*) FROM {t}')
        print(f'  {t}: {cur.fetchone()[0]} rows')
    # Show sample products
    if 'products' in tables:
        cur.execute('SELECT id, name, sku, category, price, quantity FROM products LIMIT 10')
        rows = cur.fetchall()
        print('\nSample products:')
        for r in rows:
            print(f'  id={r[0]} name={r[1]} sku={r[2]} cat={r[3]} price={r[4]} qty={r[5]}')
    conn.close()
