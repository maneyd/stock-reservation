from flask import request, jsonify
from app import app, get_db_connection, cleanup_expired_reservations
from config import RESERVATION_EXPIRY_MINUTES
import random
import string
from datetime import datetime, timedelta

@app.route('/api/products', methods=['POST'])
def add_product():
    cleanup_expired_reservations()
    
    data = request.get_json()
    try:
        if not data or not data.get('name') or not data.get('name').strip():
            raise ValueError("Missing or empty name")
        
        total_stock = int(data.get('total_stock', 0))
        if total_stock < 0:
            raise ValueError("Invalid stock value")
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid input data'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO products (name, total_stock, available_stock) VALUES (%s, %s, %s)",
            (data['name'].strip(), total_stock, total_stock) # initially available stock == total stock
        )
        product_id = cursor.lastrowid
        conn.commit()
        return jsonify({
            'product_id': product_id,
            'name': data['name'].strip(),
            'total_stock': total_stock,
            'available_stock': total_stock
        }), 201
    except Exception:
        conn.rollback()
        return jsonify({'error': 'Database error'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/products/<int:product_id>', methods=['PUT'])
def update_product_stock(product_id):
    cleanup_expired_reservations()
    
    data = request.get_json()
    try:
        if not data:
            raise ValueError("Missing data")
        
        new_total = int(data.get('total_stock'))
        if new_total < 0:
            raise ValueError("Invalid stock value")
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid input data'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT total_stock, available_stock, version FROM products WHERE id = %s",
            (product_id,)
        )
        result = cursor.fetchone()
        if not result:
            return jsonify({'error': 'Product not found'}), 404
        
        old_total, old_available, version = result
        new_available = old_available + (new_total - old_total)
        
        if new_available < 0:
            return jsonify({'error': 'Cannot reduce below reserved amount'}), 400
        
        cursor.execute(
            "UPDATE products SET total_stock = %s, available_stock = %s, version = version + 1 WHERE id = %s AND version = %s",
            (new_total, new_available, product_id, version)
        )
        
        if cursor.rowcount == 0:
            return jsonify({'error': 'Product modified by another request'}), 409
        
        conn.commit()
        return jsonify({
            'product_id': product_id,
            'total_stock': new_total,
            'available_stock': new_available
        })
    except Exception:
        conn.rollback()
        return jsonify({'error': 'Database error'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/products/<int:product_id>/reserve', methods=['POST'])
def reserve_stock(product_id):
    cleanup_expired_reservations()
    
    data = request.get_json()
    try:
        if not data:
            raise ValueError("Missing data")
        
        quantity = int(data.get('quantity'))
        if quantity <= 0:
            raise ValueError("Invalid quantity")
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid input data'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        conn.start_transaction()
        
        cursor.execute("SELECT id FROM products WHERE id = %s", (product_id,))
        if not cursor.fetchone():
            return jsonify({'error': 'Product not found'}), 404
        
        cursor.execute(
            "SELECT available_stock, version FROM products WHERE id = %s",
            (product_id,)
        )
        result = cursor.fetchone()
        available_stock, version = result
        
        if available_stock < quantity:
            return jsonify({'error': 'Insufficient stock'}), 409
        
        order_id = f"ORD-{''.join(random.choices(string.ascii_uppercase + string.digits, k=6))}"
        expires_at = datetime.now() + timedelta(minutes=RESERVATION_EXPIRY_MINUTES)
        
        cursor.execute(
            "INSERT INTO reservations (product_id, order_id, quantity, expires_at) VALUES (%s, %s, %s, %s)",
            (product_id, order_id, quantity, expires_at)
        )
        
        cursor.execute(
            "UPDATE products SET available_stock = %s, version = version + 1 WHERE id = %s AND version = %s",
            (available_stock - quantity, product_id, version)
        )
        
        if cursor.rowcount == 0:
            return jsonify({'error': 'Stock modified by another request'}), 409
        
        conn.commit()
        return jsonify({
            'order_id': order_id,
            'quantity': quantity,
            'expires_at': expires_at.strftime('%Y-%m-%dT%H:%M:%S')
        }), 201
    except Exception:
        conn.rollback()
        return jsonify({'error': 'Database error'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/orders/confirm', methods=['POST'])
def confirm_order():
    cleanup_expired_reservations()
    
    try:
        data = request.get_json()
        if not data or not data.get('order_id'):
            raise ValueError("Missing order_id")
        order_id = data.get('order_id')
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid input data'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        conn.start_transaction()
        
        cursor.execute(
            "SELECT id, product_id, quantity, status, expires_at FROM reservations WHERE order_id = %s",
            (order_id,)
        )
        result = cursor.fetchone()
        if not result:
            return jsonify({'error': 'Reservation not found'}), 404
        
        reservation_id, product_id, quantity, status, expires_at = result
        
        if status != 'active':
            if status == 'confirmed':
                return jsonify({'error': 'Reservation already confirmed'}), 409
            else:
                return jsonify({'error': 'Reservation has expired'}), 409
        
        cursor.execute(
            "INSERT INTO orders (order_id, product_id, quantity) VALUES (%s, %s, %s)",
            (order_id, product_id, quantity)
        )
        
        cursor.execute(
            "UPDATE reservations SET status = 'confirmed' WHERE id = %s",
            (reservation_id,)
        )
        
        cursor.execute(
            "UPDATE products SET total_stock = total_stock - %s WHERE id = %s",
            (quantity, product_id)
        )
        
        conn.commit()
        return jsonify({
            'order_id': order_id,
            'status': 'confirmed'
        })
    except Exception:
        conn.rollback()
        return jsonify({'error': 'Database error'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/products/<int:product_id>/stock', methods=['GET'])
def get_available_stock(product_id):
    cleanup_expired_reservations()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT name, total_stock, available_stock FROM products WHERE id = %s",
            (product_id,)
        )
        result = cursor.fetchone()
        if not result:
            return jsonify({'error': 'Product not found'}), 404
        
        name, total_stock, available_stock = result
        return jsonify({
            'product_id': product_id,
            'name': name,
            'total_stock': total_stock,
            'available_stock': available_stock
        })
    except Exception:
        return jsonify({'error': 'Database error'}), 500
    finally:
        cursor.close()
        conn.close()
