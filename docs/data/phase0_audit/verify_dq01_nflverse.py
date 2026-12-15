import sys, re, unicodedata
import pandas as pd
raw_path, comb_path, dp_path = sys.argv[1:4]
raw = pd.read_excel(raw_path, dtype=object, keep_default_na=False, na_values=[])
comb = pd.read_csv(comb_path)
dp = pd.read_csv(dp_path)
SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b")
def key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii","ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    s = SUFFIX.sub("", s)
    return re.sub(r"\s+", "", s)
raw = raw.assign(name_key=(raw.First + " " + raw.Last).map(key), Year=raw.Year.astype(int))
# last-name key as fallback
raw = raw.assign(last_key=raw.Last.map(key))
dp = dp.query("season >= 2000").assign(name_key=lambda d: d.pfr_player_name.map(key))
dp = dp.assign(last_key=dp.pfr_player_name.str.split().str[-1].map(key))
print("draft_picks seasons:", dp.season.min(), dp.season.max(), " rows 2000+:", len(dp))
print("picks per season (nflverse):", dp.groupby('season').size().to_dict())
# Match drafted players in nflverse draft_picks to raw rows by season+name_key
m = dp.merge(raw[['name_key','Year','Drafted','Pick','Round','Team','School','Position']],
             left_on=['season','name_key'], right_on=['Year','name_key'], how='left', indicator=True)
coded_n = m[(m._merge=='both') & (m.Drafted=='N')]
print("\nnflverse draftees found in raw by season+full-name but coded Drafted=N:", len(coded_n))
print(coded_n.groupby('season').size().to_dict())
print("of which round 1:", (coded_n['round']==1).sum(), " round 1-3:", (coded_n['round']<=3).sum())
print(coded_n[['season','round','pick','pfr_player_name','college','School','Position']].query("round<=2").to_string())
# pick mismatch where both drafted
both_y = m[(m._merge=='both') & (m.Drafted=='Y')]
mism = both_y[both_y.Pick.astype(int) != both_y.pick]
print("\nmatched drafted with different pick number:", len(mism))
print(mism[['season','pick','Pick','pfr_player_name','School']].head(15).to_string())

# --- stricter: season + full name + school (PFR-style college labels in both) ---
strict = dp.merge(raw[['name_key','Year','School','Drafted']], left_on=['season','name_key','college'],
                  right_on=['Year','name_key','School'], how='inner')
s_n = strict[strict.Drafted=='N']
print("\nSTRICT (season+name+school) draftees coded N:", len(s_n), s_n.groupby('season').size().to_dict())
# --- fallback: season + last name + school, for raw N rows not caught (nicknames like Olu/Olumuyiwa) ---
raw_n = raw[raw.Drafted=='N']
fb = dp.merge(raw_n[['last_key','First','Last','Year','School','Position']], left_on=['season','last_key','college'],
              right_on=['Year','last_key','School'], how='inner')
fb = fb[~fb.pfr_player_name.map(key).isin(s_n.name_key)]
print("FALLBACK (season+last name+school) extra candidates:", len(fb), fb.groupby('season').size().to_dict())
print(fb[['season','round','pick','pfr_player_name','First','Last','School']].head(25).to_string())
