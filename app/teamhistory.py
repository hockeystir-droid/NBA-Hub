"""Franchise facts for every team page: conference, division, where the team has played, and championships.

Championships are NBA/BAA titles only (ABA titles are mentioned in the story, not counted). Through the 2026 Finals
(Knicks over Spurs). Update TITLES_THROUGH and the lists when a new champion is crowned."""
TITLES_THROUGH = 2026

CONF = {"East": "ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split(),
        "West": "DAL DEN GSW HOU LAC LAL MEM MIN NOP OKC PHX POR SAC SAS UTA".split()}
DIV = {"Atlantic": "BOS BKN NYK PHI TOR", "Central": "CHI CLE DET IND MIL", "Southeast": "ATL CHA MIA ORL WAS",
       "Northwest": "DEN MIN OKC POR UTA", "Pacific": "GSW LAC LAL PHX SAC", "Southwest": "DAL HOU MEM NOP SAS"}

# NBA Finals (BAA in 1947-48), year | champion | runner-up | series, from the Wikipedia "List of NBA champions" table.
# Names are as they were at the time; NAME2ABBR maps them to today's franchise (a few early clubs no longer exist).
FINALS_TXT = """1947|Philadelphia Warriors|Chicago Stags|4-1
1948|Baltimore Bullets|Philadelphia Warriors|4-2
1949|Minneapolis Lakers|Washington Capitols|4-2
1950|Minneapolis Lakers|Syracuse Nationals|4-2
1951|Rochester Royals|New York Knicks|4-3
1952|Minneapolis Lakers|New York Knicks|4-3
1953|Minneapolis Lakers|New York Knicks|4-1
1954|Minneapolis Lakers|Syracuse Nationals|4-3
1955|Syracuse Nationals|Fort Wayne Pistons|4-3
1956|Philadelphia Warriors|Fort Wayne Pistons|4-1
1957|Boston Celtics|St. Louis Hawks|4-3
1958|St. Louis Hawks|Boston Celtics|4-2
1959|Boston Celtics|Minneapolis Lakers|4-0
1960|Boston Celtics|St. Louis Hawks|4-3
1961|Boston Celtics|St. Louis Hawks|4-1
1962|Boston Celtics|Los Angeles Lakers|4-3
1963|Boston Celtics|Los Angeles Lakers|4-2
1964|Boston Celtics|San Francisco Warriors|4-1
1965|Boston Celtics|Los Angeles Lakers|4-1
1966|Boston Celtics|Los Angeles Lakers|4-3
1967|Philadelphia 76ers|San Francisco Warriors|4-2
1968|Boston Celtics|Los Angeles Lakers|4-2
1969|Boston Celtics|Los Angeles Lakers|4-3
1970|New York Knicks|Los Angeles Lakers|4-3
1971|Milwaukee Bucks|Baltimore Bullets|4-0
1972|Los Angeles Lakers|New York Knicks|4-1
1973|New York Knicks|Los Angeles Lakers|4-1
1974|Boston Celtics|Milwaukee Bucks|4-3
1975|Golden State Warriors|Washington Bullets|4-0
1976|Boston Celtics|Phoenix Suns|4-2
1977|Portland Trail Blazers|Philadelphia 76ers|4-2
1978|Washington Bullets|Seattle SuperSonics|4-3
1979|Seattle SuperSonics|Washington Bullets|4-1
1980|Los Angeles Lakers|Philadelphia 76ers|4-2
1981|Boston Celtics|Houston Rockets|4-2
1982|Los Angeles Lakers|Philadelphia 76ers|4-2
1983|Philadelphia 76ers|Los Angeles Lakers|4-0
1984|Boston Celtics|Los Angeles Lakers|4-3
1985|Los Angeles Lakers|Boston Celtics|4-2
1986|Boston Celtics|Houston Rockets|4-2
1987|Los Angeles Lakers|Boston Celtics|4-2
1988|Los Angeles Lakers|Detroit Pistons|4-3
1989|Detroit Pistons|Los Angeles Lakers|4-0
1990|Detroit Pistons|Portland Trail Blazers|4-1
1991|Chicago Bulls|Los Angeles Lakers|4-1
1992|Chicago Bulls|Portland Trail Blazers|4-2
1993|Chicago Bulls|Phoenix Suns|4-2
1994|Houston Rockets|New York Knicks|4-3
1995|Houston Rockets|Orlando Magic|4-0
1996|Chicago Bulls|Seattle SuperSonics|4-2
1997|Chicago Bulls|Utah Jazz|4-2
1998|Chicago Bulls|Utah Jazz|4-2
1999|San Antonio Spurs|New York Knicks|4-1
2000|Los Angeles Lakers|Indiana Pacers|4-2
2001|Los Angeles Lakers|Philadelphia 76ers|4-1
2002|Los Angeles Lakers|New Jersey Nets|4-0
2003|San Antonio Spurs|New Jersey Nets|4-2
2004|Detroit Pistons|Los Angeles Lakers|4-1
2005|San Antonio Spurs|Detroit Pistons|4-3
2006|Miami Heat|Dallas Mavericks|4-2
2007|San Antonio Spurs|Cleveland Cavaliers|4-0
2008|Boston Celtics|Los Angeles Lakers|4-2
2009|Los Angeles Lakers|Orlando Magic|4-1
2010|Los Angeles Lakers|Boston Celtics|4-3
2011|Dallas Mavericks|Miami Heat|4-2
2012|Miami Heat|Oklahoma City Thunder|4-1
2013|Miami Heat|San Antonio Spurs|4-3
2014|San Antonio Spurs|Miami Heat|4-1
2015|Golden State Warriors|Cleveland Cavaliers|4-2
2016|Cleveland Cavaliers|Golden State Warriors|4-3
2017|Golden State Warriors|Cleveland Cavaliers|4-1
2018|Golden State Warriors|Cleveland Cavaliers|4-0
2019|Toronto Raptors|Golden State Warriors|4-2
2020|Los Angeles Lakers|Miami Heat|4-2
2021|Milwaukee Bucks|Phoenix Suns|4-2
2022|Golden State Warriors|Boston Celtics|4-2
2023|Denver Nuggets|Miami Heat|4-1
2024|Boston Celtics|Dallas Mavericks|4-1
2025|Oklahoma City Thunder|Indiana Pacers|4-3
2026|New York Knicks|San Antonio Spurs|4-1"""
NAME2ABBR = {"Philadelphia Warriors": "GSW", "San Francisco Warriors": "GSW", "Golden State Warriors": "GSW",
    "Minneapolis Lakers": "LAL", "Los Angeles Lakers": "LAL", "Syracuse Nationals": "PHI", "Philadelphia 76ers": "PHI",
    "Rochester Royals": "SAC", "New York Knicks": "NYK", "Fort Wayne Pistons": "DET", "Detroit Pistons": "DET",
    "St. Louis Hawks": "ATL", "Boston Celtics": "BOS", "Milwaukee Bucks": "MIL", "Washington Bullets": "WAS",
    "Seattle SuperSonics": "OKC", "Oklahoma City Thunder": "OKC", "Portland Trail Blazers": "POR", "Phoenix Suns": "PHX",
    "Houston Rockets": "HOU", "Chicago Bulls": "CHI", "Orlando Magic": "ORL", "Utah Jazz": "UTA", "San Antonio Spurs": "SAS",
    "Indiana Pacers": "IND", "New Jersey Nets": "BKN", "Dallas Mavericks": "DAL", "Miami Heat": "MIA", "Cleveland Cavaliers": "CLE",
    "Toronto Raptors": "TOR", "Denver Nuggets": "DEN"}
# Clubs with no franchise in the league today: Chicago Stags, Washington Capitols and the original Baltimore Bullets (1948).

def _abbr(name, year):
    if name == "Baltimore Bullets":
        return "WAS" if year >= 1963 else None      # the 1971 Bullets are today's Wizards; the 1948 champions folded in 1954
    return NAME2ABBR.get(name)

def _parse():
    out = []
    for ln in FINALS_TXT.splitlines():
        y, champ, run, sc = ln.split("|")
        y = int(y)
        out.append({"year": y, "champ": champ, "champ_abbr": _abbr(champ, y), "runner": run, "runner_abbr": _abbr(run, y), "score": sc})
    return out
FINALS = _parse()

def finals(t):
    """Every NBA Finals this franchise played, oldest first: W or L, the opponent (name then, and franchise if it still exists), series score."""
    out = []
    for f in FINALS:
        if f["champ_abbr"] == t:
            out.append({"year": f["year"], "result": "W", "opp": f["runner"], "opp_abbr": f["runner_abbr"], "score": f["score"], "as": f["champ"]})
        elif f["runner_abbr"] == t:
            out.append({"year": f["year"], "result": "L", "opp": f["champ"], "opp_abbr": f["champ_abbr"], "score": f["score"][::-1], "as": f["runner"]})
    return out

def conference(t):
    return "East" if t in CONF["East"] else "West"

def division(t):
    return next((d for d, v in DIV.items() if t in v.split()), "")

# since = first season of the franchise; titles = championship years (season ending year); story = a few facts
H = {
 "ATL": ("Atlanta Hawks", "1946", [1958], "Began as the Tri-Cities Blackhawks, then moved to Milwaukee (1951), St. Louis (1955) and Atlanta (1968). The 1958 title came in St. Louis, led by Bob Pettit."),
 "BOS": ("Boston Celtics", "1946", [1957, 1959, 1960, 1961, 1962, 1963, 1964, 1965, 1966, 1968, 1969, 1974, 1976, 1981, 1984, 1986, 2008, 2024], "One of the original BAA teams. Won eight straight titles from 1959 to 1966, and 18 in all, the most of any franchise (Banner 18 went up in 2024)."),
 "BKN": ("Brooklyn Nets", "1967", [], "Started as the New Jersey Americans of the ABA, played on Long Island, in New Jersey and, since 2012, Brooklyn. Won ABA titles in 1974 and 1976 with Julius Erving, and reached the NBA Finals in 2002 and 2003."),
 "CHA": ("Charlotte Hornets", "1988", [], "Charlotte joined the league in 1988; that team became the New Orleans Pelicans. The current franchise started as the Bobcats in 2004 and took the Hornets name back in 2014."),
 "CHI": ("Chicago Bulls", "1966", [1991, 1992, 1993, 1996, 1997, 1998], "Six titles in eight years with Michael Jordan, including the 72-10 season in 1995-96, the best regular season record in NBA history at the time."),
 "CLE": ("Cleveland Cavaliers", "1970", [2016], "Won the 2016 title by coming back from 3-1 down against the 73-win Warriors, the first and only championship in franchise history."),
 "DAL": ("Dallas Mavericks", "1980", [2011], "Won the 2011 title led by Dirk Nowitzki, beating the Miami Heat in six games."),
 "DEN": ("Denver Nuggets", "1967", [2023], "Began as the Denver Rockets in the ABA and joined the NBA in 1976. Won the first title in franchise history in 2023 behind Nikola Jokic."),
 "DET": ("Detroit Pistons", "1941", [1989, 1990, 2004], "Started in 1941 as the Fort Wayne Zollner Pistons and moved to Detroit in 1957. The \"Bad Boys\" won back-to-back titles in 1989 and 1990, and the 2004 team beat the Lakers."),
 "GSW": ("Golden State Warriors", "1946", [1947, 1956, 1975, 2015, 2017, 2018, 2022], "Began as the Philadelphia Warriors in 1946, moved to San Francisco in 1962, then Oakland, and back to San Francisco in 2019. Seven titles, four of them in the Stephen Curry era."),
 "HOU": ("Houston Rockets", "1967", [1994, 1995], "Started as the San Diego Rockets and moved to Houston in 1971. Won back-to-back titles in 1994 and 1995 with Hakeem Olajuwon."),
 "IND": ("Indiana Pacers", "1967", [], "Won three ABA titles before joining the NBA in 1976. Reached the NBA Finals in 2000 and 2025, losing both."),
 "LAC": ("Los Angeles Clippers", "1970", [], "Started as the Buffalo Braves, became the San Diego Clippers in 1978 and moved to Los Angeles in 1984."),
 "LAL": ("Los Angeles Lakers", "1947", [1949, 1950, 1952, 1953, 1954, 1972, 1980, 1982, 1985, 1987, 1988, 2000, 2001, 2002, 2009, 2010, 2020], "Began in Minneapolis (named for the \"Land of 10,000 Lakes\") and moved to Los Angeles in 1960. Five titles in Minneapolis and 12 in Los Angeles."),
 "MEM": ("Memphis Grizzlies", "1995", [], "Started as the Vancouver Grizzlies in 1995 and moved to Memphis in 2001."),
 "MIA": ("Miami Heat", "1988", [2006, 2012, 2013], "Joined as an expansion team in 1988. Won the 2006 title with Dwyane Wade and back-to-back titles in 2012 and 2013 with LeBron James."),
 "MIL": ("Milwaukee Bucks", "1968", [1971, 2021], "Won the 1971 title with Kareem Abdul-Jabbar and Oscar Robertson, then waited 50 years for the 2021 title led by Giannis Antetokounmpo."),
 "MIN": ("Minnesota Timberwolves", "1989", [], "Joined as an expansion team in 1989. Reached the conference finals in 2004, 2024 and 2025."),
 "NOP": ("New Orleans Pelicans", "2002", [], "The Hornets moved from Charlotte to New Orleans in 2002 and became the Pelicans in 2013."),
 "NYK": ("New York Knicks", "1946", [1970, 1973, 2026], "One of the original BAA teams. Won titles in 1970 and 1973, then ended a 53-year wait by winning the 2026 championship over the Spurs, with Jalen Brunson as Finals MVP."),
 "OKC": ("Oklahoma City Thunder", "1967", [1979, 2025], "Began as the Seattle SuperSonics, who won the 1979 title, and moved to Oklahoma City in 2008. Won the 2025 championship."),
 "ORL": ("Orlando Magic", "1989", [], "Joined as an expansion team in 1989. Reached the NBA Finals in 1995 (with Shaquille O'Neal and Penny Hardaway) and in 2009."),
 "PHI": ("Philadelphia 76ers", "1946", [1955, 1967, 1983], "Started as the Syracuse Nationals, who won the 1955 title, and moved to Philadelphia in 1963. The 1967 team, with Wilt Chamberlain, ended the Celtics' run of eight straight titles."),
 "PHX": ("Phoenix Suns", "1968", [], "Joined as an expansion team in 1968. Reached the NBA Finals in 1976, 1993 and 2021, and has not yet won it."),
 "POR": ("Portland Trail Blazers", "1970", [1977], "Won the 1977 title with Bill Walton and reached the Finals again in 1990 and 1992."),
 "SAC": ("Sacramento Kings", "1945", [1951], "Began as the Rochester Royals, who won the 1951 title, then moved to Cincinnati (1957), Kansas City (1972) and Sacramento (1985)."),
 "SAS": ("San Antonio Spurs", "1967", [1999, 2003, 2005, 2007, 2014], "Began as the Dallas Chaparrals of the ABA and moved to San Antonio in 1973. Five titles under coach Gregg Popovich, with Tim Duncan on all five."),
 "TOR": ("Toronto Raptors", "1995", [2019], "Joined as an expansion team in 1995 and won the 2019 title, the first for a team based outside the United States."),
 "UTA": ("Utah Jazz", "1974", [], "Started as the New Orleans Jazz and moved to Utah in 1979. Reached the NBA Finals in 1997 and 1998, both against the Bulls."),
 "WAS": ("Washington Wizards", "1961", [1978], "Started as the Chicago Packers, then became the Baltimore Bullets and moved to Washington in 1973. Won the 1978 title, and became the Wizards in 1997."),
}

def history(t):
    name, since, titles, story = H[t]
    return {"name": name, "since": since, "titles": titles, "titles_through": TITLES_THROUGH, "story": story,
            "conference": conference(t), "division": division(t), "finals": finals(t)}
