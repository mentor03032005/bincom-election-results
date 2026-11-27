
import mysql.connector

try:
    connection = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="bincom_test"
    )

    if connection.is_connected():
        print("SUCCESS! Python is connected to the database.")

    connection.close()

except mysql.connector.Error as error:
    print("DATABASE CONNECTION FAILED:")
    print(error)
