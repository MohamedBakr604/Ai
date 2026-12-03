"""
matching_core.py
================
Shared logic for the AI Matching epic (US-66 / US-67 / US-68).
Copied from 02_us66_best_matches_part1.ipynb so every story uses ONE source of truth.

Changes vs. the notebook (all marked with  # CHANGED):
  1. weights are 0-100 integers (US-67) - the score function normalises by the total, so US-66 results are identical
  2. build_candidate_table keeps `n_active`; a team needs >= MIN_TEAM_ACTIVE active members (US-68)
  3. rank_matches sorts with candidate_id as a last tie-break so the same data gives the same order (US-67 AC16)
  4. score_one(): scalar version of score_candidates (needed by US-68, project-by-project scoring)
"""
from pathlib import Path
import numpy as np
import pandas as pd

# ------------------------------------------------------------------ config
FACTORS = ["required", "preferred", "experience", "availability", "quality"]
DEFAULT_WEIGHTS = {"required": 50, "preferred": 10, "experience": 15, "availability": 15, "quality": 10}  # CHANGED (was 0.5 ...)
WEIGHTS = DEFAULT_WEIGHTS          # alias, so old notebook code still works
MIN_SCORE = 30
MAX_RESULTS = 50
PAGE_SIZE = 10
MAX_ACTIVE_PROJECTS = 3
LIMIT_PENALTY = 0.3
PORTFOLIO_CAP = 5
QUALITY_W = {"verified": 0.4, "portfolio": 0.3, "complete": 0.3}
MIN_TEAM_ACTIVE = 2                # CHANGED (notebook 02 used >= 1; US-68 says < 2 active members = not Active)
MIN_PROFILE_COMPLETION = 90

CAND_COLS = ["candidate_id", "candidate_type", "name", "skills", "years", "avail_factor",
             "unavailable", "at_limit", "verified", "portfolio", "completion_pct",
             "updated_at", "n_active", "eligible"]      # CHANGED: + n_active

# ------------------------------------------------------------------ loading
def load_table(name, processed_dir):
    """Read a table saved by notebook 02 (parquet, or pickle if pyarrow was missing)."""
    processed_dir = Path(processed_dir)
    p = processed_dir / f"{name}.parquet"
    df = pd.read_parquet(p) if p.exists() else pd.read_pickle(processed_dir / f"{name}.pkl")
    for col in ("skills", "required_skills", "preferred_skills", "skills_list"):
        if col in df.columns:
            df[col] = df[col].map(list)             # parquet returns numpy arrays
    return df

# ------------------------------------------------------------------ candidate table
def build_dev_features(devs_df):
    d = devs_df.copy()
    d["skills"] = d["skills_list"].map(lambda lst: frozenset(s.lower() for s in lst))
    d["unavailable"] = d["availability"].eq("Unavailable")
    d["at_limit"] = d["active_projects"] >= MAX_ACTIVE_PROJECTS
    d["avail_factor"] = np.where(d["unavailable"], 0.0, 1.0)
    d.loc[d["at_limit"], "avail_factor"] *= LIMIT_PENALTY
    d["verified"] = d["verified"].astype(float)
    d["portfolio"] = d["portfolio_items"].astype(float)
    return d


def build_candidate_table(devs_df, teams_df, members_df):
    d = build_dev_features(devs_df)
    dev_c = pd.DataFrame({
        "candidate_id": d["developer_id"], "candidate_type": "Developer", "name": d["name"],
        "skills": d["skills"], "years": d["years"].astype(float), "avail_factor": d["avail_factor"],
        "unavailable": d["unavailable"], "at_limit": d["at_limit"], "verified": d["verified"],
        "portfolio": d["portfolio"], "completion_pct": d["completion_pct"].astype(float),
        "updated_at": d["updated_at"], "n_active": 1,
        "eligible": d["account_status"].eq("Active") & (d["completion_pct"] >= MIN_PROFILE_COMPLETION) & d["appear_in_recs"],
    })[CAND_COLS]
    if len(teams_df) == 0:
        return dev_c.reset_index(drop=True)

    active = members_df[members_df["member_status"] == "Active"].merge(
        d[d["account_status"] == "Active"], on="developer_id")
    g = active.groupby("team_id")
    agg = pd.DataFrame({
        "skills": g["skills"].agg(lambda s: frozenset().union(*s)),
        "years": g["years"].mean(),
        "avail_factor": g["avail_factor"].mean(),
        "unavailable": g["unavailable"].all(),
        "at_limit": g["at_limit"].all(),
        "verified": g["verified"].mean(),
        "portfolio": g["portfolio"].mean(),
        "completion_pct": g["completion_pct"].mean(),
        "members_updated": g["updated_at"].max(),
        "n_active": g.size(),
    }).reset_index()

    t = teams_df.merge(agg, on="team_id", how="inner")
    team_c = pd.DataFrame({
        "candidate_id": t["team_id"], "candidate_type": "Team", "name": t["name"],
        "skills": t["skills"], "years": t["years"], "avail_factor": t["avail_factor"],
        "unavailable": t["unavailable"], "at_limit": t["at_limit"], "verified": t["verified"],
        "portfolio": t["portfolio"], "completion_pct": t["completion_pct"],
        "updated_at": t[["updated_at", "members_updated"]].max(axis=1),
        "n_active": t["n_active"],
        "eligible": t["team_status"].eq("Active") & t["appear_in_recs"] & (t["n_active"] >= MIN_TEAM_ACTIVE),  # CHANGED
    })[CAND_COLS]
    return pd.concat([dev_c, team_c], ignore_index=True)

# ------------------------------------------------------------------ scoring
def score_candidates(project, cand, weights=DEFAULT_WEIGHTS):
    """Vectorised: one project x many candidates (client side, US-66/67)."""
    req = {s.lower() for s in project["required_skills"]}
    pref = {s.lower() for s in project["preferred_skills"]}
    w = dict(weights)
    if not pref:
        w["preferred"] = 0.0
    total_w = sum(w.values())

    factors = pd.DataFrame(index=cand.index)
    factors["required"] = cand["skills"].map(lambda s: len(req & s) / len(req))
    factors["preferred"] = cand["skills"].map(lambda s: len(pref & s) / len(pref)) if pref else 0.0
    factors["experience"] = (cand["years"] / max(project["required_years"], 1)).clip(upper=1.0)
    factors["availability"] = cand["avail_factor"]
    factors["quality"] = (
        QUALITY_W["verified"] * cand["verified"]
        + QUALITY_W["portfolio"] * (cand["portfolio"] / PORTFOLIO_CAP).clip(upper=1.0)
        + QUALITY_W["complete"] * cand["completion_pct"] / 100.0
    )
    points = factors.mul(pd.Series(w)) / total_w * 100
    out = cand.copy()
    for col in factors.columns:
        out[f"factor_{col}"] = factors[col]
        out[f"points_{col}"] = points[col]
    out["score"] = points.sum(axis=1).round().astype(int)
    return out


def score_one(req, pref, required_years, c, weights=DEFAULT_WEIGHTS):
    """CHANGED (new): scalar version - one candidate x one project (developer side, US-68).
    `req` / `pref` are lowercase sets, `c` is a row of the candidate table.
    Must give EXACTLY the same score as score_candidates (tested in tests/)."""
    w = dict(weights)
    if not pref:
        w["preferred"] = 0.0
    total_w = sum(w.values())
    f = {
        "required": len(req & c["skills"]) / len(req),
        "preferred": (len(pref & c["skills"]) / len(pref)) if pref else 0.0,
        "experience": min(c["years"] / max(required_years, 1), 1.0),
        "availability": c["avail_factor"],
        "quality": (QUALITY_W["verified"] * c["verified"]
                    + QUALITY_W["portfolio"] * min(c["portfolio"] / PORTFOLIO_CAP, 1.0)
                    + QUALITY_W["complete"] * c["completion_pct"] / 100.0),
    }
    points = {k: f[k] * w[k] / total_w * 100 for k in FACTORS}
    return {"factors": f, "points": points, "score": int(round(sum(points[k] for k in FACTORS)))}

# ------------------------------------------------------------------ US-66 access + ranking
MSG_NOT_OWNER = "You are not allowed to view the matches of this project"
MSG_NOT_OPEN = "Matches are available only for open projects"
MSG_NO_SKILLS = "Add required skills to your project to see matches"


def check_project_access(project, requester_id):
    if project["owner_user_id"] != requester_id:
        return MSG_NOT_OWNER
    if project["status"] != "Open":
        return MSG_NOT_OPEN
    if len(project["required_skills"]) == 0:
        return MSG_NO_SKILLS
    return None


def rank_matches(project, cand, interactions_df, weights=DEFAULT_WEIGHTS):
    pool = cand[cand["eligible"]]
    pool = pool[pool["candidate_id"] != project["owner_user_id"]]
    if project["accepts"] == "individuals":
        pool = pool[pool["candidate_type"] == "Developer"]
    elif project["accepts"] == "teams":
        pool = pool[pool["candidate_type"] == "Team"]

    scored = score_candidates(project, pool, weights)
    scored = scored[scored["factor_required"] > 0]
    scored = scored[scored["score"] >= MIN_SCORE]

    # CHANGED: candidate_id as the last key -> same data = same order (US-67 AC16)
    scored = (scored.sort_values(["score", "updated_at", "candidate_id"], ascending=[False, False, True])
                    .head(MAX_RESULTS).copy())

    req_display = list(project["required_skills"])
    scored["matched_skills"] = scored["skills"].map(lambda s: [r for r in req_display if r.lower() in s][:5])
    scored["missing_skills"] = scored["skills"].map(lambda s: [r for r in req_display if r.lower() not in s][:3])

    status_map = (interactions_df[interactions_df["project_id"] == project["project_id"]]
                  .set_index("candidate_id")["status"].to_dict())
    scored["interaction"] = scored["candidate_id"].map(status_map)

    def make_marks(row):
        marks = []
        if isinstance(row["interaction"], str):
            marks.append(row["interaction"])
        if row["verified"] >= 1.0:
            marks.append("Verified")
        if row["unavailable"]:
            marks.append("Unavailable")
        if row["at_limit"]:
            marks.append("At the limit of projects")
        return marks

    scored["marks"] = scored.apply(make_marks, axis=1) if len(scored) else []
    scored["can_invite"] = scored["interaction"].isna()
    scored["rank"] = np.arange(1, len(scored) + 1)
    scored["page"] = (scored["rank"] - 1) // PAGE_SIZE + 1
    return scored.reset_index(drop=True)

SHOW_COLS = ["rank", "candidate_id", "candidate_type", "score", "matched_skills", "missing_skills", "marks", "can_invite"]


def filter_by_type(matches, choice="All"):
    if choice == "Developers":
        out = matches[matches["candidate_type"] == "Developer"]
    elif choice == "Teams":
        out = matches[matches["candidate_type"] == "Team"]
    else:
        out = matches
    return out.reset_index(drop=True).assign(rank=lambda x: np.arange(1, len(x) + 1))


def get_page(matches, page=1):
    start = (page - 1) * PAGE_SIZE
    return matches.iloc[start:start + PAGE_SIZE]
