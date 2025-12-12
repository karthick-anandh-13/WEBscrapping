# amazon_scrape_with_plots.py
# Run with:
# C:/Users/ADMIN/AppData/Local/Programs/Python/Python311/python.exe amazon_scrape_with_plots.py

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

import csv
import time
import random
import sys
import os
import re
import math

# --- new plotting libs ---
import pandas as pd
import matplotlib.pyplot as plt

# ---------- CONFIG ----------
SEARCH_QUERY = "laptop"
MAX_PAGES = 3                                 # scrape first 3 pages
OUTPUT_CSV = r"e:\WEBscrapping\amazon_results.csv"
PLOT_DIR = r"e:\WEBscrapping\plots"
# ----------------------------

def make_driver():
    options = Options()
    # options.add_argument("--headless=new")  # uncomment to run headless (plots will still save)
    options.add_argument("--start-maximized")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )

    try:
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        })
    except Exception:
        pass

    return driver

def accept_cookies_if_present(driver):
    try:
        WebDriverWait(driver, 3).until(
            EC.element_to_be_clickable((By.ID, "sp-cc-accept"))
        ).click()
        time.sleep(1)
    except Exception:
        pass

def is_captcha_page(driver):
    try:
        if "captcha" in driver.page_source.lower():
            return True
        elems = driver.find_elements(By.XPATH, "//form[contains(@action,'/errors/validateCaptcha')]")
        return len(elems) > 0
    except Exception:
        return False

def clean_price(price_raw):
    if not price_raw:
        return None
    p = price_raw.replace("\xa0", " ").strip()
    # look for ₹ and following numbers
    m = re.search(r"₹\s*([\d,\.]+)", p)
    if m:
        num = m.group(1)
    else:
        # fallback to first numeric group
        m2 = re.search(r"([\d,]+(?:\.\d+)?)", p)
        num = m2.group(1) if m2 else None
    if not num:
        return None
    # normalize commas and convert to float
    try:
        cleaned = float(num.replace(",", ""))
        return cleaned
    except Exception:
        return None

import math
import re

def parse_reviews_to_int(rev_raw):
    """Convert strings like '1K+ bought in past month', '50+ bought in past month', '1,2K' etc -> integer approx.
    Robust to None, NaN, numeric values."""
    if rev_raw is None:
        return None
    # handle pandas NaN (float)
    if isinstance(rev_raw, float) and math.isnan(rev_raw):
        return None
    s = str(rev_raw).strip()
    if s == "":
        return None

    # common patterns: "1K+", "50+ bought in past month", "1,200"
    m = re.search(r"([\d\.,]+)\s*([KMk]?)", s)
    if not m:
        m2 = re.search(r"([\d,]+)", s)
        if not m2:
            return None
        try:
            return int(m2.group(1).replace(",", ""))
        except:
            return None

    num_part = m.group(1).replace(",", "")
    suffix = m.group(2).upper()
    try:
        base = float(num_part)
    except:
        return None
    if suffix == "K":
        return int(base * 1000)
    if suffix == "M":
        return int(base * 1_000_000)
    return int(base)

def parse_rating_to_float(rating_raw):
    """Parse rating strings like '4.3 out of 5 stars' -> float 4.3.
    Safe for None / NaN / numeric input."""
    if rating_raw is None:
        return None
    if isinstance(rating_raw, float):
        if math.isnan(rating_raw):
            return None
        # if it's already a number, just return it
        return float(rating_raw)
    s = str(rating_raw).strip()
    if s == "":
        return None
    m = re.search(r"([\d\.]+)\s*out of", s, flags=re.IGNORECASE)
    if m:
        try:
            return float(m.group(1))
        except:
            return None
    # fallback: first numeric token
    m2 = re.search(r"([\d\.]+)", s)
    if m2:
        try:
            return float(m2.group(1))
        except:
            return None
    return None

# --- existing extraction helpers (title, parse_results_on_page) ---
def extract_title_from_item(item):
    try:
        el = item.find_element(By.CSS_SELECTOR, "h2 a span")
        txt = el.text.strip()
        if txt:
            return txt
    except Exception:
        pass

    try:
        el = item.find_element(By.CSS_SELECTOR, "h2 a")
        txt = el.get_attribute("aria-label") or el.text or ""
        if txt.strip():
            return txt.strip()
    except Exception:
        pass

    try:
        img = item.find_element(By.CSS_SELECTOR, "img.s-image")
        alt = img.get_attribute("alt")
        if alt and alt.strip():
            return alt.strip()
    except Exception:
        pass

    try:
        asin = item.get_attribute("data-asin")
        if asin and asin.strip():
            return f"ASIN:{asin}"
    except Exception:
        pass

    try:
        text_blob = item.text.strip()
        if text_blob:
            return text_blob.split("\n")[0][:200].strip()
    except Exception:
        pass

    return ""

def parse_results_on_page(driver):
    results = []
    product_selector = 'div.s-main-slot div[data-component-type="s-search-result"]'
    WebDriverWait(driver, 15).until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, product_selector)))
    items = driver.find_elements(By.CSS_SELECTOR, product_selector)

    for item in items:
        title = extract_title_from_item(item)

        href = ""
        try:
            link_el = item.find_element(By.CSS_SELECTOR, "h2 a")
            href = link_el.get_attribute("href") or ""
        except Exception:
            pass

        price = None
        try:
            price_el = item.find_element(By.CSS_SELECTOR, "span.a-price > span.a-offscreen")
            price = clean_price(price_el.get_attribute("innerText") or price_el.text)
        except Exception:
            try:
                whole = item.find_element(By.CSS_SELECTOR, "span.a-price-whole").text
                frac = item.find_element(By.CSS_SELECTOR, "span.a-price-fraction").text
                price = clean_price(f"₹{whole}{frac}")
            except Exception:
                price = None

        rating = ""
        reviews = ""
        try:
            rating = item.find_element(By.CSS_SELECTOR, "span.a-icon-alt").text
        except Exception:
            rating = ""
        try:
            # prefer review count inside the item row
            reviews = item.find_element(By.CSS_SELECTOR, "div.a-row span.a-size-base").text
        except Exception:
            try:
                reviews = item.find_element(By.CSS_SELECTOR, "span.a-size-base").text
            except Exception:
                reviews = ""

        results.append({
            "title": title,
            "price": price,
            "rating": rating,
            "reviews": reviews,
            "link": href
        })
    return results

def save_csv(rows, path):
    fieldnames = ["title", "price", "rating", "reviews", "link"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_header = not os.path.exists(path)
    try:
        with open(path, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if write_header:
                writer.writeheader()
            writer.writerows(rows)
    except PermissionError as e:
        print(f"PermissionError writing to {path}: {e}", file=sys.stderr)
        raise

def generate_plots_from_csv(path, plot_dir):
    os.makedirs(plot_dir, exist_ok=True)
    df = pd.read_csv(path)

    # Normalize columns
    # price numeric (float)
    df["price_num"] = df["price"].apply(lambda x: float(x) if (not pd.isna(x) and x != "") else None)
    # some price values might be strings like "₹94990" or numbers already - ensure numeric
    def normalize_price_cell(cell):
        if pd.isna(cell):
            return None
        if isinstance(cell, (int, float)):
            return float(cell)
        if isinstance(cell, str):
            # if it contains rupee symbol and commas, remove
            cleaned = re.sub(r"[^\d\.]", "", cell)
            if cleaned == "":
                return None
            try:
                return float(cleaned)
            except:
                return None
        return None
    df["price_num"] = df["price"].apply(lambda p: normalize_price_cell(p))

    # reviews numeric
    df["reviews_num"] = df["reviews"].apply(parse_reviews_to_int)

    # rating numeric
    df["rating_num"] = df["rating"].apply(parse_rating_to_float)

    # Drop rows with no price for numeric plots if needed
    df_price = df[df["price_num"].notna()].copy()
    if df_price.empty:
        print("No numeric prices found — skipping numeric plots.")
    else:
        # HISTOGRAM of prices
        plt.figure()
        plt.hist(df_price["price_num"].values, bins=20)
        plt.title("Price Distribution (Histogram)")
        plt.xlabel("Price (INR)")
        plt.ylabel("Count")
        hist_path = os.path.join(plot_dir, "price_histogram.png")
        plt.tight_layout()
        plt.savefig(hist_path)
        try:
            plt.show()
        except Exception:
            pass
        plt.close()

        # LINE PLOT: price across scraped items (index order)
        plt.figure()
        plt.plot(df_price["price_num"].reset_index(drop=True).values)
        plt.title("Price vs Item Index (Line Plot)")
        plt.xlabel("Item index (per scraped order)")
        plt.ylabel("Price (INR)")
        line_path = os.path.join(plot_dir, "price_lineplot.png")
        plt.tight_layout()
        plt.savefig(line_path)
        try:
            plt.show()
        except Exception:
            pass
        plt.close()

        # BOX PLOT of prices
        plt.figure()
        plt.boxplot(df_price["price_num"].values, vert=True)
        plt.title("Price Box Plot")
        plt.ylabel("Price (INR)")
        box_path = os.path.join(plot_dir, "price_boxplot.png")
        plt.tight_layout()
        plt.savefig(box_path)
        try:
            plt.show()
        except Exception:
            pass
        plt.close()

        # SCATTER: price vs reviews (only where reviews present)
        df_scatter = df_price[df_price["reviews_num"].notna()].copy()
        if not df_scatter.empty:
            plt.figure()
            plt.scatter(df_scatter["reviews_num"].values, df_scatter["price_num"].values)
            plt.title("Price vs Reviews (Scatter)")
            plt.xlabel("Reviews (approx count)")
            plt.ylabel("Price (INR)")
            scatter_path = os.path.join(plot_dir, "price_vs_reviews_scatter.png")
            plt.tight_layout()
            plt.savefig(scatter_path)
            try:
                plt.show()
            except Exception:
                pass
            plt.close()
        else:
            print("No review counts parsed — skipping scatter.")

        # BAR CHART: top 10 brands by count (brand = first token of title)
        df_titles = df.copy()
        def extract_brand(t):
            if pd.isna(t) or str(t).strip() == "":
                return "UNKNOWN"
            # often brand is the first word; this is heuristic
            return str(t).strip().split()[0].upper()
        df_titles["brand"] = df_titles["title"].apply(extract_brand)
        brand_counts = df_titles["brand"].value_counts().nlargest(10)
        if not brand_counts.empty:
            plt.figure(figsize=(8,4))
            plt.bar(brand_counts.index.astype(str), brand_counts.values)
            plt.title("Top 10 Brands (by scraped item count)")
            plt.xlabel("Brand")
            plt.ylabel("Count")
            plt.xticks(rotation=45, ha="right")
            bar_path = os.path.join(plot_dir, "top_brands_bar.png")
            plt.tight_layout()
            plt.savefig(bar_path)
            try:
                plt.show()
            except Exception:
                pass
            plt.close()
        else:
            print("No brands parsed — skipping bar chart.")

        # PIE CHART: proportion of price bins
        try:
            # create 5 bins by quantiles
            df_price["price_bin"] = pd.qcut(df_price["price_num"], q=5, labels=False, duplicates="drop")
            pie_counts = df_price["price_bin"].value_counts().sort_index()
            if not pie_counts.empty:
                plt.figure()
                plt.pie(pie_counts.values, labels=[f"Bin {int(i)}" for i in pie_counts.index], autopct="%1.1f%%")
                plt.title("Price bins (quantiles) - Pie Chart")
                pie_path = os.path.join(plot_dir, "price_bins_pie.png")
                plt.tight_layout()
                plt.savefig(pie_path)
                try:
                    plt.show()
                except Exception:
                    pass
                plt.close()
        except Exception as e:
            print("Pie chart creation failed:", e)

    print(f"Plots saved to {plot_dir}")

def main():
    # remove stale file so we start fresh
    if os.path.exists(OUTPUT_CSV):
        try:
            os.remove(OUTPUT_CSV)
        except Exception as e:
            print("Could not delete existing CSV (permission/lock). Resolve and retry.", e, file=sys.stderr)
            return

    driver = make_driver()
    try:
        base = "https://www.amazon.in"
        driver.get(base)
        accept_cookies_if_present(driver)
        if is_captcha_page(driver):
            print("Detected captcha — solve it in the browser and re-run.", file=sys.stderr)
            return

        search_url = f"https://www.amazon.in/s?k={SEARCH_QUERY.replace(' ', '+')}"
        driver.get(search_url)
        time.sleep(2)
        accept_cookies_if_present(driver)
        if is_captcha_page(driver):
            print("Detected captcha on search page — solve it in the browser and re-run.", file=sys.stderr)
            return

        page = 1
        max_pages = MAX_PAGES
        while page <= max_pages:
            print(f"Scraping Page [{page}]...")
            for _ in range(3):
                driver.execute_script("window.scrollBy(0, window.innerHeight);")
                time.sleep(1 + random.random())

            if is_captcha_page(driver):
                print("Captcha triggered. Stopping to avoid further blocking.", file=sys.stderr)
                break

            rows = parse_results_on_page(driver)
            if not rows:
                print("No rows parsed on this page; selector may need updating.", file=sys.stderr)
                break

            missing_titles = sum(1 for r in rows if not r["title"])
            if missing_titles > len(rows) * 0.3:
                print(f"Warning: ~{missing_titles} items missing titles. Attempting extra scroll + retry.")
                for _ in range(4):
                    driver.execute_script("window.scrollBy(0, window.innerHeight);")
                    time.sleep(1 + random.random())
                rows = parse_results_on_page(driver)
                missing_titles = sum(1 for r in rows if not r["title"])
                print(f"After retry, missing titles: {missing_titles}")

            save_csv(rows, OUTPUT_CSV)
            print(f"Saved {len(rows)} rows from page {page} to {OUTPUT_CSV}")

            # Pagination: click Next (keeps it within the first MAX_PAGES)
            try:
                wait = WebDriverWait(driver, 10)
                # academic selector for Amazon next button; changed from previous variant
                next_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "a.s-pagination-next")))
                next_button.click()
                page += 1
                time.sleep(3)
            except Exception:
                print("No more pages or unable to click Next. Ending pagination.")
                break

    finally:
        driver.quit()

    # Post-scrape: generate visualizations
    if os.path.exists(OUTPUT_CSV):
        generate_plots_from_csv(OUTPUT_CSV, PLOT_DIR)
    else:
        print("No CSV found; nothing to plot.")

if __name__ == "__main__":
    main()
