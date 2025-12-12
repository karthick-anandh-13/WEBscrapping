import requests
from bs4 import BeautifulSoup
import pandas as pd
import sqlite3 
url="https://books.toscrape.com/"
response=requests.get(url)
print(url)
print(response)
soup=BeautifulSoup(response.text,"html.parser")
books=soup.select("article.product_pod")
data=[]
for book in books:
    #Name using css selector
    name = book.select_one("h3 a")["title"]
    print(name)
    price=book.select_one(".product_price .price_color").text
    rating_class=book.select_one("p.star-rating")["class"][1]
    print(price)
    print(rating_class)
    data.append({
        "Name":name,
        "Price":price,
        "Rating":rating_class
    })
df=pd.DataFrame(data)
df.to_csv("books_output.csv",index=False,encoding="utf-8")

conn = sqlite3.connect('books_pd.db')
df.to_sql('books', conn, if_exists='replace', index=False)
conn.close()

print("saved to books_output.csv and books_output.xlsx, and books.db")