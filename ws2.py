import requests
from bs4 import BeautifulSoup
import sqlite3

BASE_URL = "https://books.toscrape.com/"
DB_NAME = "books.db"


def scrape_books():
    url = BASE_URL
    response = requests.get(url)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    books_data = []

    books = soup.select("article.product_pod")
    for book in books:
        title = book.h3.a["title"]
        price = book.select_one(".price_color").get_text(strip=True)
        availability = book.select_one(".availability").get_text(strip=True)
        link = BASE_URL + book.h3.a["href"]

        books_data.append({
            "title": title,
            "price": price,
            "availability": availability,
            "link": link
        })

    return books_data


def init_db():
    """Create the SQLite database and table if not exists."""
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            price TEXT NOT NULL,
            availability TEXT NOT NULL,
            link TEXT NOT NULL UNIQUE
        )
    """)

    conn.commit()
    conn.close()


def save_books_to_db(books):
    """Insert scraped books into the DB (ignores duplicates by link)."""
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    for book in books:
        try:
            cur.execute("""
                INSERT OR IGNORE INTO books (title, price, availability, link)
                VALUES (?, ?, ?, ?)
            """, (book["title"], book["price"], book["availability"], book["link"]))
        except Exception as e:
            print(f"Error inserting book: {book['title']}")
            print(e)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    # 1. Setup DB
    init_db()

    # 2. Scrape data
    books = scrape_books()
    print(f"Scraped {len(books)} books from homepage.")

    # 3. Store in DB
    save_books_to_db(books)
    print("Data stored in books.db ✅")
