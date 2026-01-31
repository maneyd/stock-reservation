# Stock Reservation System

A Flask REST API for managing product inventory with temporary stock reservations.

## Setup Instructions

### 1. Install MySQL
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install mysql-server

# macOS
brew install mysql

# Windows: Download from https://dev.mysql.com/downloads/mysql/
```

### 2. Start MySQL Service
```bash
# Ubuntu/Debian
sudo systemctl start mysql

# macOS
brew services start mysql

# Windows: Start MySQL service from Services panel
```

### 3. Create Database
```bash
# Login to MySQL
mysql -u root -p

# Run the schema file
mysql -u root -p < schema.sql
```

### 4. Configure Database Connection
Update `config.py` with your MySQL credentials:
```python
MYSQL_HOST = 'localhost'
MYSQL_PORT = 3306
MYSQL_USER = 'root'
MYSQL_PASSWORD = 'your_password'
MYSQL_DATABASE = 'stock_reservation'
```

### 5. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 6. Run the Application
```bash
python app.py
```

API will be available at: `http://localhost:5000`

## Approach

Two-phase commit pattern with key design features:
1. **Reserve** stock temporarily (10 minutes)
2. **Confirm** reservation to create order

- **Optimistic Locking**: Version numbers handle concurrent updates
- **Automatic Cleanup**: Expired reservations release stock automatically
- **Transaction Safety**: Database transactions ensure consistency

## Database Schema

### Products Table
```sql
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    total_stock INT NOT NULL DEFAULT 0,
    available_stock INT NOT NULL DEFAULT 0,
    version INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_total_stock CHECK (total_stock >= 0),
    CONSTRAINT chk_available_stock CHECK (available_stock >= 0)
);
```

### Reservations Table
```sql
CREATE TABLE reservations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    quantity INT NOT NULL,
    status ENUM('active', 'expired', 'confirmed') DEFAULT 'active',
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT chk_quantity CHECK (quantity > 0)
);
```

### Orders Table
```sql
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT chk_order_quantity CHECK (quantity > 0)
);
```

## Assumptions

- Reservations expire after 10 minutes
- Automatic cleanup of expired reservations on each API call
- Optimistic locking prevents race conditions
- Order IDs format: ORD-XXXXXX (6 random alphanumeric characters)
- Stock updates adjust available stock proportionally

## APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/products` | Add new product |
| PUT | `/api/products/{id}` | Update product stock |
| POST | `/api/products/{id}/reserve` | Reserve stock |
| POST | `/api/orders/confirm` | Confirm reservation |
| GET | `/api/products/{id}/stock` | Get stock info |

## Sample API Requests

### For (cURL)

#### 1. Add Product
```bash
curl -X POST http://localhost:5000/api/products \
  -H "Content-Type: application/json" \
  -d '{"name": "Gaming Laptop", "total_stock": 50}'
```

#### 2. Update Stock
```bash
curl -X PUT http://localhost:5000/api/products/1 \
  -H "Content-Type: application/json" \
  -d '{"total_stock": 75}'
```

#### 3. Reserve Stock
```bash
curl -X POST http://localhost:5000/api/products/1/reserve \
  -H "Content-Type: application/json" \
  -d '{"quantity": 3}'
```
*Note: Copy the order_id from response for next step*

#### 4. Confirm Order
```bash
curl -X POST http://localhost:5000/api/orders/confirm \
  -H "Content-Type: application/json" \
  -d '{"order_id": "ORD-ABC123"}'
```
*Replace ORD-ABC123 with actual order_id from step 3*

#### 5. Check Stock
```bash
curl -X GET http://localhost:5000/api/products/1/stock
```

### For Postman

#### 1. Add Product
- Method: POST
- URL: `http://localhost:5000/api/products`
- Headers: `Content-Type: application/json`
- Body (raw JSON):
```json
{
    "name": "Wireless Mouse",
    "total_stock": 100
}
```

#### 2. Update Stock
- Method: PUT
- URL: `http://localhost:5000/api/products/1`
- Headers: `Content-Type: application/json`
- Body (raw JSON):
```json
{
    "total_stock": 150
}
```

#### 3. Reserve Stock
- Method: POST
- URL: `http://localhost:5000/api/products/1/reserve`
- Headers: `Content-Type: application/json`
- Body (raw JSON):
```json
{
    "quantity": 5
}
```

#### 4. Confirm Order
- Method: POST
- URL: `http://localhost:5000/api/orders/confirm`
- Headers: `Content-Type: application/json`
- Body (raw JSON):
```json
{
    "order_id": "ORD-ABC123"
}
```
*Replace ORD-ABC123 with order_id from step 3 response*

#### 5. Check Stock
- Method: GET
- URL: `http://localhost:5000/api/products/1/stock`