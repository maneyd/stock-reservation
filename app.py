from flask import Flask, render_template
import mysql.connector
from config import *

app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE
    )

def cleanup_expired_reservations():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE reservations r 
            JOIN products p ON r.product_id = p.id 
            SET r.status = 'expired', 
                p.available_stock = p.available_stock + r.quantity
            WHERE r.expires_at < NOW() AND r.status = 'active'
        """)
        conn.commit()
    except Exception as e:
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

@app.route('/')
def index():
    return render_template('index.html')

from routes import *

if __name__ == '__main__':
    app.run(debug=True)