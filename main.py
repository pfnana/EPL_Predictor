import asyncio
import re
import time
import pandas as pd
from bs4 import BeautifulSoup
from io import StringIO
from scrape_fbref import get_html

#FBref Premier league stats page
START_URL = "https://fbref.com/en/comps/9/Premier-League-Stats"
BASE = "https://fbref.com"

# helper: FBref often hides tables inside HTML comments, so remove <!-- and -->
def uncomment_fbref(html: str) -> str:
    return re.sub(r"<!--|-->", "", html)

# helper: pd.read_html parses <table> elements from an HTML string
# using StringIO is more reliable than passing the raw string directly
def read_table(html: str, match_pattern: str) -> pd.DataFrame:
    return pd.read_html(StringIO(html), match=match_pattern)[0]

async def main():
    #FBref Premier league stats page (will update to previous seasons each loop)
    table_url = START_URL

    #List that will store match data we want
    all_matches = []

    years = list(range(2025, 2022, -1))

    for year in years:
        #get page html
        html = await get_html(table_url)
        html = uncomment_fbref(html)  # FBref tables are sometimes commented out

        #soup object to parse html
        soup = BeautifulSoup(html, "lxml")

        #on website is the one want so select first table(League table) from list of returned
        standings_table = soup.select_one("table.stats_table")
        if standings_table is None:
            raise ValueError("No table with class stats_table found.")

        #Put link to team pages in a list
        team_links = standings_table.find_all("a")
        team_links = [l.get("href") for l in team_links]
        team_links = [l for l in team_links if l and "/squads/" in l]  # FIX: was using 'links' by mistake
        team_links = sorted(set(team_links))  # avoid duplicates

        team_urls = [f"{BASE}{l}" for l in team_links]

        #change the table_url link to be that of the previous years each iteration
        prev = soup.select_one("a.prev")  # safer than soup.select("a.prev")[0]
        if prev is None or not prev.get("href"):
            raise ValueError("No previous season link found (a.prev).")
        table_url = f"{BASE}{prev.get('href')}"

        for team_url in team_urls:
            #extract team_name
            team_name = team_url.split("/")[-1].replace("-Stats", "").replace("-", " ")

            #extract team data
            team_data = await get_html(team_url)
            team_data = uncomment_fbref(team_data)  # FBref sometimes comments out tables

            #get scores and fixtures table
            try:
                matches = read_table(team_data, r"Scores\s*&\s*Fixtures")  # regex handles spacing around &
            except ValueError:
                # no matching table found on this page
                continue

            #parse html
            soup = BeautifulSoup(team_data, "lxml")  # add parser explicitly

            # find link that leads to shooting stats
            links = [l.get("href") for l in soup.find_all("a")]
            links = [l for l in links if l and "all_comps/shooting/" in l]
            if not links:
                continue

            #navigate to shooting stats
            team_data = await get_html(f"{BASE}{links[0]}")
            team_data = uncomment_fbref(team_data)

            #team shooting table
            try:
                shooting = read_table(team_data, r"Shooting")
            except ValueError:
                continue

            #drop top level of dataframe (only if it is a MultiIndex)
            if isinstance(shooting.columns, pd.MultiIndex):
                shooting.columns = shooting.columns.droplevel(0)

            #merge df tables by date
            needed_cols = ["Date", "Sh", "SoT", "Dist", "FK", "PK", "PKatt"]
            if not all(col in shooting.columns for col in needed_cols):
                continue

            try:
                cum_team_data = matches.merge(
                    shooting[needed_cols],
                    on="Date",
                    how="inner"
                )
            except ValueError:
                continue

            # keep only Premier League matches
            if "Comp" in cum_team_data.columns:
                cum_team_data = cum_team_data[cum_team_data["Comp"] == "Premier League"]

            cum_team_data["Season"] = year
            cum_team_data["Team"] = team_name
            all_matches.append(cum_team_data)

            #to prevent spamming requests
            time.sleep(1)

    # build final dataframe and save
    if not all_matches:
        raise ValueError("No match data collected. Check selectors/tables.")

    match_df = pd.concat(all_matches, ignore_index=True) #ignore original row index
    match_df.to_csv("matches.csv", index=False) #removes dataframe column for row indexes
    print("Saved matches.csv", match_df.shape)

if __name__ == "__main__":
    # IMPORTANT: one event loop for the whole scrape instead of multiple(faster + fewer issues)
    asyncio.run(main())







