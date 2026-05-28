import mysql.connector
from mysql.connector import Error
import time
from datetime import datetime

class DatabaseManager:
    """
    Manages the connection to the XAMPP MySQL database.
    Creates the database and tables if they do not exist.
    """
    def __init__(self, host="127.0.0.1", user="root", password="", database="traffic_intelligence"):
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.connection = None
        self.connect()
        self.setup_database()

    def connect(self):
        try:
            # Connect without specifying database first to ensure it exists
            self.connection = mysql.connector.connect(
                host=self.host,
                user=self.user,
                password=self.password
            )
            if self.connection.is_connected():
                print("Successfully connected to MySQL Server")
        except Error as e:
            print(f"Error while connecting to MySQL: {e}")

    def setup_database(self):
        if not self.connection or not self.connection.is_connected():
            return
            
        try:
            cursor = self.connection.cursor()
            
            # Create Database
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self.database}")
            cursor.execute(f"USE {self.database}")
            
            # Create Violations Table
            create_table_query = """
            CREATE TABLE IF NOT EXISTS violations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                timestamp DATETIME NOT NULL,
                tracker_id INT NOT NULL,
                violation_type VARCHAR(255) NOT NULL,
                image_path VARCHAR(500) NOT NULL,
                anpr_text VARCHAR(255) DEFAULT 'PENDING'
            )
            """
            cursor.execute(create_table_query)
            self.connection.commit()
            print(f"Database '{self.database}' and 'violations' table are ready.")
            
        except Error as e:
            print(f"Error while setting up database: {e}")
        finally:
            if cursor:
                cursor.close()

    def log_violation(self, tracker_id, violation_type, image_path, anpr_text="PENDING"):
        """
        Inserts a new violation record into the database.
        """
        if not self.connection or not self.connection.is_connected():
            print("Cannot log violation: No database connection.")
            return False

        try:
            cursor = self.connection.cursor()
            # Ensure we are using the right DB
            cursor.execute(f"USE {self.database}")
            
            insert_query = """
            INSERT INTO violations (timestamp, tracker_id, violation_type, image_path, anpr_text)
            VALUES (%s, %s, %s, %s, %s)
            """
            
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            record = (current_time, tracker_id, violation_type, image_path, anpr_text)
            
            cursor.execute(insert_query, record)
            self.connection.commit()
            print(f"[{current_time}] Logged Violation DB: Tracker {tracker_id} | {violation_type}")
            return True
            
        except Error as e:
            print(f"Failed to insert record into MySQL table: {e}")
            return False
        finally:
            if cursor:
                cursor.close()

    def close_connection(self):
        if self.connection and self.connection.is_connected():
            self.connection.close()
            print("MySQL connection is closed")
