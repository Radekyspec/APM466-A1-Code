from http.client import responses

import requests
import re
from datetime import datetime, timedelta


def get_tkdata():
    with open("1", "r", encoding="utf-8") as f:
        isin = f.readlines()
    print(isin)
    headers = {
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "keep-alive",
        "Referer": "https://markets.businessinsider.com/bonds/finder?borrower=71&maturity=shortterm&yield=&bondtype=2%2c3%2c4%2c16&coupon=&currency=184&rating=&country=19",
        "sec-ch-ua": "\"Chromium\";v=\"105\"",
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": "\"Windows\"",
        "Sec-Fetch-Site": "same-site",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
    }
    for i in isin:
        response = requests.get(f"{i.strip().lower()}?miRedirects=1", headers=headers)

        tkdata = re.findall(r"\"TKData\"\s:\s\"([^\"]*)\"", response.text)
        print(tkdata[0])


def get_daily_close():
    with open("1", "r", encoding="utf-8") as f:
        urls = f.readlines()
    with open("tkdata", "r", encoding="utf-8") as f:
        tk_data = f.readlines()
    headers = {
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "keep-alive",
        "Referer": "",
        "sec-ch-ua": "\"Chromium\";v=\"105\"",
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": "\"Windows\"",
        "Sec-Fetch-Site": "same-site",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
    }
    session = requests.Session()
    session.headers.update(headers)
    two_month_ago = (datetime.today() - timedelta(days=60)).strftime("%Y%m%d")
    yesterday = (datetime.today() - timedelta(days=2)).strftime(
        "%Y-%m-%d 00:00")
    today = datetime.today().strftime("%Y%m%d")
    print(f"Getting close price at {yesterday}")
    for idx, tk in enumerate(tk_data):
        tk = tk.strip()
        session.headers.update({
            "Referer": f"{urls[idx].strip()}?miRedirects=1"
        })
        response = session.get("https://markets.businessinsider.com/Ajax/Chart_GetChartData",
                               params={
                                   "instrumentType": "Bond",
                                   "tkData": tk,
                                   "from": two_month_ago,
                                   "to":today
                               })
        response = response.json()
        if response[-1]["Date"] != yesterday:
            print(urls[idx].strip())
            print(f"Expect: {yesterday}, but got: {response[-1]["Date"]}")
        print(response[-1]["Close"])


if __name__ == '__main__':
    get_daily_close()