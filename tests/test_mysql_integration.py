
import uuid

import pytest

from database.mysql import get_connection


@pytest.fixture
def mysql_connection():
    """Use the same MySQL connection configured by the application."""
    connection = get_connection()

    try:
        yield connection
    finally:
        connection.close()


def test_mysql_connection(mysql_connection):
    cursor = mysql_connection.cursor()

    try:
        cursor.execute("SELECT 1")
        assert cursor.fetchone() == (1,)
    finally:
        cursor.close()


def test_mysql_temporary_table_crud(mysql_connection):
    table_name = f"pytest_{uuid.uuid4().hex[:12]}"
    cursor = mysql_connection.cursor()

    try:
        cursor.execute(
            f"""
            CREATE TEMPORARY TABLE `{table_name}` (
                id INT AUTO_INCREMENT PRIMARY KEY,
                message VARCHAR(255) NOT NULL
            )
            """
        )

        cursor.execute(
            f"INSERT INTO `{table_name}` (message) VALUES (%s)",
            ("integration test",),
        )
        inserted_id = cursor.lastrowid

        cursor.execute(
            f"SELECT message FROM `{table_name}` WHERE id = %s",
            (inserted_id,),
        )
        assert cursor.fetchone() == ("integration test",)

        cursor.execute(
            f"DELETE FROM `{table_name}` WHERE id = %s",
            (inserted_id,),
        )
        assert cursor.rowcount == 1

    finally:
        cursor.close()
